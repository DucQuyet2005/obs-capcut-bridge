import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.core.config import Settings, settings
from app.integrations.capcut.fingerprint import (
    build_inventory,
    fingerprint,
    style_features,
)
from app.integrations.capcut.models import DraftAnalysis, DraftSlot, DraftWarning

# Generic "counter" detector: "<word> <number>" (e.g. "Episode 12", "Part 3").
# Nothing here is specific to one kind of video; the matched pattern is stored per template.
_COUNTER_PATTERN = re.compile(r"\b([^\W\d_]+)\s*(\d+)\b")


class DraftReadError(ValueError):
    def __init__(self, code: str, path: str):
        self.code = code
        self.path = path
        super().__init__(f"{code}: {path}")


@dataclass(frozen=True)
class DraftData:
    content: dict[str, Any]
    meta: dict[str, Any]
    path: Path


def _read_json(path: Path, *, required: bool, label: str) -> dict[str, Any]:
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError as exc:
        if required:
            raise DraftReadError(f"{label}_missing", str(path)) from exc
        return {}
    except (OSError, UnicodeError) as exc:
        raise DraftReadError(f"{label}_unreadable", str(path)) from exc
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, RecursionError) as exc:
        raise DraftReadError(f"invalid_{label}_json", str(path)) from exc
    if not isinstance(data, dict):
        raise DraftReadError(f"invalid_{label}_shape", str(path))
    return data


def load_draft(path: str | Path) -> DraftData:
    draft_path = Path(path)
    content_path = draft_path if draft_path.name == "draft_content.json" else draft_path / "draft_content.json"
    meta_path = content_path.parent / "draft_meta_info.json"
    return DraftData(
        content=_read_json(content_path, required=True, label="draft_content"),
        meta=_read_json(meta_path, required=False, label="draft_meta"),
        path=content_path.parent,
    )


def _items(container: Any, key: str) -> list[dict[str, Any]]:
    if not isinstance(container, dict) or not isinstance(container.get(key), list):
        return []
    return [item for item in container[key] if isinstance(item, dict)]


def _text_value(raw: Any) -> str:
    if not isinstance(raw, str):
        return ""
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return raw
    if isinstance(parsed, dict) and isinstance(parsed.get("text"), str):
        return parsed["text"]
    return raw


def _material_map(materials: dict[str, Any], category: str) -> dict[str, dict[str, Any]]:
    return {
        str(item.get("id")): item
        for item in _items(materials, category)
        if item.get("id") is not None
    }


def _duration(segment: dict[str, Any]) -> int:
    target = segment.get("target_timerange")
    if isinstance(target, dict) and isinstance(target.get("duration"), (int, float)):
        return max(0, int(target["duration"]))
    source = segment.get("source_timerange")
    if isinstance(source, dict) and isinstance(source.get("duration"), (int, float)):
        return max(0, int(source["duration"]))
    return 0


def _path_exists(material: dict[str, Any], draft_dir: Path | None = None) -> bool | None:
    raw_path = material.get("path")
    if not isinstance(raw_path, str) or not raw_path:
        return None
    media_path = Path(raw_path)
    if not media_path.is_absolute() and draft_dir is not None:
        media_path = draft_dir / media_path
    try:
        return media_path.is_file()
    except OSError:
        return False


def analyze(
    content: dict[str, Any] | DraftData,
    meta: dict[str, Any] | None = None,
    config: Settings = settings,
) -> DraftAnalysis:
    draft_dir: Path | None = None
    if isinstance(content, DraftData):
        draft_dir = content.path
        meta = content.meta if meta is None else meta
        content = content.content
    meta = meta or {}
    materials = content.get("materials") if isinstance(content.get("materials"), dict) else {}
    videos = _material_map(materials, "videos")
    texts = _material_map(materials, "texts")
    audios = _material_map(materials, "audios")
    speeds = _material_map(materials, "speeds")
    tracks = [track for track in _items(content, "tracks")]
    video_tracks = [track for track in tracks if str(track.get("type", "")).casefold() == "video"]
    candidates: list[tuple[dict[str, Any], dict[str, Any], dict[str, Any]]] = []
    for track in video_tracks:
        for segment in _items(track, "segments"):
            material_id = str(segment.get("material_id", ""))
            material = videos.get(material_id)
            if material and str(material.get("category_name", "")).casefold() == "local":
                candidates.append((track, segment, material))
    candidates.sort(key=lambda item: _duration(item[1]), reverse=True)
    warnings: list[DraftWarning] = []
    if not video_tracks:
        warnings.append(DraftWarning("no_video_track"))
    if len(candidates) > 1:
        warnings.append(DraftWarning("multiple_video_candidates"))

    slots: list[DraftSlot] = []
    main_candidate = candidates[0] if candidates else None
    if main_candidate:
        track, segment, material = main_candidate
        segment_speed = segment.get("speed")
        speed_id = next(
            (str(ref) for ref in segment.get("extra_material_refs", []) if str(ref) in speeds),
            None,
        ) if isinstance(segment.get("extra_material_refs", []), list) else None
        speed_material = speeds.get(speed_id) if speed_id else None
        material_speed = speed_material.get("speed") if speed_material else None
        speed = segment_speed if segment_speed is not None else material_speed
        slots.append(
            DraftSlot(
                role="main_video",
                track_type="video",
                segment_id=str(segment.get("id")) if segment.get("id") is not None else None,
                material_id=str(segment.get("material_id")) if segment.get("material_id") is not None else None,
                confidence=0.95 if len(candidates) == 1 else 0.7,
                detail={
                    "duration_us": _duration(segment),
                    "source_duration_us": _source_duration(segment),
                    "speed": speed,
                    "segment_speed": segment_speed,
                    "material_speed": material_speed,
                    "speed_matches_material": (
                        segment_speed == material_speed
                        if segment_speed is not None and material_speed is not None
                        else None
                    ),
                    "speed_material_id": speed_id,
                    "path": material.get("path"),
                    "track_id": track.get("id"),
                },
            )
        )
        if _path_exists(material, draft_dir) is False:
            warnings.append(DraftWarning("missing_media:main_video", str(material.get("path"))))
    selected_segment_id = (
        str(main_candidate[1].get("id")) if main_candidate and main_candidate[1].get("id") is not None else None
    )
    for track in video_tracks:
        for segment in _items(track, "segments"):
            segment_id = str(segment.get("id")) if segment.get("id") is not None else None
            if segment_id == selected_segment_id:
                continue
            material_id = str(segment.get("material_id", ""))
            material = videos.get(material_id, {})
            slots.append(
                DraftSlot(
                    role="overlay" if material else "other",
                    track_type="video",
                    segment_id=segment_id,
                    material_id=material_id or None,
                    confidence=0.45,
                    detail={"duration_us": _duration(segment), "path": material.get("path")},
                )
            )
            if _path_exists(material, draft_dir) is False:
                warnings.append(DraftWarning(f"missing_media:{'overlay' if material else 'other'}", str(material.get("path"))))

    text_segments = {
        str(segment.get("material_id")): segment
        for track in tracks
        if str(track.get("type", "")).casefold() == "text"
        for segment in _items(track, "segments")
    }
    title_candidates: list[tuple[dict[str, Any], dict[str, Any], str]] = []
    for material_id, material in texts.items():
        text = _text_value(material.get("content"))
        if text:
            if any(
                (ord(char) < 32 and char not in "\r\n\t") or 0x7F <= ord(char) <= 0x9F
                for char in text
            ):
                warnings.append(DraftWarning("text_contains_control_characters"))
            title_candidates.append((material, text_segments.get(material_id, {}), text))
    matched = next(
        (candidate for candidate in title_candidates if _COUNTER_PATTERN.search(candidate[2])),
        None,
    )
    if matched:
        material, segment, text = matched
        counter = _COUNTER_PATTERN.search(text)
        confidence = 0.95
        detail = {
            "pattern": f"{counter.group(1)} {{n}}",
            "kind": "counter",
            "n": int(counter.group(2)),
            "text": text,
        }
    elif title_candidates:
        material, segment, text = title_candidates[0]
        confidence = 0.55
        detail = {"pattern": None, "text": text}
    else:
        material = segment = {}
        confidence = 0.0
        detail = {"pattern": None}
    if title_candidates:
        slots.append(
            DraftSlot(
                role="title_text",
                track_type="text",
                segment_id=str(segment.get("id")) if segment.get("id") is not None else None,
                material_id=str(material.get("id")) if material.get("id") is not None else None,
                confidence=confidence,
                detail=detail,
            )
        )
        for extra_material, extra_segment, extra_text in title_candidates:
            if extra_material is material:
                continue
            slots.append(
                DraftSlot(
                    role="other",
                    track_type="text",
                    segment_id=str(extra_segment.get("id")) if extra_segment.get("id") is not None else None,
                    material_id=str(extra_material.get("id"))
                    if extra_material.get("id") is not None
                    else None,
                    confidence=0.4,
                    detail={"text": extra_text},
                )
            )

    audio_segments = {
        str(segment.get("material_id")): (track, segment)
        for track in tracks
        if str(track.get("type", "")).casefold() == "audio"
        for segment in _items(track, "segments")
    }
    for material_id, material in audios.items():
        audio_type = str(material.get("type", "")).casefold()
        if audio_type == "music":
            role = "background_music"
        elif audio_type == "extract_music":
            role = "original_audio"
        else:
            role = "other"
        track, segment = audio_segments.get(material_id, ({}, {}))
        slots.append(
            DraftSlot(
                role=role,
                track_type="audio",
                segment_id=str(segment.get("id")) if segment.get("id") is not None else None,
                material_id=material_id,
                confidence=0.95 if role != "other" else 0.4,
                detail={"audio_type": audio_type, "path": material.get("path"), "track_id": track.get("id")},
            )
        )
        if _path_exists(material, draft_dir) is False:
            warnings.append(DraftWarning(f"missing_media:{role}", str(material.get("path"))))

    canvas_config = content.get("canvas_config")
    canvas_config = canvas_config if isinstance(canvas_config, dict) else {}
    canvas = {
        key: canvas_config.get(key)
        for key in ("width", "height", "ratio", "background")
        if key in canvas_config
    }
    fps_value = content.get("fps")
    fps = float(fps_value) if isinstance(fps_value, (int, float)) else None
    duration = max((_segment_end(segment) for track in tracks for segment in _items(track, "segments")), default=0)
    duration_us = duration or (int(content["duration"]) if isinstance(content.get("duration"), (int, float)) else None)
    format_version = str(content["new_version"]) if content.get("new_version") is not None else None
    platform = content.get("platform")
    app_version = platform.get("app_version") if isinstance(platform, dict) else None
    app_version = str(app_version) if app_version is not None else None
    has_compound = bool(_items(materials, "drafts"))
    if has_compound:
        warnings.append(DraftWarning("contains_compound_clip"))
    inventory = build_inventory(content)
    features = style_features(inventory, canvas, fps, has_compound=has_compound)
    if format_version not in config.verified_format_versions:
        warnings.append(DraftWarning("unverified_format_version", format_version))

    cloud_template_id = meta.get("draft_cloud_template_id")
    local_material = any(
        str(item.get("category_name", "")).casefold() == "local" for item in videos.values()
    )
    if cloud_template_id and not local_material:
        warnings.append(DraftWarning("cloud_template_not_materialized"))
        status = "needs_materialization"
    elif not slots or not any(slot.role == "main_video" for slot in slots):
        status = "incompatible"
    elif any(slot.role == "main_video" and slot.confidence < 0.8 for slot in slots):
        status = "needs_mapping"
    else:
        status = "ready"
    return DraftAnalysis(
        canvas=canvas,
        fps=fps,
        duration_us=duration_us,
        format_version=format_version,
        app_version=app_version,
        slots=slots,
        warnings=warnings,
        status=status,
        inventory=inventory,
        fingerprint=fingerprint(features),
        features=features,
    )


def _source_duration(segment: dict[str, Any]) -> int | None:
    source = segment.get("source_timerange")
    duration = source.get("duration") if isinstance(source, dict) else None
    return int(duration) if isinstance(duration, (int, float)) else None


def _segment_end(segment: dict[str, Any]) -> int:
    target = segment.get("target_timerange")
    if not isinstance(target, dict):
        return 0
    start, duration = target.get("start", 0), target.get("duration", 0)
    if isinstance(start, (int, float)) and isinstance(duration, (int, float)):
        return int(start + duration)
    return 0
