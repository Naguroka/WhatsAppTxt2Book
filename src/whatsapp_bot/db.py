from __future__ import annotations

import importlib
import os
import ssl
import sys
from datetime import datetime
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, AsyncIterator

from sqlalchemy import func, select
from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from .config import load_settings


settings = load_settings()


def _build_connection_url() -> URL:
    url_obj = make_url(settings.database.url)
    if settings.database.password:
        return url_obj.set(password=settings.database.password)

    password_env = settings.database.password_env_var
    if password_env:
        password = os.getenv(password_env)
        if password:
            return url_obj.set(password=password)
        if url_obj.password is None:
            raise RuntimeError(
                f"Environment variable {password_env} must be set with the database password"
            )
    elif url_obj.password is None:
        raise RuntimeError(
            "Database password is not configured. Provide it in settings.ini or via an environment variable."
        )
    return url_obj


def _resolve_ssl_argument() -> ssl.SSLContext | bool | None:
    mode = (settings.database.ssl_mode or "").lower()
    if mode in {"", "disable", "off", "false"}:
        return None

    if mode in {"allow", "prefer", "require"}:
        if settings.database.ssl_root_cert:
            cert_path = _expand_cert_path(settings.database.ssl_root_cert)
            return ssl.create_default_context(cafile=str(cert_path))
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        return ctx

    if mode in {"verify-ca", "verify_ca"}:
        cert_path = _expand_cert_path(settings.database.ssl_root_cert)
        ctx = ssl.create_default_context(cafile=str(cert_path))
        ctx.check_hostname = False
        return ctx

    if mode in {"verify-full", "verify_full"}:
        cert_path = _expand_cert_path(settings.database.ssl_root_cert)
        return ssl.create_default_context(cafile=str(cert_path))

    raise ValueError(f"Unsupported ssl_mode value: {settings.database.ssl_mode}")


def _expand_cert_path(value: str | None) -> Path:
    if not value:
        raise RuntimeError("ssl_root_cert must be configured when using verify-ca or verify-full")
    cert_path = Path(value).expanduser()
    if not cert_path.exists():
        raise FileNotFoundError(f"SSL root certificate not found at {cert_path}")
    return cert_path


def _ensure_models_imported() -> None:
    if "whatsapp_bot.models" in sys.modules:
        return
    importlib.import_module("whatsapp_bot.models")


def _build_connect_args(url_obj: URL) -> dict[str, Any]:
    if not url_obj.drivername.startswith("postgresql"):
        return {}

    connect_args: dict[str, Any] = {}
    ssl_argument = _resolve_ssl_argument()
    if ssl_argument is not None:
        connect_args["ssl"] = ssl_argument

    if settings.database.statement_cache_size is not None:
        connect_args["statement_cache_size"] = settings.database.statement_cache_size

    if settings.database.command_timeout is not None:
        connect_args["command_timeout"] = settings.database.command_timeout

    if settings.database.pooler_project_ref:
        server_settings = connect_args.setdefault("server_settings", {})
        server_settings["options"] = f"project={settings.database.pooler_project_ref}"

    return connect_args


def _engine_kwargs(url_obj: URL) -> dict[str, Any]:
    kwargs: dict[str, Any] = {"future": True, "pool_pre_ping": True}
    if url_obj.get_backend_name() == "sqlite":
        kwargs.update({"connect_args": {"check_same_thread": False}})
    else:
        kwargs.update(
            {
                "pool_size": settings.database.pool_size,
                "max_overflow": settings.database.max_overflow,
            }
        )
        connect_args = _build_connect_args(url_obj)
        if connect_args:
            kwargs["connect_args"] = connect_args
    return kwargs


_database_url = _build_connection_url()
_resolved_database_url = _database_url.render_as_string(hide_password=False)
engine = create_async_engine(_resolved_database_url, **_engine_kwargs(_database_url))


class Base(DeclarativeBase):
    pass


AsyncSessionFactory = async_sessionmaker(
    bind=engine,
    expire_on_commit=False,
    autoflush=settings.database.autoflush,
    autocommit=settings.database.autocommit,
)


@asynccontextmanager
async def get_session() -> AsyncIterator[AsyncSession]:
    session = AsyncSessionFactory()
    try:
        yield session
        await session.commit()
    except Exception:  # pragma: no cover - defensive rollback
        await session.rollback()
        raise
    finally:
        await session.close()


async def init_db() -> None:
    _ensure_models_imported()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    from .models import AdminVisTest, TestEntry

    async with AsyncSessionFactory() as session:
        admin_count = await session.scalar(select(func.count()).select_from(AdminVisTest))
        if admin_count == 0:
            session.add_all(
                [
                    AdminVisTest(
                        contact_name="Alex Rivers",
                        email="alex.rivers@example.com",
                        phone_number="+14155550101",
                        times_called=2,
                        last_called_at=datetime.utcnow(),
                        notes="Followed up about onboarding questions.",
                    ),
                    AdminVisTest(
                        contact_name="Jordan Smith",
                        email="jordan.smith@example.com",
                        phone_number="+14155550102",
                        times_called=5,
                        last_called_at=datetime.utcnow(),
                        notes="Requested pricing deck and integration doc.",
                    ),
                    AdminVisTest(
                        contact_name="Taylor Quinn",
                        email="taylor.quinn@example.com",
                        phone_number="+14155550103",
                        times_called=1,
                        last_called_at=None,
                        notes="Left voicemail, waiting on reply.",
                    ),
                ]
            )

        test_count = await session.scalar(select(func.count()).select_from(TestEntry))
        if test_count == 0:
            session.add(TestEntry(note="Seeded connectivity check row"))

        await session.commit()


__all__ = ["Base", "engine", "get_session", "AsyncSession", "AsyncSessionFactory", "init_db"]
