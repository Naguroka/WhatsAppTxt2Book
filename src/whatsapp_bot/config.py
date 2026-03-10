from __future__ import annotations

import configparser
import os
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict

from pydantic import BaseModel, Field, validator


class CoreSettings(BaseModel):
    environment: str = Field(default="development")
    api_host: str = Field(default="0.0.0.0")
    api_port: int = Field(default=8000)
    default_country_code: str = Field(default="+1")
    verification_code_length: int = Field(default=6, ge=4, le=8)
    verification_expiry_minutes: int = Field(default=10, ge=1, le=60)

    @validator("environment")
    def validate_environment(cls, value: str) -> str:
        allowed = {"development", "staging", "production", "test"}
        if value not in allowed:
            raise ValueError(f"environment must be one of {allowed}")
        return value


class DatabaseSettings(BaseModel):
    url: str = Field(default="sqlite+aiosqlite:///./whatsapp_bot.db")
    password: str | None = Field(default=None)
    password_env_var: str | None = Field(default=None)
    pool_size: int = Field(default=5, ge=1)
    max_overflow: int = Field(default=5, ge=0)
    autocommit: bool = Field(default=False)
    autoflush: bool = Field(default=False)
    pooler_project_ref: str | None = Field(default=None)
    ssl_mode: str | None = Field(default="require")
    ssl_root_cert: str | None = Field(default=None)
    statement_cache_size: int | None = Field(default=None)
    command_timeout: int | None = Field(default=None)


class LoggingSettings(BaseModel):
    level: str = Field(default="INFO")
    json_logs: bool = Field(default=False)


class SupabaseSettings(BaseModel):
    project_url: str = Field(default="")
    public_api_key: str = Field(default="")
    service_role_key: str = Field(default="")


class SMSSettings(BaseModel):
    provider: str = Field(default="twilio")
    from_number: str = Field(default="+10000000000")


class TwilioSettings(BaseModel):
    account_sid: str = Field(default="")
    auth_token: str = Field(default="")
    verify_service_sid: str = Field(default="")
    whatsapp_number: str = Field(default="")


class BusinessDefaults(BaseModel):
    integration: str = Field(default="demo.calendly")
    calendar_id: str = Field(default="primary")


class AdminSettings(BaseModel):
    username: str = Field(default="admin")
    password: str = Field(default="")


class Settings(BaseModel):
    core: CoreSettings
    database: DatabaseSettings
    logging: LoggingSettings
    supabase: SupabaseSettings
    sms: SMSSettings
    twilio: TwilioSettings
    business_default: BusinessDefaults
    admin: AdminSettings


def _config_to_dict(config: configparser.ConfigParser) -> Dict[str, Dict[str, Any]]:
    result: Dict[str, Dict[str, Any]] = {}
    for section in config.sections():
        result[section] = {k: v for k, v in config[section].items()}
    return result


@lru_cache
def load_settings(config_path: str | Path | None = None) -> Settings:
    resolved_path = config_path or os.getenv("WHATSAPP_BOT_SETTINGS")
    path = Path(resolved_path) if resolved_path else Path("settings.ini")
    if not path.exists():
        raise FileNotFoundError(f"Settings file not found: {path}")

    parser = configparser.ConfigParser()
    parser.read(path)
    data = _config_to_dict(parser)

    return Settings(
        core=CoreSettings(**data.get("core", {})),
        database=DatabaseSettings(**data.get("database", {})),
        logging=LoggingSettings(**data.get("logging", {})),
        supabase=SupabaseSettings(**data.get("supabase", {})),
        sms=SMSSettings(**data.get("sms", {})),
        twilio=TwilioSettings(**data.get("twilio", {})),
        business_default=BusinessDefaults(**data.get("business_default", {})),
        admin=AdminSettings(**data.get("admin", {})),
    )


__all__ = ["Settings", "load_settings"]
