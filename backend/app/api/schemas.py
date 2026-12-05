from datetime import UTC, datetime
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator


def ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


UtcDateTime = Annotated[datetime, AfterValidator(ensure_utc)]


def normalize_datetime_values(value: Any) -> Any:
    if isinstance(value, datetime):
        return ensure_utc(value)
    if isinstance(value, dict):
        return {key: normalize_datetime_values(item) for key, item in value.items()}
    if isinstance(value, list):
        return [normalize_datetime_values(item) for item in value]
    if isinstance(value, tuple):
        return tuple(normalize_datetime_values(item) for item in value)
    return value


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
    last_event_at: UtcDateTime | None
    last_error: str | None


class JobHistoryItem(BaseModel):
    id: int
    status: str
    progress: int
    message: str | None
    recording_name: str | None
    template_name: str | None
    text_values: dict[str, str]
    source_path: str
    draft_path: str | None
    candidate_path: str | None
    output_path: str | None
    cancel_requested: bool
    error: str | None
    created_at: UtcDateTime
    updated_at: UtcDateTime


class JobListResponse(BaseModel):
    status: str
    items: list[JobHistoryItem]
    total: int
    limit: int
    offset: int
    counts: dict[str, int]


class ExportSummary(BaseModel):
    job_id: int
    path: str
    file_name: str
    recording_name: str | None
    template_name: str | None
    text_values: dict[str, str]
    available: bool
    size_bytes: int | None
    created_at: UtcDateTime


class ExportListResponse(BaseModel):
    status: str
    items: list[ExportSummary]
    total: int
    limit: int
    offset: int


class OpenJobArtifactRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target: Literal["source", "source_folder", "draft_folder", "output", "output_folder"]


class OpenJobArtifactResponse(BaseModel):
    status: Literal["opened"] = "opened"
    target: Literal["source", "source_folder", "draft_folder", "output", "output_folder"]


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
    recorded_at: UtcDateTime
    discovered_at: UtcDateTime
    created_at: UtcDateTime
    updated_at: UtcDateTime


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


class TemplateCaptureRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    draft_path: str = Field(min_length=1)
    name: str = Field(min_length=1, max_length=512)
    set_default: bool = False
    mapping: dict[str, Any]


class StartEditingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    recording_id: int = Field(gt=0)
    template_id: str = Field(min_length=1)
    template_version: int = Field(ge=1)
    text_values: dict[str, str]


class JobDetail(BaseModel):
    id: int
    status: str
    recording_id: int
    template_id: str
    template_version: int
    text_values: dict[str, str]
    progress: int
    message: str | None
    draft_path: str | None
    candidate_path: str | None
    output_path: str | None
    cancel_requested: bool
    error: dict[str, Any] | None
    created_at: UtcDateTime


class VerifyJobOutputRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    output_path: str = Field(min_length=1)


class TemplateMappingRequest(BaseModel):
    model_config = ConfigDict(extra="allow")
    main_video: dict[str, Any] | None = None
    variables: list[dict[str, Any]] | None = None
    audio: list[dict[str, Any]] | None = None
    # Phase-2 shapes, still accepted and converted to variables/audio by the service.
    title: dict[str, Any] | None = None
    background_music: dict[str, Any] | None = None
    fit_to_template: dict[str, Any] | None = None
    export: dict[str, Any] | None = None


class UtcDatetimeItemsResponse(BaseModel):
    items: list[dict[str, Any]]

    @field_validator("items", mode="before")
    @classmethod
    def normalize_item_datetimes(cls, value: Any) -> Any:
        return normalize_datetime_values(value)


class TemplateListResponse(UtcDatetimeItemsResponse):
    status: str = "ready"


class TemplateDiscoveryResponse(UtcDatetimeItemsResponse):
    status: str
    reason: str | None = None
