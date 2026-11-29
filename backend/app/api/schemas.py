from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict


class HealthResponse(BaseModel):
    status: str
    service: str


class SystemStatusResponse(BaseModel):
    status: str
    platform: str
    architecture: str
    ffprobe: bool
    opencv: bool
    obsws_python: bool


class ObsStatusResponse(BaseModel):
    connected: bool
    configured: bool
    host: str
    port: int
    message: str
    # `disabled` means OBS intake was deliberately not started by OCCB_OBS_ENABLED=false.
    state: Literal[
        "dependency_missing",
        "disabled_or_unreachable",
        "auth_failed",
        "connected",
        "disabled",
    ]
    recording_active: bool
    last_event_at: datetime | None
    last_error: str | None


class JobSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    status: str
    source_path: str
    template_path: str
    output_path: str | None
    error: str | None
    created_at: datetime
    updated_at: datetime


class JobListResponse(BaseModel):
    status: str
    items: list[JobSummary]


class RecordingSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    path: str
    file_name: str
    source: str
    status: str
    size_bytes: int
    duration_ms: int | None
    width: int | None
    height: int | None
    fps: float | None
    probe_state: str
    probe_error: str | None
    recorded_at: datetime
    discovered_at: datetime
    created_at: datetime
    updated_at: datetime


class RecordingListResponse(BaseModel):
    status: str
    items: list[RecordingSummary]


class RecordingPathRequest(BaseModel):
    path: str


class RecordingScanRequest(BaseModel):
    directories: list[str] | None = None


class RecordingScanResponse(BaseModel):
    status: str
    added: int
    updated: int
    skipped: int


class TemplateImportRequest(BaseModel):
    draft_path: str = ""
    name: str | None = None
    follow_latest: bool = False


class TemplateMappingRequest(BaseModel):
    model_config = ConfigDict(extra="allow")
    main_video: dict[str, Any] | None = None
    title: dict[str, Any] | None = None
    background_music: dict[str, Any] | None = None
    fit_to_template: dict[str, Any] | None = None
    export: dict[str, Any] | None = None


class TemplateListResponse(BaseModel):
    status: str = "ready"
    items: list[dict[str, Any]]


class TemplateDiscoveryResponse(BaseModel):
    status: str
    reason: str | None = None
    items: list[dict[str, Any]]
