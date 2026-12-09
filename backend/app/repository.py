"""Persistence operations for coaching enquiries."""

from collections.abc import Mapping
from datetime import datetime, timezone
from typing import Any

from app.database import DatabaseExecutor
from app.models import EnquiryStatus
from app.schemas import EnquiryCreate, EnquiryResponse


def _utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


def _escape_like(term: str) -> str:
    """Escape SQL LIKE wildcard characters so user input matches literally."""
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _row_to_response(row: Mapping[str, Any]) -> EnquiryResponse:
    """Convert a database row mapping into an EnquiryResponse schema."""
    return EnquiryResponse(
        id=int(row["id"]),
        name=str(row["name"]),
        email=str(row["email"]),
        phone=str(row["phone"]),
        city=str(row["city"]),
        course_interest=str(row["course_interest"]) if row["course_interest"] is not None else None,
        notes=str(row["notes"]) if row["notes"] is not None else None,
        status=EnquiryStatus(row["status"]),
        created_at=datetime.fromisoformat(str(row["created_at"])),
        updated_at=datetime.fromisoformat(str(row["updated_at"])),
    )


class EnquiryRepository:
    """Data-access layer for the enquiries table across SQLite and Turso."""

    def __init__(self, db: DatabaseExecutor) -> None:
        self._db = db

    def create(self, payload: EnquiryCreate) -> EnquiryResponse:
        """Insert a new enquiry with initial status 'new' and return it."""
        now = _utc_now_iso()
        result = self._db.execute(
            """
            INSERT INTO enquiries (
                name, email, phone, city, course_interest, notes, status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            RETURNING id, name, email, phone, city, course_interest, notes, status, created_at, updated_at
            """,
            (
                payload.name,
                payload.email,
                payload.phone,
                payload.city,
                payload.course_interest,
                payload.notes,
                EnquiryStatus.NEW.value,
                now,
                now,
            ),
        )
        return _row_to_response(result.rows[0])

    def get_by_id(self, enquiry_id: int) -> EnquiryResponse | None:
        """Fetch a single enquiry by primary key."""
        result = self._db.execute(
            """
            SELECT id, name, email, phone, city, course_interest, notes, status, created_at, updated_at
            FROM enquiries
            WHERE id = ?
            """,
            (enquiry_id,),
        )
        return _row_to_response(result.rows[0]) if result.rows else None

    def list(
        self,
        *,
        status: EnquiryStatus | None = None,
        city: str | None = None,
    ) -> list[EnquiryResponse]:
        """List enquiries ordered newest-first with optional status and city filters."""
        clauses: list[str] = []
        params: list[str] = []

        if status is not None:
            clauses.append("status = ?")
            params.append(status.value)

        if city is not None:
            escaped = _escape_like(city.lower())
            clauses.append("LOWER(city) LIKE ? ESCAPE '\\'")
            params.append(f"%{escaped}%")

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        result = self._db.execute(
            f"""
            SELECT id, name, email, phone, city, course_interest, notes, status, created_at, updated_at
            FROM enquiries
            {where_sql}
            ORDER BY created_at DESC, id DESC
            """,
            params,
        )
        return [_row_to_response(row) for row in result.rows]

    def update_status(self, enquiry_id: int, status: EnquiryStatus) -> EnquiryResponse | None:
        """Update enquiry status and updated_at timestamp, returning updated row or None."""
        now = _utc_now_iso()
        result = self._db.execute(
            """
            UPDATE enquiries
            SET status = ?, updated_at = ?
            WHERE id = ?
            RETURNING id, name, email, phone, city, course_interest, notes, status, created_at, updated_at
            """,
            (status.value, now, enquiry_id),
        )
        return _row_to_response(result.rows[0]) if result.rows else None
