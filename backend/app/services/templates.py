from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
import uuid
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings, settings
from app.integrations.capcut.discovery import discover_capcut, discover_drafts_root, list_drafts
from app.integrations.capcut.draft_cloner import is_generated_draft
from app.integrations.capcut.draft_reader import analyze, load_draft
from app.integrations.capcut.models import DraftAnalysis, DraftInfo
from app.models import JobRecord, TemplateRecord, TemplateVersionRecord


class TemplateInputError(ValueError):
    def __init__(self, code: str, detail: str, status_code: int = 422) -> None:
        super().__init__(detail)
        self.code = code
        self.status_code = status_code


class MainVideoMapping(BaseModel):
    model_config = ConfigDict(extra="forbid")
    replace: bool = True
    slot_id: str | None = Field(default=None, min_length=1)
    use_entire_source: bool = True
    speed: float | None = Field(default=None, gt=0)


class VariableRule(BaseModel):
    """A text slot whose content changes per video (counter, filename, date, free text)."""

    model_config = ConfigDict(extra="forbid")
    slot_id: str | None = Field(default=None, min_length=1)
    label: str | None = Field(default=None, min_length=1, max_length=80)
    kind: Literal["counter", "text", "filename", "date"] = "counter"
    pattern: str = "{n}"
    source: Literal["auto_increment", "manual", "filename", "date", "keep"] = "auto_increment"
    keep_other_lines: bool = True
    max_chars: int | None = Field(default=None, ge=1, le=500)


class AudioRule(BaseModel):
    model_config = ConfigDict(extra="forbid")
    slot_id: str | None = Field(default=None, min_length=1)
    policy: Literal["trim", "loop", "stop", "keep"] = "trim"
    trim_to_video: bool = True
    fade_out_us: int | None = Field(default=None, ge=0)


class DurationMapping(BaseModel):
    model_config = ConfigDict(extra="forbid")
    policy: Literal["follow_source"] = "follow_source"


class FitMapping(BaseModel):
    model_config = ConfigDict(extra="forbid")
    policy: Literal["fail", "trim", "speed_adjust"] = "fail"


class ExportMapping(BaseModel):
    model_config = ConfigDict(extra="forbid")
    resolution: str = "1920x1080"
    fps: float = Field(default=30, gt=0)
    output_dir: str | None = None


class TemplateMapping(BaseModel):
    model_config = ConfigDict(extra="forbid")
    main_video: MainVideoMapping = Field(default_factory=MainVideoMapping)
    variables: list[VariableRule] = Field(default_factory=list)
    audio: list[AudioRule] = Field(default_factory=list)
    duration: DurationMapping = Field(default_factory=DurationMapping)
    fit_to_template: FitMapping = Field(default_factory=FitMapping)
    export: ExportMapping = Field(default_factory=ExportMapping)


class TemplateService:
    def __init__(self, session: Session, config: Settings = settings) -> None:
        self.session = session
        self.config = config
        self.storage_root = Path(config.templates_storage_dir).expanduser().resolve()

    @staticmethod
    def _normalized(path: Path) -> str:
        return str(path.resolve()).replace("\\", "/")

    @staticmethod
    def _analysis(data: DraftAnalysis) -> dict[str, Any]:
        return asdict(data)

    @staticmethod
    def _hash(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    @staticmethod
    def _default_mapping(analysis: DraftAnalysis) -> dict[str, Any]:
        width = analysis.canvas.get("width") or 1920
        height = analysis.canvas.get("height") or 1080
        variables: list[VariableRule] = []
        audio: list[AudioRule] = []
        main_video = next((slot for slot in analysis.slots if slot.role == "main_video"), None)
        video_mapping = MainVideoMapping(
            slot_id=main_video.material_id if main_video else None,
            speed=main_video.detail.get("speed") if main_video else None,
        )
        for slot in analysis.slots:
            if slot.role == "title_text":
                if slot.detail.get("kind") == "counter":
                    variables.append(
                        VariableRule(
                            slot_id=slot.material_id,
                            kind="counter",
                            pattern=str(slot.detail.get("pattern") or "{n}"),
                            source="auto_increment",
                        )
                    )
                else:
                    variables.append(
                        VariableRule(
                            slot_id=slot.material_id, kind="text", pattern="{text}", source="keep"
                        )
                    )
            elif slot.role == "background_music":
                audio.append(AudioRule(slot_id=slot.material_id, policy="trim"))
            elif slot.role == "original_audio":
                audio.append(AudioRule(slot_id=slot.material_id, policy="keep"))
        return TemplateMapping(
            main_video=video_mapping,
            variables=variables,
            audio=audio,
            export=ExportMapping(
                resolution=f"{width}x{height}", fps=analysis.fps or 30, output_dir=None
            ),
        ).model_dump()

    @staticmethod
    def _upgrade_mapping(value: dict[str, Any]) -> dict[str, Any]:
        """Convert Phase-2 mappings (title / background_music) to the generic schema."""
        upgraded = dict(value)
        legacy_title = upgraded.pop("title", None)
        legacy_music = upgraded.pop("background_music", None)
        if isinstance(legacy_title, dict) and "variables" not in upgraded:
            source = legacy_title.get("day_source", "auto_increment")
            upgraded["variables"] = [
                {
                    "kind": "counter",
                    "pattern": str(legacy_title.get("pattern", "{n}")).replace("{day}", "{n}"),
                    "source": source
                    if source in ("auto_increment", "manual")
                    else "auto_increment",
                    "keep_other_lines": bool(legacy_title.get("keep_other_lines", True)),
                }
            ]
        if isinstance(legacy_music, dict) and "audio" not in upgraded:
            upgraded["audio"] = [{"policy": legacy_music.get("policy", "trim")}]
        return upgraded

    @staticmethod
    def _validated_mapping(value: dict[str, Any]) -> dict[str, Any]:
        try:
            return TemplateMapping.model_validate(
                TemplateService._upgrade_mapping(value)
            ).model_dump()
        except ValidationError as exc:
            raise TemplateInputError(
                "invalid_mapping", "Mapping contains invalid or unknown fields."
            ) from exc

    def _validate_source(self, raw_path: str | Path) -> Path:
        raw = Path(raw_path).expanduser()
        if ".." in raw.parts:
            raise TemplateInputError(
                "invalid_draft_path", "Draft path must not contain traversal segments."
            )
        path = raw.resolve(strict=False)
        if not path.is_dir():
            raise TemplateInputError(
                "draft_not_directory", "Draft path must be an existing directory."
            )
        if not (path / "draft_content.json").is_file():
            raise TemplateInputError(
                "draft_content_missing", "Draft folder must contain draft_content.json."
            )
        return path

    def _read(self, path: Path) -> tuple[dict[str, Any], DraftAnalysis, str]:
        try:
            draft = load_draft(path)
            analysis = analyze(draft, config=self.config)
            digest = self._hash(path / "draft_content.json")
        except (OSError, ValueError) as exc:
            code = getattr(exc, "code", "draft_unreadable")
            raise TemplateInputError(code, "Draft content could not be read.") from exc
        return self._analysis(analysis), analysis, digest

    def _snapshot(self, template_id: str, version: int, source: Path) -> Path:
        destination = self.storage_root / template_id / f"v{version}"
        destination.mkdir(parents=True, exist_ok=False)
        for name in ("draft_content.json", "draft_meta_info.json", "draft_cover.jpg"):
            candidate = source / name
            if candidate.is_file():
                shutil.copyfile(candidate, destination / name)
        return destination

    def _capture_package(
        self,
        template_id: str,
        version: int,
        source: Path,
        mapping: dict[str, Any],
        analysis: DraftAnalysis,
    ) -> Path:
        """Publish a complete, user-selected draft snapshot with a reproducible manifest."""
        parent = self.storage_root / template_id
        parent.mkdir(parents=True, exist_ok=True)
        destination = parent / f"v{version}"
        if destination.exists():
            raise TemplateInputError(
                "package_version_exists", "The target template version already exists.", 409
            )
        source_content = source / "draft_content.json"
        initial_hash = self._hash(source_content)
        staging = Path(tempfile.mkdtemp(prefix=f".v{version}-", dir=parent))
        try:
            for root, directories, files in os.walk(source, followlinks=False):
                if any((Path(root) / name).is_symlink() for name in [*directories, *files]):
                    raise TemplateInputError(
                        "draft_contains_symlink",
                        "Projects containing symbolic links cannot be captured safely.",
                    )
            project = staging
            shutil.copytree(source, project, dirs_exist_ok=True)
            copied_content = project / "draft_content.json"
            content = json.loads(copied_content.read_text(encoding="utf-8-sig"))
            materials = (
                content.get("materials") if isinstance(content.get("materials"), dict) else {}
            )
            audio_rules = {rule.get("slot_id"): rule for rule in mapping.get("audio", [])}
            audio_slots = {
                slot.material_id: slot for slot in analysis.slots if slot.role == "background_music"
            }
            assets: list[dict[str, Any]] = []
            for material in materials.get("audios", []):
                if not isinstance(material, dict) or not material.get("id"):
                    continue
                slot_id = str(material["id"])
                if slot_id not in audio_rules or slot_id not in audio_slots:
                    continue
                raw = material.get("path")
                if not isinstance(raw, str) or not raw:
                    continue
                media = Path(raw)
                if not media.is_absolute():
                    media = source / media
                if not media.is_file():
                    raise TemplateInputError(
                        "required_asset_missing", "A selected music asset is missing."
                    )
                digest = self._hash(media)
                ext = media.suffix[:16]
                asset_name = f"{digest}{ext}"
                asset_dir = staging / "assets"
                asset_dir.mkdir(exist_ok=True)
                shutil.copyfile(media, asset_dir / asset_name)
                if self._hash(media) != digest:
                    raise TemplateInputError(
                        "source_changed_during_capture",
                        "A selected asset changed during capture.",
                        409,
                    )
                material["path"] = str((destination / "assets" / asset_name).resolve())
                assets.append(
                    {
                        "role": "background_music",
                        "slot_id": slot_id,
                        "file": f"assets/{asset_name}",
                        "sha256": digest,
                    }
                )
            copied_content.write_text(
                json.dumps(content, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
            )
            if self._hash(source_content) != initial_hash:
                raise TemplateInputError(
                    "source_changed_during_capture",
                    "The selected draft changed during capture.",
                    409,
                )
            manifest = {
                "schema_version": 1,
                "state": "captured_unverified",
                "source_hash": initial_hash,
                "mapping_hash": hashlib.sha256(
                    json.dumps(mapping, sort_keys=True).encode()
                ).hexdigest(),
                "format_version": analysis.format_version,
                "app_version": analysis.app_version,
                "capabilities": {"capture": True, "apply": False, "capcut_verified": False},
                "assets": assets,
            }
            (staging / "manifest.json").write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            if self._hash(source_content) != initial_hash:
                raise TemplateInputError(
                    "source_changed_during_capture",
                    "The selected draft changed during capture.",
                    409,
                )
            os.replace(staging, destination)
            return destination
        except Exception:
            shutil.rmtree(staging, ignore_errors=True)
            raise

    def _copy_immutable_version(
        self, current: TemplateVersionRecord, version: int, mapping: dict[str, Any]
    ) -> str:
        source = Path(current.snapshot_path)
        if not source.is_dir():
            raise TemplateInputError(
                "template_package_missing", "The saved template package is missing.", 409
            )
        destination = source.parent / f"v{version}"
        if destination.exists():
            raise TemplateInputError(
                "package_version_exists", "The target template version already exists.", 409
            )
        staging = Path(tempfile.mkdtemp(prefix=f".v{version}-", dir=source.parent))
        try:
            shutil.copytree(source, staging, dirs_exist_ok=True)
            content_path = staging / "draft_content.json"
            if content_path.is_file():
                content = json.loads(content_path.read_text(encoding="utf-8-sig"))
                materials = content.get("materials", {})
                audio_ids = {str(rule.get("slot_id")) for rule in mapping.get("audio", [])}
                for material in materials.get("audios", []) if isinstance(materials, dict) else []:
                    if not isinstance(material, dict) or str(material.get("id")) not in audio_ids:
                        continue
                    raw_path = material.get("path")
                    if isinstance(raw_path, str):
                        try:
                            relative = (
                                Path(raw_path).resolve().relative_to((source / "assets").resolve())
                            )
                        except (OSError, ValueError):
                            continue
                        material["path"] = str((destination / "assets" / relative).resolve())
                content_path.write_text(
                    json.dumps(content, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
                )
            mapping_hash = hashlib.sha256(json.dumps(mapping, sort_keys=True).encode()).hexdigest()
            manifest_path = staging / "manifest.json"
            if manifest_path.is_file():
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                manifest["mapping_hash"] = mapping_hash
                manifest["state"] = "captured_unverified"
                manifest_path.write_text(
                    json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
                )
            os.replace(staging, destination)
            return str(destination)
        except Exception:
            shutil.rmtree(staging, ignore_errors=True)
            raise

    def capture(
        self, draft_path: str | Path, name: str, mapping: dict[str, Any], set_default: bool = False
    ) -> TemplateRecord:
        source = self._validate_source(draft_path)
        analysis_json, analysis, content_hash = self._read(source)
        if any(
            warning.code == "text_contains_control_characters" for warning in analysis.warnings
        ):
            raise TemplateInputError(
                "text_encoding_invalid",
                "This project contains corrupted text characters. "
                "Fix the text in CapCut and save it again before capturing the template.",
            )
        if not any(slot.role == "main_video" for slot in analysis.slots):
            raise TemplateInputError(
                "main_video_not_found", "The selected draft has no replaceable main video."
            )
        validated = self._validated_mapping(mapping)
        if not validated["main_video"].get("use_entire_source", True):
            raise TemplateInputError(
                "unsupported_video_policy",
                "Reusable templates must use the entire new source video.",
            )
        slots = {slot.material_id: slot for slot in analysis.slots if slot.material_id}
        video_slot = validated["main_video"].get("slot_id")
        if video_slot not in slots or slots[video_slot].role != "main_video":
            raise TemplateInputError(
                "invalid_video_slot", "The selected main video slot does not exist in this draft."
            )
        for rule in validated["variables"]:
            slot = slots.get(rule.get("slot_id"))
            if slot is None or slot.role != "title_text":
                raise TemplateInputError(
                    "invalid_text_slot", "A selected text slot does not exist in this draft."
                )
        for rule in validated["audio"]:
            slot = slots.get(rule.get("slot_id"))
            if slot is None or slot.role not in ("background_music", "original_audio"):
                raise TemplateInputError(
                    "invalid_audio_slot", "A selected audio slot does not exist in this draft."
                )
        configured_slots = [
            *[rule.get("slot_id") for rule in validated["variables"]],
            *[rule.get("slot_id") for rule in validated["audio"]],
        ]
        if len(configured_slots) != len(set(configured_slots)):
            raise TemplateInputError(
                "duplicate_mapping_slot", "A slot may only be configured once."
            )
        template = TemplateRecord(
            id=str(uuid.uuid4()),
            name=name.strip(),
            kind="captured_template",
            source_path=self._normalized(source),
            status="needs_materialization",
            follow_latest=False,
        )
        if not template.name:
            raise TemplateInputError("template_name_required", "Template name must not be empty.")
        self.session.add(template)
        self.session.flush()
        try:
            snapshot = self._capture_package(template.id, 1, source, validated, analysis)
            version = TemplateVersionRecord(
                template_id=template.id,
                version=1,
                content_hash=content_hash,
                snapshot_path=str(snapshot),
                format_version=analysis.format_version,
                app_version=analysis.app_version,
                analysis_json=json.dumps(analysis_json),
                mapping_json=json.dumps(validated),
                fingerprint=analysis.fingerprint,
                features_json=json.dumps(analysis.features),
            )
            self.session.add(version)
            self.session.flush()
            template.current_version_id = version.id
            if (
                set_default
                or self.session.scalar(
                    select(TemplateRecord.id).where(TemplateRecord.is_default.is_(True))
                )
                is None
            ):
                for other in self.session.scalars(
                    select(TemplateRecord).where(TemplateRecord.is_default.is_(True))
                ):
                    other.is_default = False
                template.is_default = True
            self.session.commit()
            self.session.refresh(template)
            return template
        except Exception:
            self.session.rollback()
            shutil.rmtree(self.storage_root / template.id, ignore_errors=True)
            raise

    def _new_version(
        self,
        template: TemplateRecord,
        source: Path,
        version: int,
        previous: dict[str, Any] | None = None,
    ) -> TemplateVersionRecord:
        analysis_json, analysis, content_hash = self._read(source)
        mapping = self._default_mapping(analysis)
        if previous:
            valid = self._validated_mapping(previous)
            mapping = self._validated_mapping(valid)
        snapshot = self._snapshot(template.id, version, source)
        record = TemplateVersionRecord(
            template_id=template.id,
            version=version,
            content_hash=content_hash,
            snapshot_path=str(snapshot),
            format_version=analysis.format_version,
            app_version=analysis.app_version,
            analysis_json=json.dumps(analysis_json),
            mapping_json=json.dumps(mapping),
            fingerprint=analysis.fingerprint,
            features_json=json.dumps(analysis.features),
        )
        self.session.add(record)
        self.session.flush()
        template.current_version_id = record.id
        template.status = analysis.status
        template.updated_at = datetime.now(UTC)
        return record

    def discover(self) -> list[dict[str, Any]]:
        return self.discover_result()["items"]

    def discover_result(self) -> dict[str, Any]:
        root = discover_drafts_root(self.config)
        listing = list_drafts(root)
        if listing.state == "unavailable":
            return {"status": "unavailable", "reason": listing.reason, "items": []}
        imported = set(self.session.scalars(select(TemplateRecord.source_path)).all())
        result = []
        for draft in listing.drafts:
            if self._normalized(Path(draft.path)) in imported:
                continue
            try:
                analysis = analyze(load_draft(draft.path), config=self.config)
            except (OSError, ValueError):
                continue  # one unreadable draft must not hide every other draft
            result.append(self._candidate(draft, analysis))
        result.sort(key=lambda item: item["modified_at"], reverse=True)
        return {"status": listing.state, "reason": listing.reason, "items": result}

    def _candidate(self, draft: DraftInfo, analysis: DraftAnalysis) -> dict[str, Any]:
        return {
            "path": draft.path,
            "name": draft.name,
            "modified_at": draft.modified_at,
            "duration": draft.tm_duration,
            "cover": draft.cover,
            "empty": draft.empty,
            "importable": not draft.empty,
            "status": analysis.status,
            "warnings": [asdict(warning) for warning in analysis.warnings],
            "slots": [asdict(slot) for slot in analysis.slots],
            "analysis_summary": self._analysis_summary(analysis),
        }

    @staticmethod
    def _analysis_summary(analysis: DraftAnalysis) -> dict[str, Any]:
        return TemplateService._analysis_summary_from_json(
            asdict(analysis), TemplateService._default_mapping(analysis)
        )

    def import_draft(
        self, draft_path: str | Path, name: str | None = None, follow_latest: bool = False
    ) -> TemplateRecord:
        source = self.resolve_latest_draft() if follow_latest else self._validate_source(draft_path)
        normalized = self._normalized(source)
        existing = self.session.scalar(
            select(TemplateRecord).where(
                func.lower(TemplateRecord.source_path) == normalized.lower()
            )
        )
        if existing:
            existing.source_path = normalized
            if follow_latest:
                existing.follow_latest = True
                self.session.commit()
            return existing
        try:
            metadata = load_draft(source).meta
        except (OSError, ValueError) as exc:
            raise TemplateInputError("draft_unreadable", "Draft content could not be read.") from exc
        _, analysis, _ = self._read(source)
        if metadata.get("tm_duration") == 0 or not any(
            slot.role == "main_video" for slot in analysis.slots
        ):
            raise TemplateInputError("empty_draft", "Empty drafts cannot be imported.")
        template = TemplateRecord(
            id=str(uuid.uuid4()),
            name=name or str(metadata.get("draft_name") or source.name),
            kind="draft_project",
            source_path=normalized,
            status=analysis.status,
            follow_latest=follow_latest,
        )
        self.session.add(template)
        self.session.flush()
        try:
            self._new_version(template, source, 1)
        except Exception:
            self.session.rollback()
            shutil.rmtree(self.storage_root / template.id, ignore_errors=True)
            raise
        if (
            self.session.scalar(
                select(TemplateRecord.id).where(TemplateRecord.is_default.is_(True))
            )
            is None
        ):
            template.is_default = True
        self.session.commit()
        self.session.refresh(template)
        return template

    def set_default(self, template_id: str) -> TemplateRecord:
        template = self.get(template_id)
        for other in self.session.scalars(
            select(TemplateRecord).where(TemplateRecord.is_default.is_(True))
        ):
            other.is_default = False
        template.is_default = True
        self.session.commit()
        self.session.refresh(template)
        return template

    def add_version_from_draft(self, template_id: str, draft_path: str | Path) -> TemplateRecord:
        """Add a new version taken from another (variant) project; never overwrites old versions."""
        template = self.get(template_id)
        source = self._validate_source(draft_path)
        normalized = self._normalized(source)
        clash = self.session.scalar(
            select(TemplateRecord).where(
                func.lower(TemplateRecord.source_path) == normalized.lower(),
                TemplateRecord.id != template.id,
            )
        )
        if clash is not None:
            raise TemplateInputError(
                "draft_is_other_template", "That project is already another template."
            )
        current = self.version(template.current_version_id)
        template.source_path = normalized
        self._new_version(template, source, current.version + 1, json.loads(current.mapping_json))
        self.session.commit()
        self.session.refresh(template)
        return template

    def resolve_latest_draft(self) -> Path:
        listing = list_drafts(discover_drafts_root(self.config))
        prefix = self.config.generated_draft_prefix.casefold()
        draft = next(
            (
                item
                for item in listing.drafts
                if not item.empty and not is_generated_draft(Path(item.path), prefix)
            ),
            None,
        )
        if draft is None:
            raise TemplateInputError(
                "latest_draft_not_found", "No eligible non-empty draft was found.", 404
            )
        return self._validate_source(draft.path)

    def refresh(self, template_id: str) -> TemplateRecord:
        template = self.get(template_id)
        if template.kind == "captured_template":
            # A captured package is self-contained and immutable; a changed source draft
            # must never rewrite it (new versions come only from update_mapping/capture).
            return template
        if template.follow_latest:
            try:
                resolved_source = self._normalized(self.resolve_latest_draft())
                existing = self.session.scalar(
                    select(TemplateRecord).where(
                        func.lower(TemplateRecord.source_path) == resolved_source.lower(),
                        TemplateRecord.id != template.id,
                    )
                )
                if existing is not None:
                    template.follow_latest = False
                    existing.follow_latest = True
                    template = existing
                template.source_path = resolved_source
            except TemplateInputError as error:
                if error.code != "latest_draft_not_found":
                    raise
        if (
            not template.source_path
            or not Path(template.source_path).is_dir()
            or not (Path(template.source_path) / "draft_content.json").is_file()
        ):
            template.status = "missing_source"
            template.updated_at = datetime.now(UTC)
            self.session.commit()
            return template
        current = self.version(template.current_version_id)
        digest = self._hash(Path(template.source_path) / "draft_content.json")
        if digest != current.content_hash:
            old_mapping = json.loads(current.mapping_json)
            self._new_version(
                template, Path(template.source_path), current.version + 1, old_mapping
            )
        self.session.commit()
        self.session.refresh(template)
        return template

    def update_mapping(self, template_id: str, mapping: dict[str, Any]) -> TemplateRecord:
        template = self.get(template_id)
        current = self.version(template.current_version_id)
        validated = self._validated_mapping(mapping)
        if not validated["main_video"].get("use_entire_source", True):
            raise TemplateInputError(
                "unsupported_video_policy",
                "Reusable templates must use the entire new source video.",
            )
        snapshot_path = self._copy_immutable_version(current, current.version + 1, validated)
        try:
            version = TemplateVersionRecord(
                template_id=template.id,
                version=current.version + 1,
                content_hash=current.content_hash,
                snapshot_path=snapshot_path,
                format_version=current.format_version,
                app_version=current.app_version,
                analysis_json=current.analysis_json,
                mapping_json=json.dumps(validated),
                fingerprint=current.fingerprint,
                features_json=current.features_json,
            )
            self.session.add(version)
            self.session.flush()
            template.current_version_id = version.id
            self.session.commit()
            self.session.refresh(template)
            return template
        except Exception:
            self.session.rollback()
            shutil.rmtree(snapshot_path, ignore_errors=True)
            raise

    def get(self, template_id: str) -> TemplateRecord:
        template = self.session.get(TemplateRecord, template_id)
        if template is None:
            raise TemplateInputError("template_not_found", "Template was not found.", 404)
        return template

    def version(self, version_id: int | None) -> TemplateVersionRecord:
        version = self.session.get(TemplateVersionRecord, version_id) if version_id else None
        if version is None:
            raise TemplateInputError(
                "template_version_not_found", "Template version was not found.", 404
            )
        return version

    def list(self) -> list[TemplateRecord]:
        return list(
            self.session.scalars(
                select(TemplateRecord).order_by(TemplateRecord.created_at.desc())
            ).all()
        )

    def versions(self, template_id: str) -> list[TemplateVersionRecord]:
        return list(
            self.session.scalars(
                select(TemplateVersionRecord)
                .where(TemplateVersionRecord.template_id == template_id)
                .order_by(TemplateVersionRecord.version)
            ).all()
        )

    def delete(self, template_id: str) -> None:
        template = self.get(template_id)
        snapshot = self.storage_root / template.id
        in_use = self.session.scalar(
            select(JobRecord.id).where(
                JobRecord.status.in_(
                    ("QUEUED", "OPENING_CAPCUT", "EDITING", "EXPORTING", "VERIFYING_OUTPUT")
                ),
                JobRecord.template_path.startswith(str(snapshot), autoescape=True),
            )
        )
        if in_use is not None:
            raise TemplateInputError(
                "template_in_use", "A job that uses this template is still active.", 409
            )
        was_default = template.is_default
        for version in self.versions(template_id):
            self.session.delete(version)
        self.session.delete(template)
        self.session.flush()
        if was_default:
            successor = self.session.scalar(
                select(TemplateRecord).order_by(TemplateRecord.last_used_at.desc().nulls_last())
            )
            if successor is not None:
                successor.is_default = True
        self.session.commit()
        shutil.rmtree(snapshot, ignore_errors=True)

    def capcut_status(self) -> dict[str, Any]:
        try:
            return asdict(discover_capcut(self.config))
        except OSError:
            return {
                "state": "unavailable",
                "installed": False,
                "exe_path": None,
                "version": None,
                "drafts_root": self.config.capcut_drafts_root,
                "drafts_state": "unavailable",
                "draft_count": 0,
                "running": False,
                "reason": "capcut_discovery_failed",
                "drafts_reason": "drafts_root_unreadable",
            }

    def summary(self, template: TemplateRecord) -> dict[str, Any]:
        version = self.version(template.current_version_id)
        analysis = json.loads(version.analysis_json)
        cover = Path(version.snapshot_path) / "draft_cover.jpg"
        return {
            "id": template.id,
            "name": template.name,
            "kind": template.kind,
            "status": template.status,
            "follow_latest": template.follow_latest,
            "source_path": template.source_path,
            "cover_url": f"/api/v1/templates/{template.id}/cover" if cover.is_file() else None,
            "version": version.version,
            "warnings": analysis.get("warnings", []),
            "analysis_summary": self._analysis_summary_from_json(
                analysis, self._upgrade_mapping(json.loads(version.mapping_json))
            ),
            "is_default": template.is_default,
            "fingerprint": version.fingerprint,
            "last_used_at": template.last_used_at,
        }

    @staticmethod
    def _analysis_summary_from_json(
        analysis: dict[str, Any], mapping: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        video = next(
            (slot for slot in analysis.get("slots", []) if slot.get("role") == "main_video"), None
        )
        title = next(
            (slot for slot in analysis.get("slots", []) if slot.get("role") == "title_text"), None
        )
        return {
            "main_video": video.get("detail") if video else None,
            "canvas": analysis.get("canvas", {}),
            "fps": analysis.get("fps"),
            "duration_us": analysis.get("duration_us"),
            "title_pattern": (title or {}).get("detail", {}).get("pattern"),
            "music_policy": next(
                (
                    rule.get("policy")
                    for rule in (mapping or {}).get("audio", [])
                    if rule.get("policy")
                ),
                None,
            ),
            "fingerprint": analysis.get("fingerprint"),
            "item_count": len(analysis.get("inventory", [])),
        }

    def detail(self, template_id: str) -> dict[str, Any]:
        template = self.get(template_id)
        version = self.version(template.current_version_id)
        return {
            **self.summary(template),
            "analysis": json.loads(version.analysis_json),
            "mapping": self._validated_mapping(json.loads(version.mapping_json)),
            "versions": [
                {
                    "version": item.version,
                    "content_hash": item.content_hash,
                    "created_at": item.created_at,
                }
                for item in self.versions(template_id)
            ],
        }

    def cover_path(self, template_id: str) -> Path:
        template = self.get(template_id)
        path = Path(self.version(template.current_version_id).snapshot_path) / "draft_cover.jpg"
        if not path.is_file():
            raise TemplateInputError("cover_not_found", "Template cover was not found.", 404)
        return path
