from functools import lru_cache
from urllib.parse import unquote

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url


class Settings(BaseSettings):
    app_name: str = "CrushArena API"
    environment: str = "development"
    database_url: str = Field(default="postgresql+asyncpg://user:password@localhost:5432/crusharena")
    jwt_secret: str = Field(default="change-me")
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 30
    cors_origins: str = "http://localhost:5173"
    frontend_url: str = "http://localhost:5173"
    google_client_id: str = ""
    google_client_secret: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_email: str = ""
    smtp_from_name: str = "CrushArena"
    smtp_use_tls: bool = True
    gmail_client_id: str = ""
    gmail_client_secret: str = ""
    gmail_refresh_token: str = ""
    gmail_from_email: str = ""
    ads_enabled: bool = False
    ads_test_mode: bool = True
    adsense_client_id: str = ""
    adsense_slot_banner: str = ""
    adsense_slot_sidebar: str = ""
    admob_app_id: str = ""
    admob_banner_ad_unit_id: str = ""
    admob_interstitial_ad_unit_id: str = ""
    admob_rewarded_ad_unit_id: str = ""
    latest_app_version: str = "1.0.1"
    play_store_url: str = ""

    model_config = SettingsConfigDict(env_file=(".env", "backend/.env"), env_file_encoding="utf-8")

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def cors_origin_regex(self) -> str | None:
        if "*" in self.cors_origin_list:
            return r".*"
        return None

    @property
    def sqlalchemy_database_url(self) -> str:
        url = self.database_url
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql://", 1)
        if url.startswith("postgresql://"):
            url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
        if not url.startswith("postgresql+asyncpg://"):
            return url

        parsed_url = make_url(url)
        if parsed_url.database:
            parsed_url = parsed_url.set(database=unquote(parsed_url.database))
        query = dict(parsed_url.query)
        sslmode = query.pop("sslmode", None)
        query.pop("channel_binding", None)
        if sslmode == "require" and "ssl" not in query:
            query["ssl"] = "require"
        if parsed_url.host and "-pooler." in parsed_url.host:
            query.setdefault("prepared_statement_cache_size", "0")
        return parsed_url.set(query=query).render_as_string(hide_password=False)


@lru_cache
def get_settings() -> Settings:
    return Settings()
