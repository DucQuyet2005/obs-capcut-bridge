"""Detect new/changed CapCut projects and propose (never perform) template changes.

A scan analyses only projects whose ``draft_content.json`` changed and has been stable for a
few seconds, fingerprints their *style* and compares it with the template library:

* same style as a template (similarity >= same_style_threshold) -> already known
* a variant of one (>= style_similarity_threshold)               -> ``new_version`` suggestion
* unlike every template                                          -> ``new_style`` suggestion

Projects of the same style (by similarity, not exact hash, so tiny jitter like a slightly
different title colour does not matter) are clustered into ONE suggestion (``member_count``).
Pending suggestions are re-evaluated whenever the template library changes.
Accepting a suggestion creates a template/version; dismissing hides that fingerprint.
Nothing here writes to a CapCut project folder.
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings, settings
from app.integrations.capcut.discovery import discover_drafts_root, list_drafts
from app.integrations.capcut.draft_cloner import is_generated_draft
from app.integrations.capcut.draft_reader import analyze, load_draft
from app.integrations.capcut.fingerprint import similarity
from app.models import (
    DraftObservationRecord,
    TemplateRecord,
    TemplateSuggestionRecord,
    TemplateVersionRecord,
)
from app.services.templates import TemplateInputError, TemplateService


def _normalized(path: Path | str) -> str:
    return str(Path(path).resolve()).replace("\\", "/")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


_SCAN_LOCK = threading.Lock()


class TemplateSuggestionService:
    def __init__(self, session: Session, config: Settings = settings) -> None:
        self.session = session
        self.config = config

    # ------------------------------------------------------------------ scan
    def scan(self, *, now: float | None = None) -> dict[str, Any]:
        # The watcher thread and POST /scan must not analyse the same drafts at once.
        with _SCAN_LOCK:
            return self._scan(now=now)

    def _scan(self, *, now: float | None = None) -> dict[str, Any]:
        listing = list_drafts(discover_drafts_root(self.config))
        if listing.state == "unavailable":
            return {"status": "unavailable", "reason": listing.reason, "analyzed": 0}
        now = time.time() if now is None else now
        counts = {"analyzed": 0, "unchanged": 0, "unstable": 0, "skipped": 0, "errors": 0}
        prefix = self.config.generated_draft_prefix.casefold()
        library = self._library()
        touched: set[int] = set()
        for draft in listing.drafts:
            folder = Path(draft.path)
            if draft.empty or is_generated_draft(folder, prefix):
                counts["skipped"] += 1
                continue
            content_file = folder / "draft_content.json"
            try:
                stat = content_file.stat()
            except OSError:
                counts["skipped"] += 1
                continue
            key = _normalized(folder)
            observation = self.session.scalar(
                select(DraftObservationRecord).where(
                    func.lower(DraftObservationRecord.path) == key.lower()
                )
            )
            if (
                observation is not None
                and observation.mtime_ns == stat.st_mtime_ns
                and observation.size == stat.st_size
            ):
                counts["unchanged"] += 1
                continue
            if now - stat.st_mtime < self.config.draft_stable_seconds:
                counts["unstable"] += 1
                continue
            try:
                analysis = analyze(load_draft(folder), config=self.config)
                content_hash = _sha256(content_file)
            except (OSError, ValueError):
                counts["errors"] += 1
                self._observe(observation, key, draft.name, "", None, stat)
                continue
            counts["analyzed"] += 1
            observation = self._observe(
                observation, key, draft.name, content_hash, analysis.fingerprint, stat
            )
            observation.suggestion_id = None
            observation.matched_template_id = None
            if analysis.fingerprint and any(s.role == "main_video" for s in analysis.slots):
                suggestion_id = self._classify(observation, analysis, library)
                if suggestion_id is not None:
                    touched.add(suggestion_id)
        self.session.flush()
        self._refresh_clusters(touched)
        self.reevaluate(library)
        self.session.commit()
        return {"status": "ok", **counts}

    def _observe(
        self,
        observation: DraftObservationRecord | None,
        key: str,
        name: str,
        content_hash: str,
        fingerprint: str | None,
        stat: Any,
    ) -> DraftObservationRecord:
        if observation is None:
            observation = DraftObservationRecord(path=key, name=name, content_hash=content_hash)
            self.session.add(observation)
        observation.path = key
        observation.name = name
        observation.content_hash = content_hash
        observation.fingerprint = fingerprint
        observation.mtime_ns = stat.st_mtime_ns
        observation.size = stat.st_size
        observation.analyzed_at = datetime.now(UTC)
        self.session.flush()
        return observation

    def _library(self) -> list[dict[str, Any]]:
        rows = self.session.execute(
            select(TemplateRecord, TemplateVersionRecord).join(
                TemplateVersionRecord, TemplateRecord.current_version_id == TemplateVersionRecord.id
            )
        ).all()
        return [
            {
                "id": template.id,
                "name": template.name,
                "fingerprint": version.fingerprint,
                "features": json.loads(version.features_json or "[]"),
            }
            for template, version in rows
        ]

    def _classify(
        self, observation: DraftObservationRecord, analysis: Any, library: list[dict[str, Any]]
    ) -> int | None:
        """Attach the project to a template/cluster or open a new suggestion; returns its id."""
        fingerprint = analysis.fingerprint
        best, best_score = None, 0.0
        for item in library:
            score = 1.0 if item["fingerprint"] == fingerprint else similarity(
                analysis.features, item["features"]
            )
            if score > best_score:
                best, best_score = item, score
        if best is not None and best_score >= self.config.same_style_threshold:
            observation.matched_template_id = best["id"]
            return None
        for suggestion in self.session.scalars(
            select(TemplateSuggestionRecord).where(
                TemplateSuggestionRecord.status.in_(("pending", "dismissed"))
            )
        ):
            same = suggestion.fingerprint == fingerprint or similarity(
                analysis.features, json.loads(suggestion.features_json or "[]")
            ) >= self.config.same_style_threshold
            if same:
                observation.suggestion_id = suggestion.id  # joins (or silently joins a dismissed) cluster
                return suggestion.id
        is_variant = best is not None and best_score >= self.config.style_similarity_threshold
        summary = {
            "canvas": analysis.canvas,
            "fps": analysis.fps,
            "duration_us": analysis.duration_us,
            "status": analysis.status,
            "warnings": [asdict(w) for w in analysis.warnings],
            "item_count": len(analysis.inventory),
        }
        suggestion = TemplateSuggestionRecord(
            kind="new_version" if is_variant else "new_style",
            fingerprint=fingerprint,
            draft_path=observation.path,
            draft_name=observation.name,
            member_count=1,
            matched_template_id=best["id"] if is_variant else None,
            similarity=round(best_score, 4) if best is not None else None,
            status="pending",
            summary_json=json.dumps(summary),
            features_json=json.dumps(analysis.features),
        )
        self.session.add(suggestion)
        self.session.flush()
        observation.suggestion_id = suggestion.id
        return suggestion.id

    def reevaluate(self, library: list[dict[str, Any]] | None = None) -> None:
        """Re-judge pending suggestions against the current library (it may have changed)."""
        library = self._library() if library is None else library
        for suggestion in self.session.scalars(
            select(TemplateSuggestionRecord).where(TemplateSuggestionRecord.status == "pending")
        ):
            features = json.loads(suggestion.features_json or "[]")
            best, best_score = None, 0.0
            for item in library:
                score = similarity(features, item["features"])
                if score > best_score:
                    best, best_score = item, score
            if best is not None and best_score >= self.config.same_style_threshold:
                suggestion.status = "merged"
                suggestion.result_template_id = best["id"]
                suggestion.resolved_at = datetime.now(UTC)
                for observation in self.session.scalars(
                    select(DraftObservationRecord).where(
                        DraftObservationRecord.suggestion_id == suggestion.id
                    )
                ):
                    observation.matched_template_id = best["id"]
                continue
            is_variant = best is not None and best_score >= self.config.style_similarity_threshold
            suggestion.kind = "new_version" if is_variant else "new_style"
            suggestion.matched_template_id = best["id"] if is_variant else None
            suggestion.similarity = round(best_score, 4) if best is not None else None

    def _refresh_clusters(self, suggestion_ids: set[int]) -> None:
        for suggestion_id in suggestion_ids:
            suggestion = self.session.get(TemplateSuggestionRecord, suggestion_id)
            if suggestion is None:
                continue
            members = list(
                self.session.scalars(
                    select(DraftObservationRecord)
                    .where(DraftObservationRecord.suggestion_id == suggestion_id)
                    .order_by(DraftObservationRecord.mtime_ns.desc())
                )
            )
            if members:
                suggestion.member_count = len(members)
                suggestion.draft_path = members[0].path
                suggestion.draft_name = members[0].name

    # ------------------------------------------------------------- read/act
    def list(self, status: str | None = "pending") -> list[TemplateSuggestionRecord]:
        query = select(TemplateSuggestionRecord).order_by(TemplateSuggestionRecord.updated_at.desc())
        if status:
            query = query.where(TemplateSuggestionRecord.status == status)
        return list(self.session.scalars(query))

    def get(self, suggestion_id: int) -> TemplateSuggestionRecord:
        suggestion = self.session.get(TemplateSuggestionRecord, suggestion_id)
        if suggestion is None:
            raise TemplateInputError("suggestion_not_found", "Suggestion was not found.", 404)
        return suggestion

    def accept(
        self, suggestion_id: int, name: str | None = None, set_default: bool = False
    ) -> TemplateSuggestionRecord:
        suggestion = self.get(suggestion_id)
        if suggestion.status != "pending":
            raise TemplateInputError(
                "suggestion_not_pending", "Suggestion was already resolved.", 409
            )
        if not (Path(suggestion.draft_path) / "draft_content.json").is_file():
            raise TemplateInputError("draft_missing", "The detected project no longer exists.", 404)
        templates = TemplateService(self.session, self.config)
        if suggestion.kind == "new_version":
            if not suggestion.matched_template_id or self.session.get(
                TemplateRecord, suggestion.matched_template_id
            ) is None:
                raise TemplateInputError(
                    "template_missing", "The template to update no longer exists.", 404
                )
            template = templates.add_version_from_draft(
                suggestion.matched_template_id, suggestion.draft_path
            )
        else:
            template = templates.import_draft(suggestion.draft_path, name or suggestion.draft_name)
        # Resolve the suggestion first: the template already exists, so a failure in a
        # later step must not leave it pending (accepting again would duplicate it).
        suggestion.status = "accepted"
        suggestion.result_template_id = template.id
        suggestion.resolved_at = datetime.now(UTC)
        self.session.commit()
        if set_default:
            templates.set_default(template.id)
        for observation in self.session.scalars(
            select(DraftObservationRecord).where(DraftObservationRecord.suggestion_id == suggestion.id)
        ):
            observation.matched_template_id = template.id
        self.session.flush()
        self.reevaluate()
        self.session.commit()
        self.session.refresh(suggestion)
        return suggestion

    def dismiss(self, suggestion_id: int) -> TemplateSuggestionRecord:
        suggestion = self.get(suggestion_id)
        if suggestion.status != "pending":
            raise TemplateInputError(
                "suggestion_not_pending", "Suggestion was already resolved.", 409
            )
        suggestion.status = "dismissed"
        suggestion.resolved_at = datetime.now(UTC)
        self.session.commit()
        self.session.refresh(suggestion)
        return suggestion

    def cover_path(self, suggestion_id: int) -> Path:
        suggestion = self.get(suggestion_id)
        path = Path(suggestion.draft_path) / "draft_cover.jpg"
        if not path.is_file():
            raise TemplateInputError("cover_not_found", "Cover was not found.", 404)
        return path

    def summary(self, suggestion: TemplateSuggestionRecord) -> dict[str, Any]:
        matched = (
            self.session.get(TemplateRecord, suggestion.matched_template_id)
            if suggestion.matched_template_id
            else None
        )
        has_cover = (Path(suggestion.draft_path) / "draft_cover.jpg").is_file()
        return {
            "id": suggestion.id,
            "kind": suggestion.kind,
            "status": suggestion.status,
            "draft_name": suggestion.draft_name,
            "draft_path": suggestion.draft_path,
            "member_count": suggestion.member_count,
            "matched_template_id": suggestion.matched_template_id,
            "matched_template_name": matched.name if matched else None,
            "similarity": suggestion.similarity,
            "fingerprint": suggestion.fingerprint,
            "summary": json.loads(suggestion.summary_json or "{}"),
            "cover_url": f"/api/v1/template-suggestions/{suggestion.id}/cover" if has_cover else None,
            "result_template_id": suggestion.result_template_id,
            "created_at": suggestion.created_at,
            "updated_at": suggestion.updated_at,
        }
