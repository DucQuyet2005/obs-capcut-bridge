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
    capcut_exe_cache: str = "auto"  # remembered CapCut path; "off" disables
    capcut_export_timeout_seconds: int = 1800
    capcut_output_dir: str = "../storage/exports"
    capcut_supported_ui_versions: list[str] = ["4.6.0.37651808da1", "4.6.0.1754"]
    capcut_drafts_root: str | None = None
    generated_draft_prefix: str = "OCCB-"
    verified_format_versions: list[str] = ["119.0.0"]
    templates_storage_dir: str = "../storage/templates"
    draft_watch_seconds: float = 15  # 0 disables the background draft watcher
    draft_stable_seconds: float = 5  # a draft must be unchanged this long before analysis
    style_similarity_threshold: float = 0.75  # >= : a variant of a template (new version)
    same_style_threshold: float = 0.9  # >= : the same style (no suggestion)
    capcut_presets_dir: str | None = None


settings = Settings()
