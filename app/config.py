
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    BOT_TOKEN: str

    DATABASE_URL: str = "postgresql+asyncpg://localhost/shion_core"
    REDIS_URL: str = "redis://localhost:6379/0"

    ADMIN_IDS: str = ""

    ENCRYPTION_KEY: str = ""
    AI_API_KEY: str = ""
    AI_MODEL: str = "gpt-4o-mini"

    WEBAPP_URL: str = ""

    LOG_LEVEL: str = "INFO"
    STORAGE_PATH: str = "storage"

    MUSIC_MAX_FILE_SIZE: int = Field(
        default=40 * 1024 * 1024,
        ge=1024 * 1024,
        le=100 * 1024 * 1024,
    )

    MUSIC_MAX_CONCURRENT: int = Field(
        default=3,
        ge=1,
        le=20,
    )

    MUSIC_USER_LIMIT: int = Field(
        default=3,
        ge=1,
        le=20,
    )

    MUSIC_DOWNLOAD_TIMEOUT: int = Field(
        default=90,
        ge=10,
        le=300,
    )

    MUSIC_DOWNLOAD_WINDOW: int = Field(
        default=60,
        ge=10,
        le=3600,
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
    )

    @field_validator("DATABASE_URL")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        value = value.strip()

        if value.startswith("postgres://"):
            return value.replace(
                "postgres://",
                "postgresql+asyncpg://",
                1,
            )

        if value.startswith("postgresql://"):
            return value.replace(
                "postgresql://",
                "postgresql+asyncpg://",
                1,
            )

        return value

    @property
    def admins(self) -> list[int]:
        return [
            int(item.strip())
            for item in self.ADMIN_IDS.split(",")
            if item.strip().isdigit()
        ]


settings = Settings()
