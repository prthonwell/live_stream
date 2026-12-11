"""应用配置：环境变量与默认值（JWT、DATA_DIR、MediaMTX 等）。"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    jwt_secret: str = "dev-jwt-secret-change-me"
    play_url_secret: str = "dev-play-url-secret-change-me"
    data_dir: Path = Path(__file__).resolve().parents[2] / "data"
    play_url_ttl_sec: int = 600
    play_url_refresh_after_sec: int = 480
    play_session_ttl_sec: int = 14400
    access_token_ttl_sec: int = 14400
    # Empty = same-origin relative play URLs (works with Vite :5173 and Nginx).
    # Production should set PUBLIC_BASE_URL to the public site origin.
    public_base_url: str = ""
    default_stream_play_password: str = "123456"
    cors_origins: str = "http://127.0.0.1:5173,http://localhost:5173"
    mediamtx_api_base: str = "http://127.0.0.1:9997"
    mediamtx_api_timeout_sec: float = 3.0
    default_ingest_url: str = "rtmp://127.0.0.1:1935/live"


@lru_cache
def get_settings() -> Settings:
    return Settings()
