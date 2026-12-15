"""Application settings, loaded once from the environment."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

Environment = Literal["local", "staging", "production", "test"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "Food Delivery API"
    app_env: Environment = "local"
    api_prefix: str = "/api/v1"
    log_level: str = "INFO"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])

    mongo_uri: str = "mongodb://localhost:27017/?replicaSet=rs0"
    mongo_db: str = "fooddelivery"

    jwt_secret: str = "dev-only-change-me"
    jwt_algorithm: str = "HS256"
    access_token_ttl_minutes: int = 15
    refresh_token_ttl_days: int = 30

    otp_secret: str = "dev-only-otp-secret"
    otp_ttl_seconds: int = 300
    otp_max_attempts: int = 5
    otp_max_per_phone_per_hour: int = 3
    otp_max_per_ip_per_hour: int = 10
    dev_otp_echo: bool | None = None

    redis_url: str | None = None
    rate_limit_enabled: bool = True

    # Money rules. Integer paise; percentages as numbers.
    platform_fee_paise: int = 500
    gst_food_pct: float = 5.0
    gst_fee_pct: float = 18.0
    cod_max_paise: int = 500_000
    cart_max_quantity: int = 20
    dispatch_radius_km: float = 6.0
    offer_ttl_seconds: int = 120
    rider_base_fee_paise: int = 3500
    rider_per_km_paise: int = 800

    @field_validator("api_prefix")
    @classmethod
    def _prefix_shape(cls, value: str) -> str:
        if not value.startswith("/"):
            raise ValueError("api_prefix must start with /")
        return value.rstrip("/")

    @property
    def echo_otp(self) -> bool:
        """Echo the OTP in the response only where an SMS provider is not wired up."""
        if self.dev_otp_echo is not None:
            return self.dev_otp_echo
        return self.app_env in {"local", "test"}

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @model_validator(mode="after")
    def _loose_local_otp_limits(self) -> Settings:
        """Local mode sends no SMS and switches demo roles often, so keep the guard loose.

        Only applied when the operator has not set the limit explicitly; production and
        the test suite keep the strict defaults.
        """
        if self.app_env == "local":
            if "otp_max_per_phone_per_hour" not in self.model_fields_set:
                self.otp_max_per_phone_per_hour = 20
            if "otp_max_per_ip_per_hour" not in self.model_fields_set:
                self.otp_max_per_ip_per_hour = 100
        return self

    @model_validator(mode="after")
    def _reject_dev_secrets_in_production(self) -> Settings:
        if self.is_production:
            if self.jwt_secret.startswith("dev-only") or len(self.jwt_secret) < 32:
                raise ValueError("JWT_SECRET must be a real 32+ character secret in production")
            if self.otp_secret.startswith("dev-only") or len(self.otp_secret) < 32:
                raise ValueError("OTP_SECRET must be a real 32+ character secret in production")
            if self.echo_otp:
                raise ValueError("DEV_OTP_ECHO must be false in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
