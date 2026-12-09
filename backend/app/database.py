"""Turso Cloud (libSQL) Hrana HTTP database executor and schema initialization."""

import base64
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from fastapi import Request
import httpx

from app.config import Settings

SCHEMA_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS enquiries (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT NOT NULL,
        phone TEXT NOT NULL,
        city TEXT NOT NULL,
        course_interest TEXT,
        notes TEXT,
        status TEXT NOT NULL CHECK (status IN ('new', 'contacted', 'demo_booked', 'closed', 'lost')),
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_enquiries_status ON enquiries (status)",
    "CREATE INDEX IF NOT EXISTS idx_enquiries_city_lower ON enquiries (LOWER(city))",
)


class TursoDatabaseError(RuntimeError):
    """Raised when a Turso Hrana HTTP pipeline request or statement fails."""


@dataclass(frozen=True, slots=True)
class ExecuteResult:
    """Normalized query result returned by TursoExecutor."""

    rows: list[dict[str, Any]]
    last_insert_rowid: int | None
    affected_row_count: int


class DatabaseExecutor(Protocol):
    """Minimal database execution contract used by repositories."""

    def init_schema(self) -> None: ...

    def execute(self, sql: str, params: Sequence[Any] = ()) -> ExecuteResult: ...

    def close(self) -> None: ...


def _encode_hrana_arg(value: Any) -> dict[str, Any]:
    """Encode a Python value into a Turso Hrana v2 typed argument object."""
    if value is None:
        return {"type": "null"}
    if isinstance(value, bool):
        return {"type": "integer", "value": "1" if value else "0"}
    if isinstance(value, int):
        return {"type": "integer", "value": str(value)}
    if isinstance(value, float):
        return {"type": "float", "value": value}
    if isinstance(value, bytes):
        return {"type": "blob", "base64": base64.b64encode(value).decode("ascii")}
    return {"type": "text", "value": str(value)}


def _decode_hrana_cell(cell: dict[str, Any]) -> Any:
    """Decode a Turso Hrana v2 result cell into a native Python value."""
    cell_type = cell.get("type")
    if cell_type == "null":
        return None
    if cell_type == "integer":
        return int(cell["value"])
    if cell_type == "float":
        return float(cell["value"])
    if cell_type == "text":
        return str(cell["value"])
    if cell_type == "blob":
        return base64.b64decode(cell["base64"])
    return cell.get("value")


class TursoExecutor:
    """Turso Cloud / libSQL database executor using the Hrana v2 HTTP pipeline API."""

    def __init__(
        self,
        *,
        http_url: str,
        auth_token: str | None = None,
        timeout: float = 10.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if auth_token:
            headers["Authorization"] = f"Bearer {auth_token}"
        self._client = httpx.Client(
            base_url=http_url,
            headers=headers,
            timeout=timeout,
            transport=transport,
        )

    def _run_pipeline(
        self, statements: Sequence[tuple[str, Sequence[Any]]]
    ) -> list[ExecuteResult]:
        """Execute one or more statements atomically in a single Hrana v2 pipeline call."""
        pipeline_requests: list[dict[str, Any]] = [
            {
                "type": "execute",
                "stmt": {
                    "sql": sql,
                    "args": [_encode_hrana_arg(param) for param in params],
                },
            }
            for sql, params in statements
        ]
        pipeline_requests.append({"type": "close"})

        try:
            response = self._client.post("/v2/pipeline", json={"requests": pipeline_requests})
        except httpx.HTTPError as exc:
            raise TursoDatabaseError(f"Turso connection error: {exc.__class__.__name__}") from exc

        if response.status_code >= 400:
            raise TursoDatabaseError(
                f"Turso HTTP pipeline returned status {response.status_code}"
            )

        payload = response.json()
        raw_results = payload.get("results", [])
        if len(raw_results) < len(statements):
            raise TursoDatabaseError("Turso pipeline response returned fewer results than expected")

        parsed: list[ExecuteResult] = []
        for item in raw_results[: len(statements)]:
            if item.get("type") != "ok":
                err_msg = item.get("error", {}).get("message", "Unknown Turso statement error")
                raise TursoDatabaseError(str(err_msg))
            exec_res = item["response"]["result"]
            col_names = [col["name"] for col in exec_res.get("cols", [])]
            rows = [
                {
                    col_name: _decode_hrana_cell(cell)
                    for col_name, cell in zip(col_names, raw_row, strict=True)
                }
                for raw_row in exec_res.get("rows", [])
            ]
            last_rowid = exec_res.get("last_insert_rowid")
            parsed.append(
                ExecuteResult(
                    rows=rows,
                    last_insert_rowid=int(last_rowid) if last_rowid is not None else None,
                    affected_row_count=int(exec_res.get("affected_row_count") or 0),
                )
            )
        return parsed

    def init_schema(self) -> None:
        """Create tables and indexes in Turso idempotently."""
        self._run_pipeline([(stmt, ()) for stmt in SCHEMA_STATEMENTS])

    def execute(self, sql: str, params: Sequence[Any] = ()) -> ExecuteResult:
        """Execute a single parameterized SQL statement via Turso /v2/pipeline."""
        return self._run_pipeline([(sql, params)])[0]

    def close(self) -> None:
        """Close the pooled HTTP client."""
        self._client.close()


def build_turso_executor(
    settings: Settings,
    *,
    transport: httpx.BaseTransport | None = None,
) -> TursoExecutor:
    """Create a TursoExecutor from application settings."""
    token = (
        settings.turso_auth_token.get_secret_value()
        if settings.turso_auth_token is not None
        else None
    )
    return TursoExecutor(
        http_url=settings.turso_http_url,
        auth_token=token,
        timeout=settings.turso_timeout_seconds,
        transport=transport,
    )


def init_db(
    settings: Settings,
    *,
    transport: httpx.BaseTransport | None = None,
) -> TursoExecutor:
    """Initialize Turso schema on startup and return the shared TursoExecutor."""
    executor = build_turso_executor(settings, transport=transport)
    executor.init_schema()
    return executor


def get_db(request: Request) -> TursoExecutor:
    """Return the shared TursoExecutor stored on application state."""
    return request.app.state.turso_executor
