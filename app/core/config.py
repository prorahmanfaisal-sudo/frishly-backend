
from pathlib import Path

from typing import Literal
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    DB_HOST: str = "127.0.0.1"
    DB_PORT: int = 5432
    DB_NAME: str = "frishly_db"
    DB_USER: str = "postgres"
    DB_PASSWORD: str

    JWT_SECRET: str = Field(min_length=32)
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(
        default=30,
        gt=0,
    )

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )
    
    REFRESH_TOKEN_EXPIRE_DAYS: int = Field(
        default=7,
        gt=0,
    )
    
    
    RESET_TOKEN_EXPIRE_MINUTES: int = Field(
        default=5,
        gt=0,
    )

    RESET_EMAIL_MODE: Literal["console", "smtp"] = "console"

    APP_ENV: Literal["development", "production"] = "development"

    RESET_LINK_BASE_URL: str = (
        "http://localhost:3000/#/reset-password"
    )

    # SMTP configuration
    SMTP_HOST: str | None = None
    SMTP_PORT: int = 587
    SMTP_USERNAME: str | None = None
    SMTP_PASSWORD: str | None = None
    SMTP_FROM: str | None = None
    
    # OTP configuration
    OTP_EXPIRE_MINUTES: int = Field(default=5, gt=0)

    OTP_RESEND_SECONDS: int = Field(default=60, gt=0)

    OTP_MAX_ATTEMPTS: int = Field(default=5, gt=0)

    OTP_MAX_REQUESTS_PER_HOUR: int = Field(default=5, gt=0)

    OTP_HMAC_SECRET: str = Field(min_length=32)

    OTP_EMAIL_MODE: Literal["console", "brevo"] = "console"

    # Brevo configuration
    BREVO_API_KEY: str | None = None

    BREVO_SENDER_EMAIL: str | None = None

    BREVO_SENDER_NAME: str = "Frishly Support"

    @property
    def database_url(self) -> URL:
        return URL.create(
            drivername="postgresql+psycopg",
            username=self.DB_USER,
            password=self.DB_PASSWORD,
            host=self.DB_HOST,
            port=self.DB_PORT,
            database=self.DB_NAME,
        )


settings = Settings()
