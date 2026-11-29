from dataclasses import dataclass, field
from typing import Any, Literal

DraftStatus = Literal["ready", "needs_mapping", "incompatible", "needs_materialization"]


@dataclass(frozen=True)
class DraftInfo:
    path: str
    name: str
    tm_duration: int | float | None = None
    cover: str | None = None
    modified_at: float = 0.0
    empty: bool = False


@dataclass(frozen=True)
class DraftListing:
    state: Literal["available", "unavailable"]
    root: str | None
    drafts: list[DraftInfo] = field(default_factory=list)
    reason: str | None = None


@dataclass(frozen=True)
class CapCutDiscovery:
    state: Literal["available", "unavailable"]
    installed: bool
    exe_path: str | None
    version: str | None
    drafts_root: str | None
    drafts_state: Literal["available", "unavailable"]
    draft_count: int
    running: bool
    reason: str | None = None
    drafts_reason: str | None = None


@dataclass(frozen=True)
class DraftSlot:
    role: str
    track_type: str
    segment_id: str | None
    material_id: str | None
    confidence: float
    detail: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class DraftWarning:
    code: str
    detail: str | None = None


@dataclass(frozen=True)
class DraftAnalysis:
    canvas: dict[str, Any]
    fps: float | None
    duration_us: int | None
    format_version: str | None
    app_version: str | None
    slots: list[DraftSlot]
    warnings: list[DraftWarning]
    status: DraftStatus
    inventory: list[dict[str, Any]] = field(default_factory=list)
    fingerprint: str | None = None
    features: list[str] = field(default_factory=list)
