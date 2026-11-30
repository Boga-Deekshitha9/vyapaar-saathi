from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache

from dotenv import load_dotenv

PROJECT_ROOT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "../../../")
)
load_dotenv(os.path.join(PROJECT_ROOT, ".env"))

ALLOWED_JWT_ALGORITHMS = {"HS256", "HS384", "HS512"}


@dataclass(frozen=True)
class Settings:
    """Application configuration loaded from environment variables."""

    database_url: str
    jwt_secret_key: str
    jwt_algorithm: str
    access_token_expire_minutes: int
    environment: str
    cors_origins: list[str]

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"


def _parse_cors_origins(raw: str, is_production: bool) -> list[str]:
    origins = [item.strip() for item in raw.split(",") if item.strip()]
    if not origins:
        if is_production:
            raise RuntimeError("CORS_ORIGINS must be configured in production")
        return [
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://localhost:3001",
            "http://127.0.0.1:3001",
        ]
    if is_production and "*" in origins:
        raise RuntimeError("CORS_ORIGINS cannot contain '*' in production")
    return origins


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Load and validate application settings."""
    environment = os.getenv("ENVIRONMENT", "development").strip() or "development"
    is_production = environment.lower() == "production"

    database_url = os.getenv("DATABASE_URL", "").strip()
    if not database_url:
        raise RuntimeError("DATABASE_URL is not configured in .env")

    jwt_secret_key = os.getenv("JWT_SECRET_KEY", "").strip()
    if not jwt_secret_key:
        raise RuntimeError("JWT_SECRET_KEY is not configured in .env")

    jwt_algorithm = os.getenv("JWT_ALGORITHM", "HS256").strip() or "HS256"
    if jwt_algorithm not in ALLOWED_JWT_ALGORITHMS:
        raise RuntimeError(
            f"Unsupported JWT_ALGORITHM '{jwt_algorithm}'. "
            f"Allowed: {sorted(ALLOWED_JWT_ALGORITHMS)}"
        )

    raw_expire = os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60").strip()
    try:
        access_token_expire_minutes = int(raw_expire)
    except ValueError as exc:
        raise RuntimeError(
            "ACCESS_TOKEN_EXPIRE_MINUTES must be a positive integer"
        ) from exc
    if access_token_expire_minutes <= 0:
        raise RuntimeError("ACCESS_TOKEN_EXPIRE_MINUTES must be greater than 0")

    raw_cors = os.getenv(
        "CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
    )
    cors_origins = _parse_cors_origins(raw_cors, is_production)

    return Settings(
        database_url=database_url,
        jwt_secret_key=jwt_secret_key,
        jwt_algorithm=jwt_algorithm,
        access_token_expire_minutes=access_token_expire_minutes,
        environment=environment,
        cors_origins=cors_origins,
    )


settings = get_settings()
