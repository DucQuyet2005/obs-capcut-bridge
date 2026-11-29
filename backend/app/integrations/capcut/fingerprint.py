"""Generic timeline inventory and style fingerprint for CapCut drafts.

Pure functions, no I/O. The inventory describes *every* segment of *every* track without
knowing in advance which effects/animations/etc. exist: referenced materials are resolved
across all ``materials.<category>`` lists and recorded by category plus stable identifiers.
Features deliberately exclude content (media paths, text, durations, random uuids) so two
projects edited in the same style share one fingerprint.
"""

from __future__ import annotations

import colorsys
import hashlib
from typing import Any

# CapCut-internal audio processing helpers that vary between otherwise identical projects
# and carry no visible style; `speeds` is already captured by the segment speed feature.
_NOISE_CATEGORIES = frozenset({"sound_channel_mappings", "vocal_separations", "beats", "speeds"})
_STABLE_ID_KEYS = ("resource_id", "effect_id", "effect_resource_id")
_TEXT_STYLE_KEYS = (
    "font_name",
    "font_id",
    "font_size",
    "text_color",
    "alignment",
    "bold_width",
    "line_spacing",
)


def _dict_items(container: Any, key: str) -> list[dict[str, Any]]:
    if not isinstance(container, dict) or not isinstance(container.get(key), list):
        return []
    return [item for item in container[key] if isinstance(item, dict)]


def _material_index(materials: dict[str, Any]) -> dict[str, tuple[str, dict[str, Any]]]:
    index: dict[str, tuple[str, dict[str, Any]]] = {}
    for category, items in materials.items():
        if not isinstance(items, list):
            continue
        for item in items:
            if isinstance(item, dict) and item.get("id") is not None:
                index[str(item["id"])] = (category, item)
    return index


def _stable_ids(material: dict[str, Any], depth: int = 1) -> list[str]:
    found: list[str] = []
    for key in _STABLE_ID_KEYS:
        value = material.get(key)
        if isinstance(value, (str, int)) and str(value):
            found.append(f"{key}={value}")
    if depth > 0:
        for value in material.values():
            if isinstance(value, list):
                for child in value:
                    if isinstance(child, dict):
                        found.extend(_stable_ids(child, depth - 1))
    return found


def _round(value: Any) -> Any:
    return round(value, 3) if isinstance(value, float) else value


def _color_bucket(value: Any) -> Any:
    """Coarse colour family so tiny shade differences (#ff2b2b vs #ff2929) are not 'style'."""
    if not (isinstance(value, str) and len(value) == 7 and value.startswith("#")):
        return value
    try:
        red, green, blue = (int(value[i : i + 2], 16) / 255 for i in (1, 3, 5))
    except ValueError:
        return value
    hue, saturation, brightness = colorsys.rgb_to_hsv(red, green, blue)
    sat_level = 0 if saturation < 0.2 else 1 if saturation < 0.6 else 2
    val_level = 0 if brightness < 0.25 else 1 if brightness < 0.6 else 2
    return f"hue{int(hue * 24) % 24}.s{sat_level}.v{val_level}"


def _clip_features(clip: Any) -> list[str]:
    if not isinstance(clip, dict):
        return []
    scale = clip.get("scale") if isinstance(clip.get("scale"), dict) else {}
    transform = clip.get("transform") if isinstance(clip.get("transform"), dict) else {}
    flip = clip.get("flip") if isinstance(clip.get("flip"), dict) else {}
    return [
        f"clip.scale={_round(scale.get('x'))}x{_round(scale.get('y'))}",
        f"clip.pos={_round(transform.get('x'))},{_round(transform.get('y'))}",
        f"clip.rot={_round(clip.get('rotation'))}",
        f"clip.alpha={_round(clip.get('alpha'))}",
        f"clip.flip={flip.get('horizontal')},{flip.get('vertical')}",
    ]


def build_inventory(content: dict[str, Any]) -> list[dict[str, Any]]:
    """One item per segment, across all tracks, in track/segment order."""
    materials = content.get("materials") if isinstance(content.get("materials"), dict) else {}
    index = _material_index(materials)
    items: list[dict[str, Any]] = []
    for track_index, track in enumerate(_dict_items(content, "tracks")):
        track_type = str(track.get("type", "unknown")).casefold()
        for segment_index, segment in enumerate(_dict_items(track, "segments")):
            material_id = segment.get("material_id")
            category, material = index.get(str(material_id), (None, {}))
            refs: list[dict[str, Any]] = []
            for ref in segment.get("extra_material_refs") or []:
                ref_category, ref_material = index.get(str(ref), (None, {}))
                if ref_category is None or ref_category in _NOISE_CATEGORIES:
                    continue
                refs.append(
                    {
                        "category": ref_category,
                        "type": str(ref_material.get("type", "")),
                        "ids": sorted(_stable_ids(ref_material)),
                    }
                )
            target = segment.get("target_timerange")
            target = target if isinstance(target, dict) else {}
            keyframes = segment.get("common_keyframes")
            style = (
                {key: material.get(key) for key in _TEXT_STYLE_KEYS if key in material}
                if category == "texts"
                else {}
            )
            items.append(
                {
                    "track_index": track_index,
                    "segment_index": segment_index,
                    "track_type": track_type,
                    "segment_id": str(segment["id"]) if segment.get("id") is not None else None,
                    "material_id": str(material_id) if material_id is not None else None,
                    "material_category": category,
                    "start_us": target.get("start"),
                    "duration_us": target.get("duration"),
                    "speed": segment.get("speed"),
                    "keyframe_count": len(keyframes) if isinstance(keyframes, list) else 0,
                    "clip": segment.get("clip") if isinstance(segment.get("clip"), dict) else None,
                    "refs": refs,
                    "text_style": style,
                }
            )
    return items


def style_features(
    inventory: list[dict[str, Any]],
    canvas: dict[str, Any] | None,
    fps: float | None,
    *,
    has_compound: bool = False,
) -> list[str]:
    features: set[str] = set()
    canvas = canvas or {}
    features.add(f"canvas:{canvas.get('width')}x{canvas.get('height')}")
    features.add(f"fps:{_round(fps)}")
    if has_compound:
        features.add("compound:present")
    for item in inventory:
        prefix = f"t{item['track_index']}s{item['segment_index']}"
        features.add(f"t{item['track_index']}:{item['track_type']}")
        features.add(f"{prefix}:kind={item['material_category'] or item['track_type']}")
        if item.get("speed") is not None:
            features.add(f"{prefix}:speed={_round(item['speed'])}")
        features.add(f"{prefix}:kf={item['keyframe_count'] > 0}")
        for entry in _clip_features(item.get("clip")):
            features.add(f"{prefix}:{entry}")
        for key, value in sorted((item.get("text_style") or {}).items()):
            shown = _color_bucket(value) if key == "text_color" else _round(value)
            features.add(f"{prefix}:text.{key}={shown}")
        for ref in item["refs"]:
            features.add(f"{prefix}:ref={ref['category']}:{ref['type']}")
            for stable in ref["ids"]:
                features.add(f"{prefix}:ref.{ref['category']}.{stable}")
    return sorted(features)


def fingerprint(features: list[str]) -> str:
    return hashlib.sha256("\n".join(sorted(features)).encode("utf-8")).hexdigest()


def similarity(first: list[str], second: list[str]) -> float:
    """Jaccard similarity of two feature sets (1.0 = same style)."""
    left, right = set(first), set(second)
    if not left and not right:
        return 1.0
    return len(left & right) / len(left | right)
