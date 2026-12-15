from urllib.parse import urlsplit

from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_env: str = "development"
    supabase_url: str = ""
    supabase_anon_key: str = ""
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    database_url: str = "sqlite:///./mentorspeak.db"
    cors_origins: str = "http://localhost:5173,http://localhost:5174,http://localhost:5180"
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()


def validate_production_settings():
    if settings.app_env.strip().lower() != "production":
        return

    missing = []
    supabase = urlsplit(settings.supabase_url.strip())
    if supabase.scheme != "https" or not supabase.netloc:
        missing.append("SUPABASE_URL (HTTPS URL required)")
    if not settings.supabase_anon_key.strip():
        missing.append("SUPABASE_ANON_KEY")
    if not settings.gemini_api_key.strip():
        missing.append("GEMINI_API_KEY")
    if not settings.database_url.strip().lower().startswith(("postgres://", "postgresql://", "postgresql+psycopg://")):
        missing.append("DATABASE_URL (PostgreSQL required)")

    origins = [origin.strip().rstrip("/") for origin in settings.cors_origins.split(",") if origin.strip()]
    if not origins or any(
        urlsplit(origin).scheme != "https"
        or not urlsplit(origin).netloc
        or urlsplit(origin).path
        or urlsplit(origin).query
        or urlsplit(origin).fragment
        for origin in origins
    ):
        missing.append("CORS_ORIGINS (HTTPS origins required)")

    if missing:
        raise RuntimeError("Invalid production configuration: " + ", ".join(missing))
