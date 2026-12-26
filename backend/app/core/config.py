import os
from typing import List, Optional, Union
from dotenv import load_dotenv
from pydantic import AnyHttpUrl, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Standard 12-factor configuration precedence:
# 1. OS / Deployment Environment Variables (highest precedence)
# 2. Local .env file (development defaults only when not in os.environ)
# 3. Settings class field defaults (fallback)
_env_file = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), ".env")
load_dotenv(_env_file, override=False)


class Settings(BaseSettings):
    PROJECT_NAME: str = "REVY Breakfast Management System"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    # Database (DATABASE_URL = revy_app_user runtime connection;
    #           MIGRATION_DATABASE_URL = revy_migration_owner Alembic connection)
    DATABASE_URL: str = "postgresql+psycopg2://postgres:postgres@localhost:5432/breakfast_db"
    MIGRATION_DATABASE_URL: Optional[str] = None
    TARGET_SCHEMA: Optional[str] = None
    ALLOW_PUBLIC_SCHEMA_MIGRATION: bool = False
    ALLOWED_NONPROD_HOSTS: str = ""
    
    # SQLite fallback for test / local environment without PostgreSQL daemon running
    FALLBACK_SQLITE_URL: str = "sqlite:///./breakfast.db"

    # JWT / Auth
    JWT_SECRET: str = "breakfast_platform_super_secret_jwt_key_2026_xyz"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours

    # CORS
    CORS_ORIGINS: Union[List[str], str] = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
        "https://break-fast-management.vercel.app",
        "https://breakfast-management.onrender.com",
    ]

    @field_validator("TARGET_SCHEMA", mode="before")
    @classmethod
    def normalize_target_schema(cls, v: Optional[str]) -> Optional[str]:
        if isinstance(v, str):
            stripped = v.strip()
            return stripped or None
        return v

    @field_validator("DATABASE_URL", "MIGRATION_DATABASE_URL", mode="before")
    @classmethod
    def assemble_db_url(cls, v: Optional[str]) -> Optional[str]:
        if isinstance(v, str) and v.startswith("postgres://"):
            return v.replace("postgres://", "postgresql://", 1)
        return v

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",") if i.strip()]
        elif isinstance(v, (list, str)):
            return v
        return []

    # Application Defaults
    TIMEZONE: str = "Asia/Kolkata"
    CUTOFF_TIME: str = "12:00"
    DEFAULT_FUND_LIMIT: float = 2500.0

    # Azure Cloud Ready Configurations
    AZURE_STORAGE_CONNECTION_STRING: str = ""
    AZURE_STORAGE_CONTAINER: str = "breakfast-files"
    ENTRA_CLIENT_ID: str = ""
    ENTRA_TENANT_ID: str = ""
    ENTRA_CLIENT_SECRET: str = ""

    model_config = SettingsConfigDict(
        env_file=os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), ".env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )

    def validate_production_security(self) -> None:
        """Fail closed when running in production/staging with insecure defaults or owner DB roles."""
        env_val = (self.ENVIRONMENT or "").strip().lower()
        if env_val not in ("production", "prod", "staging", "stage"):
            return

        insecure_jwt_values = {
            "",
            "breakfast_platform_super_secret_jwt_key_2026_xyz",
            "replace_with_a_secure_random_jwt_secret_key_minimum_32_chars",
        }
        secret = (self.JWT_SECRET or "").strip()
        if secret in insecure_jwt_values or len(secret) < 32:
            raise RuntimeError(
                "SECURITY GUARD TRIGGERED: JWT_SECRET must be a strong, non-default secret (>= 32 chars) "
                f"when ENVIRONMENT={self.ENVIRONMENT!r}."
            )

        raw_db_url = (self.DATABASE_URL or "").strip()
        if not raw_db_url:
            raise RuntimeError(
                f"SECURITY GUARD TRIGGERED: DATABASE_URL must be configured when ENVIRONMENT={self.ENVIRONMENT!r}."
            )
        from urllib.parse import urlparse
        parsed_db = urlparse(raw_db_url)
        db_user = (parsed_db.username or "").lower()
        db_host = (parsed_db.hostname or "").lower()
        if db_user in ("neondb_owner", "revy_migration_owner") or (
            db_host in ("localhost", "127.0.0.1") and db_user == "postgres"
        ):
            raise RuntimeError(
                "SECURITY GUARD TRIGGERED: Application runtime DATABASE_URL cannot use privileged/default "
                f"database user {db_user!r} when ENVIRONMENT={self.ENVIRONMENT!r}; configure revy_app_user."
            )


settings = Settings()
