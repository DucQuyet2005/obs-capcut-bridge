from __future__ import annotations

import json
import math
import uuid
from decimal import ROUND_HALF_UP, Decimal
from difflib import SequenceMatcher
from typing import Any


class TimelineApplyError(ValueError):
    def __init__(self, code: str, detail: str) -> None:
        super().__init__(detail)
        self.code = code


def _segments(
    content: dict[str, Any], track_type: str
) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    tracks = content.get("tracks")
    if not isinstance(tracks, list):
        return []
    return [
        (track, segment)
        for track in tracks
        if isinstance(track, dict) and str(track.get("type", "")).casefold() == track_type
        for segment in track.get("segments", [])
        if isinstance(segment, dict)
    ]


def _frame_aligned_duration(source_duration_us: int, speed: float, fps: float) -> int:
    if source_duration_us <= 0 or speed <= 0 or fps <= 0:
        raise TimelineApplyError(
            "invalid_duration", "Video duration, speed, and frame rate must be positive."
        )
    frames = int(
        (
            Decimal(source_duration_us)
            / Decimal(str(speed))
            * Decimal(str(fps))
            / Decimal(1_000_000)
        ).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    )
    if frames < 1:
        raise TimelineApplyError(
            "duration_below_one_frame", "The source is shorter than one output frame at this speed."
        )
    return int(
        (Decimal(frames) * Decimal(1_000_000) / Decimal(str(fps))).quantize(
            Decimal(1), rounding=ROUND_HALF_UP
        )
    )


def _rebase_text_styles(payload: dict[str, Any], old_text: str, new_text: str) -> None:
    styles = payload.get("styles")
    if not isinstance(styles, list) or not styles:
        return

    ranges: list[tuple[int, int, dict[str, Any]]] = []
    for style in styles:
        if not isinstance(style, dict):
            return
        span = style.get("range")
        if (
            not isinstance(span, list)
            or len(span) != 2
            or not all(isinstance(index, int) for index in span)
            or span[0] < 0
            or span[1] < span[0]
        ):
            return
        start, end = span
        if start < end:
            ranges.append((start, end, style))
    if not ranges:
        return

    old_styles: list[dict[str, Any] | None] = [None] * len(old_text)
    for start, end, style in ranges:
        for index in range(start, min(end, len(old_text))):
            old_styles[index] = style

    def nearest_old_style(index: int) -> dict[str, Any] | None:
        return next(
            (
                old_styles[candidate]
                for distance in range(len(old_styles))
                for candidate in (index - distance, index + distance)
                if 0 <= candidate < len(old_styles) and old_styles[candidate] is not None
            ),
            None,
        )

    new_styles: list[dict[str, Any] | None] = [None] * len(new_text)
    for operation, old_start, old_end, new_start, new_end in SequenceMatcher(
        None, old_text, new_text, autojunk=False
    ).get_opcodes():
        if operation == "equal":
            new_styles[new_start:new_end] = old_styles[old_start:old_end]
            continue
        new_count = new_end - new_start
        if not new_count:
            continue
        old_count = old_end - old_start
        for offset in range(new_count):
            old_index = (
                old_start + min(old_count - 1, offset * old_count // new_count)
                if old_count
                else old_start - 1
            )
            style = old_styles[old_index] if 0 <= old_index < len(old_styles) else None
            new_styles[new_start + offset] = style or nearest_old_style(old_index)

    for index, style in enumerate(new_styles):
        if style is None:
            new_styles[index] = nearest_old_style(index)
    if any(style is None for style in new_styles):
        return

    rebased: list[dict[str, Any]] = []
    run_start = 0
    for index in range(1, len(new_styles) + 1):
        if index < len(new_styles) and new_styles[index] == new_styles[run_start]:
            continue
        style = dict(new_styles[run_start] or {})
        style["range"] = [run_start, index]
        rebased.append(style)
        run_start = index
    payload["styles"] = rebased


def _set_text(material: dict[str, Any], value: str) -> None:
    if any(
        (ord(char) < 32 and char not in "\r\n\t") or 0x7F <= ord(char) <= 0x9F
        for char in value
    ):
        raise TimelineApplyError(
            "invalid_text_characters",
            "Text cannot contain control characters; check its encoding and paste it again.",
        )
    raw = material.get("content")
    if not isinstance(raw, str):
        raise TimelineApplyError(
            "unsupported_text_content",
            "A selected text material has an unsupported content format.",
        )
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise TimelineApplyError(
            "unsupported_text_content", "A selected text material is not valid JSON."
        ) from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("text"), str):
        raise TimelineApplyError(
            "unsupported_text_content", "A selected text material has no editable text field."
        )
    _rebase_text_styles(payload, payload["text"], value)
    payload["text"] = value
    material["content"] = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def apply_mapping(
    content: dict[str, Any],
    mapping: dict[str, Any],
    *,
    video_path: str,
    source_duration_us: int,
    text_values: dict[str, str],
) -> tuple[dict[str, Any], int]:
    """Apply the supported English-learning mapping to a detached draft JSON object."""
    result = json.loads(json.dumps(content))
    materials = result.get("materials")
    if not isinstance(materials, dict):
        raise TimelineApplyError("materials_missing", "The template has no material inventory.")
    video_slot = mapping.get("main_video", {}).get("slot_id")
    video_material = next(
        (
            item
            for item in materials.get("videos", [])
            if isinstance(item, dict) and str(item.get("id")) == str(video_slot)
        ),
        None,
    )
    video_segments = [
        segment
        for _, segment in _segments(result, "video")
        if str(segment.get("material_id")) == str(video_slot)
    ]
    if video_material is None or len(video_segments) != 1:
        raise TimelineApplyError(
            "video_slot_ambiguous",
            "The selected main video slot must resolve to exactly one material and segment.",
        )
    segment = video_segments[0]
    speed = mapping.get("main_video", {}).get("speed") or segment.get("speed") or 1.0
    try:
        speed = float(speed)
        fps = float(result.get("fps") or 30)
    except (TypeError, ValueError) as exc:
        raise TimelineApplyError(
            "invalid_timeline_rate", "The template speed or frame rate is invalid."
        ) from exc
    target_duration_us = _frame_aligned_duration(source_duration_us, speed, fps)
    video_material["path"] = video_path
    source_range = segment.get("source_timerange")
    target_range = segment.get("target_timerange")
    if not isinstance(source_range, dict) or not isinstance(target_range, dict):
        raise TimelineApplyError(
            "video_timerange_missing", "The selected video segment has no supported time ranges."
        )
    source_range["start"] = 0
    source_range["duration"] = int(source_duration_us)
    target_range["start"] = 0
    target_range["duration"] = target_duration_us
    segment["speed"] = speed

    text_materials = {
        str(item.get("id")): item for item in materials.get("texts", []) if isinstance(item, dict)
    }
    for rule in mapping.get("variables", []):
        if rule.get("source") == "keep":
            continue
        slot_id = str(rule.get("slot_id"))
        if slot_id not in text_values:
            raise TimelineApplyError(
                "text_value_missing", f"A value is required for text slot {slot_id}."
            )
        value = text_values[slot_id]
        max_chars = rule.get("max_chars")
        if max_chars is not None and len(value) > int(max_chars):
            raise TimelineApplyError(
                "text_too_long", f"Text slot {slot_id} exceeds its configured character limit."
            )
        material = text_materials.get(slot_id)
        if material is None:
            raise TimelineApplyError(
                "text_slot_missing", f"Text slot {slot_id} is missing from the template."
            )
        if rule.get("keep_other_lines") and "\n" not in value and "\r" not in value:
            raw_content = material.get("content")
            if isinstance(raw_content, str):
                try:
                    existing_text = json.loads(raw_content).get("text")
                except (json.JSONDecodeError, AttributeError):
                    existing_text = None
                if isinstance(existing_text, str):
                    lines = existing_text.splitlines()
                    if len(lines) > 1:
                        value = "\n".join([value, *lines[1:]])
        _set_text(material, value)
        matches = [
            segment
            for _, segment in _segments(result, "text")
            if str(segment.get("material_id")) == slot_id
        ]
        if len(matches) != 1:
            raise TimelineApplyError(
                "text_segment_ambiguous",
                f"Text slot {slot_id} must map to exactly one timeline segment.",
            )
        timerange = matches[0].get("target_timerange")
        if not isinstance(timerange, dict):
            raise TimelineApplyError(
                "text_timerange_missing", f"Text slot {slot_id} has no timeline range."
            )
        start = int(timerange.get("start", 0))
        remaining = target_duration_us - start
        if remaining <= 0:
            raise TimelineApplyError(
                "text_outside_video", f"Text slot {slot_id} starts after the new video ends."
            )
        timerange["duration"] = min(int(timerange.get("duration", remaining)), remaining)

    audio_materials = {
        str(item.get("id")): item for item in materials.get("audios", []) if isinstance(item, dict)
    }
    audio_segments = _segments(result, "audio")
    for rule in mapping.get("audio", []):
        slot_id = str(rule.get("slot_id"))
        if slot_id not in audio_materials:
            raise TimelineApplyError(
                "audio_slot_missing", f"Audio slot {slot_id} is missing from the template."
            )
        if rule.get("policy") == "keep":
            continue
        selected = [
            (track, segment)
            for track, segment in audio_segments
            if str(segment.get("material_id")) == slot_id
        ]
        if len(selected) != 1:
            raise TimelineApplyError(
                "audio_segment_ambiguous",
                f"Audio slot {slot_id} must map to exactly one timeline segment.",
            )
        track, original = selected[0]
        source_range = original.get("source_timerange")
        target_range = original.get("target_timerange")
        if not isinstance(source_range, dict) or not isinstance(target_range, dict):
            raise TimelineApplyError(
                "audio_timerange_missing", f"Audio slot {slot_id} has no supported time ranges."
            )
        available = int(source_range.get("duration", 0))
        if available <= 0:
            raise TimelineApplyError(
                "audio_duration_missing", f"Audio slot {slot_id} has no source duration."
            )
        if rule.get("fade_out_us"):
            raise TimelineApplyError(
                "audio_fade_unsupported", "Configured music fade timing is not supported yet."
            )
        start = int(source_range.get("start", 0))
        target_start = int(target_range.get("start", 0))
        if target_start != 0:
            raise TimelineApplyError(
                "audio_offset_unsupported",
                "Background music must begin at timeline zero in this version.",
            )
        if rule.get("policy") == "loop":
            repeats = math.ceil(target_duration_us / available)
            if repeats > 500:
                raise TimelineApplyError(
                    "audio_loop_limit",
                    "The selected music would require too many repeated segments.",
                )
            track["segments"] = [s for s in track.get("segments", []) if s is not original]
            remaining = target_duration_us
            cursor = 0
            for index in range(repeats):
                segment_copy = json.loads(json.dumps(original))
                if index:
                    segment_copy["id"] = str(uuid.uuid4()).upper()
                piece = min(available, remaining)
                segment_copy["source_timerange"]["start"] = start
                segment_copy["source_timerange"]["duration"] = piece
                segment_copy["target_timerange"]["start"] = cursor
                segment_copy["target_timerange"]["duration"] = piece
                track["segments"].append(segment_copy)
                cursor += piece
                remaining -= piece
        elif rule.get("policy") in ("trim", "stop"):
            if available < target_duration_us:
                raise TimelineApplyError(
                    "music_shorter_than_video",
                    f"Audio slot {slot_id} ends before the video; choose the explicit loop policy to fill the video duration.",
                )
            duration = min(available, target_duration_us)
            source_range["duration"] = duration
            target_range["start"] = 0
            target_range["duration"] = duration
        else:
            raise TimelineApplyError(
                "audio_policy_unsupported", f"Audio policy for slot {slot_id} is not supported."
            )

    result["duration"] = target_duration_us
    return result, target_duration_us
