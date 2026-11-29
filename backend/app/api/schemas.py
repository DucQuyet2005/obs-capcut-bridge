from datetime import datetime

from pydantic import BaseModel, ConfigDict


class HealthResponse(BaseModel):
    status: str
    service: str


class SystemStatusResponse(BaseModel):
    status: str
    platform: str
    architecture: str


class ObsStatusResponse(BaseModel):
    connected: bool
    configured: bool
    host: str
    port: int
    message: str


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
