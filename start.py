
"""Launcher for the WhatsApp Txt2Book service.

This script replaces the previous Windows batch file and is intended to be
executed with the global Python interpreter (e.g. `python start.py`). It
performs basic environment validation, ensures the Supabase password is
available, initialises the database schema, and finally boots the FastAPI
application using Uvicorn.
"""

from __future__ import annotations

import asyncio
import getpass
import logging
import os
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent
SRC_PATH = PROJECT_ROOT / "src"
LOG_DIR = PROJECT_ROOT / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)
LOG_FILE = LOG_DIR / "start.log"


def _configure_logging() -> logging.Logger:
    logger = logging.getLogger("starter")
    logger.setLevel(logging.INFO)
    formatter = logging.Formatter("[%(levelname)s] %(message)s")

    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)

    file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    return logger


LOGGER = _configure_logging()


def _remove_python_stub() -> None:
    stub = PROJECT_ROOT / "Python"
    if stub.exists():
        try:
            stub.unlink()
            LOGGER.warning("Removed stray 'Python' stub from project root.")
        except OSError as exc:
            LOGGER.error("Failed to remove stray 'Python' stub: %s", exc)


def _ensure_sys_path() -> None:
    if str(SRC_PATH) not in sys.path:
        sys.path.insert(0, str(SRC_PATH))
        LOGGER.info("Added src directory to sys.path: %s", SRC_PATH)


def _ensure_dependencies() -> None:
    try:
        import uvicorn  # noqa: F401
    except ImportError as exc:
        LOGGER.error("uvicorn not installed (%s). Run `pip install -e .[twilio]`.", exc)
        sys.exit(1)

    try:
        import whatsapp_bot  # noqa: F401
    except ImportError as exc:
        LOGGER.error("Unable to import whatsapp_bot package: %s", exc)
        sys.exit(1)


def _ensure_supabase_password(settings) -> None:
    db_password = getattr(settings.database, 'password', None)
    env_password = os.getenv("SUPABASE_DB_PASSWORD")

    if env_password:
        LOGGER.info("Using SUPABASE_DB_PASSWORD from environment (value hidden).")
        return

    if db_password:
        os.environ["SUPABASE_DB_PASSWORD"] = db_password
        LOGGER.info("Loaded SUPABASE_DB_PASSWORD from settings.ini.")
        return

    try:
        password = getpass.getpass("Enter SUPABASE_DB_PASSWORD: ")
    except Exception:
        password = input("Enter SUPABASE_DB_PASSWORD: ")

    if not password:
        LOGGER.error("SUPABASE_DB_PASSWORD is required to continue.")
        sys.exit(1)

    os.environ["SUPABASE_DB_PASSWORD"] = password
    LOGGER.info("Captured SUPABASE_DB_PASSWORD from prompt.")


async def _initialise_database() -> None:
    from whatsapp_bot.db import init_db

    LOGGER.info("Initialising database schema (idempotent)...")
    await init_db()
    LOGGER.info("Database initialisation complete.")


def _load_settings():
    from whatsapp_bot.config import load_settings

    settings = load_settings()
    LOGGER.info(
        "Loaded settings: host=%s port=%s environment=%s",
        settings.core.api_host,
        settings.core.api_port,
        settings.core.environment,
    )
    return settings


def _run_uvicorn(host: str, port: int) -> None:
    import uvicorn

    LOGGER.info("Starting Uvicorn on %s:%s", host, port)
    try:
        uvicorn.run(
            "whatsapp_bot.main:app",
            host=host,
            port=port,
            log_level="info",
        )
    except Exception as exc:
        LOGGER.error("Uvicorn terminated with an exception: %s", exc)
        raise


def main() -> None:
    LOGGER.info("Project root: %s", PROJECT_ROOT)
    _remove_python_stub()
    _ensure_sys_path()
    _ensure_dependencies()

    try:
        settings = _load_settings()
    except Exception as exc:
        LOGGER.error("Failed to load application settings: %s", exc)
        sys.exit(1)

    _ensure_supabase_password(settings)

    try:
        asyncio.run(_initialise_database())
    except Exception as exc:
        LOGGER.error("Database initialisation failed: %s", exc)
        sys.exit(1)

    try:
        _run_uvicorn(settings.core.api_host, settings.core.api_port)
    except KeyboardInterrupt:
        LOGGER.info("Received Ctrl+C. Shutting down.")
    finally:
        _remove_python_stub()
        LOGGER.info("Start script finished.")


if __name__ == "__main__":
    main()
