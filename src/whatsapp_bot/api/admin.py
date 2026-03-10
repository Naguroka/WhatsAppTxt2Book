from __future__ import annotations

import re
import secrets
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import Settings
from ..db import Base
from .. import models  # noqa: F401  # ensure models are imported for metadata
from .dependencies import get_db_session, get_settings

_admin_security = HTTPBasic()
_table_name_pattern = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _authenticate(credentials: HTTPBasicCredentials, settings: Settings) -> None:
    username_ok = secrets.compare_digest(credentials.username, settings.admin.username)
    password_ok = secrets.compare_digest(credentials.password, settings.admin.password)
    if not (username_ok and password_ok):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid admin credentials",
            headers={"WWW-Authenticate": "Basic"},
        )


def _get_table(table_name: str):
    table = Base.metadata.tables.get(table_name)
    if table is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Table not found")
    return table


def _ensure_valid_table_name(table_name: str) -> None:
    if not _table_name_pattern.match(table_name):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid table name")


def _serialise_table(table) -> dict[str, Any]:
    return {
        "name": table.name,
        "columns": [column.name for column in table.columns],
        "primary_key": [column.name for column in table.primary_key.columns],
    }


def _filter_payload(table, payload: dict[str, Any]) -> dict[str, Any]:
    allowed_columns = {column.name for column in table.columns}
    return {key: value for key, value in (payload or {}).items() if key in allowed_columns}


def _coerce_primary_value(column, value: str):
    python_type = getattr(column.type, "python_type", str)
    try:
        return python_type(value)
    except Exception:  # pragma: no cover - fallback to original value
        return value


admin_router = APIRouter()


@admin_router.get("/tables")
async def list_tables(
    credentials: HTTPBasicCredentials = Depends(_admin_security),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    _authenticate(credentials, settings)
    tables = [_serialise_table(table) for table in Base.metadata.sorted_tables]
    return {"tables": tables}


@admin_router.get("/tables/{table_name}")
async def read_table(
    table_name: str,
    limit: int = 50,
    offset: int = 0,
    credentials: HTTPBasicCredentials = Depends(_admin_security),
    settings: Settings = Depends(get_settings),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    _authenticate(credentials, settings)
    _ensure_valid_table_name(table_name)
    table = _get_table(table_name)

    stmt = select(table).offset(max(offset, 0)).limit(max(limit, 1))
    result = await session.execute(stmt)
    rows = [dict(row._mapping) for row in result]

    return {"table": _serialise_table(table), "rows": rows}


@admin_router.post("/tables/{table_name}", status_code=status.HTTP_201_CREATED)
async def insert_row(
    table_name: str,
    payload: dict[str, Any],
    credentials: HTTPBasicCredentials = Depends(_admin_security),
    settings: Settings = Depends(get_settings),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    _authenticate(credentials, settings)
    _ensure_valid_table_name(table_name)
    table = _get_table(table_name)

    values = _filter_payload(table, payload)
    if not values:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Payload is empty or invalid")

    stmt = table.insert().values(**values).returning(*table.columns)
    result = await session.execute(stmt)
    row = result.fetchone()
    if row is None:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Insert failed")

    return {"row": dict(row._mapping)}


@admin_router.put("/tables/{table_name}/{pk_value}")
async def update_row(
    table_name: str,
    pk_value: str,
    payload: dict[str, Any],
    credentials: HTTPBasicCredentials = Depends(_admin_security),
    settings: Settings = Depends(get_settings),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    _authenticate(credentials, settings)
    _ensure_valid_table_name(table_name)
    table = _get_table(table_name)

    pk_columns = list(table.primary_key.columns)
    if len(pk_columns) != 1:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported primary key shape")

    values = _filter_payload(table, payload)
    if not values:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Payload is empty or invalid")

    pk_column = pk_columns[0]
    target_value = _coerce_primary_value(pk_column, pk_value)
    stmt = table.update().where(pk_column == target_value).values(**values).returning(*table.columns)
    result = await session.execute(stmt)
    row = result.fetchone()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Row not found")

    return {"row": dict(row._mapping)}


@admin_router.delete("/tables/{table_name}/{pk_value}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_row(
    table_name: str,
    pk_value: str,
    credentials: HTTPBasicCredentials = Depends(_admin_security),
    settings: Settings = Depends(get_settings),
    session: AsyncSession = Depends(get_db_session),
) -> Response:
    _authenticate(credentials, settings)
    _ensure_valid_table_name(table_name)
    table = _get_table(table_name)

    pk_columns = list(table.primary_key.columns)
    if len(pk_columns) != 1:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported primary key shape")

    pk_column = pk_columns[0]
    target_value = _coerce_primary_value(pk_column, pk_value)
    stmt = table.delete().where(pk_column == target_value)
    result = await session.execute(stmt)
    if result.rowcount == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Row not found")

    return Response(status_code=status.HTTP_204_NO_CONTENT)
