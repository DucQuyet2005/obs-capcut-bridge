import copy
import json
from pathlib import Path

from app.integrations.capcut.timeline import apply_mapping

FIXTURE = Path(__file__).parent / "fixtures" / "capcut_draft" / "sample" / "draft_content.json"


def test_apply_mapping_changes_only_detached_project_and_aligns_duration() -> None:
    original = json.loads(FIXTURE.read_text(encoding="utf-8"))
    original["tracks"][2]["segments"][0]["source_timerange"] = {
        "start": 0,
        "duration": 20_000_000,
    }
    before = copy.deepcopy(original)
    mapping = {
        "main_video": {"slot_id": "video-1", "speed": 30, "use_entire_source": True},
        "variables": [{"slot_id": "text-1", "source": "manual", "max_chars": 120}],
        "audio": [{"slot_id": "audio-1", "policy": "trim"}],
    }

    result, duration = apply_mapping(
        original,
        mapping,
        video_path="C:/recordings/lesson.mp4",
        source_duration_us=480_000_000,
        text_values={"text-1": "Lesson 24"},
    )

    assert duration == 16_000_000
    assert result["materials"]["videos"][0]["path"] == "C:/recordings/lesson.mp4"
    assert result["tracks"][0]["segments"][0]["target_timerange"]["duration"] == duration
    assert json.loads(result["materials"]["texts"][0]["content"])["text"] == "Lesson 24"
    assert result["tracks"][2]["segments"][0]["target_timerange"]["duration"] == duration
    assert original == before


def test_trim_policy_loops_short_music_to_fill_video_duration() -> None:
    original = json.loads(FIXTURE.read_text(encoding="utf-8"))
    original["tracks"][2]["segments"][0]["source_timerange"] = {
        "start": 0,
        "duration": 10_000_000,
    }
    mapping = {
        "main_video": {"slot_id": "video-1", "speed": 30},
        "audio": [{"slot_id": "audio-1", "policy": "trim"}],
    }

    result, duration = apply_mapping(
        original,
        mapping,
        video_path="C:/recordings/lesson.mp4",
        source_duration_us=480_000_000,
        text_values={},
    )

    segments = result["tracks"][2]["segments"]
    assert duration == 16_000_000
    assert [segment["target_timerange"]["duration"] for segment in segments] == [
        10_000_000,
        6_000_000,
    ]
    assert sum(segment["target_timerange"]["duration"] for segment in segments) == duration


def test_keep_text_rule_does_not_require_a_submitted_value() -> None:
    original = json.loads(FIXTURE.read_text(encoding="utf-8"))
    original["tracks"][2]["segments"][0]["source_timerange"] = {
        "start": 0,
        "duration": 20_000_000,
    }
    mapping = {
        "main_video": {"slot_id": "video-1", "speed": 30},
        "variables": [{"slot_id": "text-1", "source": "keep"}],
        "audio": [{"slot_id": "audio-1", "policy": "trim"}],
    }

    result, _ = apply_mapping(
        original,
        mapping,
        video_path="C:/recordings/lesson.mp4",
        source_duration_us=480_000_000,
        text_values={},
    )

    assert json.loads(result["materials"]["texts"][0]["content"])["text"] == "Day 123\nSample title"


def test_keep_other_lines_replaces_only_the_first_text_line() -> None:
    original = json.loads(FIXTURE.read_text(encoding="utf-8"))
    original["tracks"][2]["segments"][0]["source_timerange"] = {
        "start": 0,
        "duration": 20_000_000,
    }
    mapping = {
        "main_video": {"slot_id": "video-1", "speed": 30},
        "variables": [
            {"slot_id": "text-1", "source": "manual", "keep_other_lines": True}
        ],
        "audio": [{"slot_id": "audio-1", "policy": "trim"}],
    }

    result, _ = apply_mapping(
        original,
        mapping,
        video_path="C:/recordings/lesson.mp4",
        source_duration_us=480_000_000,
        text_values={"text-1": "Day 464"},
    )

    assert json.loads(result["materials"]["texts"][0]["content"])["text"] == (
        "Day 464\nSample title"
    )
