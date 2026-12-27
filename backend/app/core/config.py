
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    # TMDB API configuration
    TMDB_API_READ_ACCESS_TOKEN: str = ""

    # Gemini AI configuration
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30
    ADMIN_EMAIL: str = ""

    # OpenSubtitles API configuration
    OPENSUBTITLES_API_KEY: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )


settings = Settings()
