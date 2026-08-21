"""Application configuration using Pydantic Settings v2."""
from functools import lru_cache
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


def _split_csv(value: str | List[str]) -> List[str]:
    if isinstance(value, list):
        return [item.strip() for item in value if item and item.strip()]
    return [item.strip() for item in value.split(",") if item and item.strip()]


class Settings(BaseSettings):
    """Typed environment settings for GradeLens backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Environment
    ENV: str = Field(default="development")
    DEBUG: bool = Field(default=False)

    # Database
    DATABASE_URL: str = Field(default="sqlite:///./gradelens_v2.db")

    # Supabase Auth & Storage
    SUPABASE_URL: str = Field(default="")
    SUPABASE_JWT_SECRET: str = Field(default="")
    SUPABASE_ANON_KEY: str = Field(default="")
    SUPABASE_SERVICE_ROLE_KEY: str = Field(default="")
    SUPABASE_STORAGE_BUCKET: str = Field(default="result-sheets")

    # Local Development Auth (strictly gated behind ENV == "development" and DEV_AUTH_MODE == True)
    DEV_AUTH_MODE: bool = Field(default=False)
    DEV_JWT_SECRET: str = Field(default="")
    DEV_JWT_EXPIRE_MINUTES: int = Field(default=60 * 24)

    # Identity & CORS Policy
    ALLOWED_STUDENT_DOMAINS: str = Field(
        default="ms.sab.ac.lk,std.foc.sab.ac.lk,appsc.sab.ac.lk"
    )
    CORS_ORIGINS: str = Field(default="http://localhost:3000")

    # Upload Limits
    MAX_PDF_UPLOAD_MB: int = Field(default=15, ge=1, le=100)
    MAX_PDF_PAGES: int = Field(default=25, ge=1, le=200)
    LOCAL_STORAGE_DIR: str = Field(default="./storage")

    # Hybrid OCR Providers
    OCR_PRIMARY_PROVIDER: str = Field(default="gemini")
    OCR_FALLBACK_PROVIDERS: str = Field(default="groq,mistral,self_hosted")
    GEMINI_API_KEY: str = Field(default="")
    GEMINI_MODEL: str = Field(default="gemini-2.5-flash")
    GROQ_API_KEY: str = Field(default="")
    GROQ_VISION_MODEL: str = Field(default="meta-llama/llama-4-scout-17b-16e-instruct")
    MISTRAL_API_KEY: str = Field(default="")
    SELF_HOSTED_OCR_URL: str = Field(default="")

    @property
    def is_development(self) -> bool:
        return self.ENV.strip().lower() == "development"

    @property
    def is_dev_auth_enabled(self) -> bool:
        return self.is_development and bool(self.DEV_AUTH_MODE)

    @property
    def allowed_student_domains_list(self) -> List[str]:
        return [d.lower() for d in _split_csv(self.ALLOWED_STUDENT_DOMAINS)]

    @property
    def cors_origins_list(self) -> List[str]:
        return _split_csv(self.CORS_ORIGINS)

    @property
    def ocr_fallback_list(self) -> List[str]:
        return [p.lower() for p in _split_csv(self.OCR_FALLBACK_PROVIDERS)]

    @property
    def max_pdf_upload_bytes(self) -> int:
        return self.MAX_PDF_UPLOAD_MB * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
