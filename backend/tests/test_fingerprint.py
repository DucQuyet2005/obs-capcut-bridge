import copy
import json
from pathlib import Path

from app.integrations.capcut.fingerprint import (
    build_inventory,
    fingerprint,
    similarity,
    style_features,
)

FIXTURE = Path(__file__).parent / "fixtures" / "capcut_draft" / "sample" / "draft_content.json"


def _content() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def _features(content: dict) -> list[str]:
    return style_features(build_inventory(content), content["canvas_config"], content["fps"])


def _with_animation(content: dict, resource_id: str) -> dict:
    content = copy.deepcopy(content)
    content["materials"]["material_animations"] = [
        {
            "id": "ANIM-1",
            "type": "sticker_animation",
            "animations": [{"resource_id": resource_id, "name": "x", "type": "in"}],
        }
    ]
    content["tracks"][1]["segments"][0]["extra_material_refs"] = ["ANIM-1"]
    return content


def test_same_style_with_different_content_has_same_fingerprint() -> None:
    base = _content()
    other = copy.deepcopy(base)
    other["materials"]["texts"][0]["content"] = '{"text":"Completely different title 9"}'
    other["materials"]["videos"][0]["path"] = "D:/another/video.mp4"
    other["materials"]["videos"][0]["duration"] = 1
    for track in other["tracks"]:
        for segment in track["segments"]:
            segment["id"] = "NEW-" + segment["id"]
            segment["target_timerange"] = {"start": 0, "duration": 123456}
    assert fingerprint(_features(base)) == fingerprint(_features(other))


def test_style_changes_alter_fingerprint_but_stay_similar() -> None:
    base = _with_animation(_content(), "anim-a")
    faster = copy.deepcopy(base)
    faster["tracks"][0]["segments"][0]["speed"] = 2.0
    new_animation = _with_animation(_content(), "anim-b")
    font = copy.deepcopy(base)
    font["materials"]["texts"][0]["font_size"] = 18.0
    for changed in (faster, new_animation, font):
        assert fingerprint(_features(base)) != fingerprint(_features(changed))
        assert similarity(_features(base), _features(changed)) >= 0.75


def test_structurally_different_project_is_dissimilar() -> None:
    base = _content()
    different = copy.deepcopy(base)
    different["canvas_config"] = {"width": 1080, "height": 1920}
    different["fps"] = 60.0
    different["tracks"] = [different["tracks"][0]]
    assert similarity(_features(base), _features(different)) < 0.75


def test_inventory_records_every_segment_and_unknown_material_categories() -> None:
    content = _with_animation(_content(), "anim-a")
    content["materials"]["brand_new_things"] = [{"id": "X-1", "type": "mystery", "effect_id": "e9"}]
    content["tracks"][2]["segments"][0]["extra_material_refs"] = ["X-1"]
    inventory = build_inventory(content)
    assert len(inventory) == 3
    refs = {ref["category"] for item in inventory for ref in item["refs"]}
    assert {"material_animations", "brand_new_things"} <= refs
    assert any("effect_id=e9" in ref["ids"] for item in inventory for ref in item["refs"])


def test_similarity_edge_cases() -> None:
    assert similarity([], []) == 1.0
    assert similarity(["a"], []) == 0.0


def test_tiny_colour_shade_differences_and_internal_audio_helpers_are_not_style() -> None:
    base = _content()
    base["materials"]["texts"][0]["text_color"] = "#ff2b2b"
    jitter = copy.deepcopy(base)
    jitter["materials"]["texts"][0]["text_color"] = "#ff2929"
    jitter["materials"]["sound_channel_mappings"] = [{"id": "SCM-1", "type": "none"}]
    jitter["tracks"][2]["segments"][0]["extra_material_refs"] = ["SCM-1"]
    assert fingerprint(_features(base)) == fingerprint(_features(jitter))
    different_colour = copy.deepcopy(base)
    different_colour["materials"]["texts"][0]["text_color"] = "#2b2bff"
    assert fingerprint(_features(base)) != fingerprint(_features(different_colour))
