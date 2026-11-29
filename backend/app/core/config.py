from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file="../.env", env_prefix="OCCB_", extra="ignore")
    host: str = "127.0.0.1"
    port: int = 8765
    database_url: str = "sqlite:///../storage/database/bridge.db"
    obs_host: str = "127.0.0.1"
    obs_port: int = 4455
    obs_password: str | None = None
    obs_enabled: bool = True
    recording_dirs: list[str] = []
    ffprobe_path: str | None = None
    obs_reconnect_max_seconds: int = 30
    video_extensions: list[str] = [".mkv", ".mp4", ".mov", ".flv", ".ts"]
    cors_origins: list[str] = ["http://127.0.0.1:5173", "http://localhost:5173"]
    capcut_exe: str | None = None
    capcut_drafts_root: str | None = None
    generated_draft_prefix: str = "OCCB-"
    verified_format_versions: list[str] = ["119.0.0"]
    templates_storage_dir: str = "../storage/templates"


settings = Settings()
