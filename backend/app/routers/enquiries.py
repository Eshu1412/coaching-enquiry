"""REST routes for managing coaching enquiries and statuses."""

from fastapi import APIRouter, Depends, Path, Query, Response, status

from app.database import DatabaseExecutor, get_db
from app.errors import AppAPIError
from app.models import EnquiryStatus
from app.repository import EnquiryRepository
from app.schemas import (
    EnquiryCreate,
    EnquiryListResponse,
    EnquiryResponse,
    EnquiryStatusUpdate,
    ErrorDetailItem,
    ErrorResponse,
)

router = APIRouter(prefix="/enquiries", tags=["enquiries"])


def _parse_optional_status(raw_status: str | None) -> EnquiryStatus | None:
    """Normalize optional status query parameter, ignoring empty whitespace strings."""
    if raw_status is None:
        return None
    cleaned = raw_status.strip()
    if not cleaned:
        return None
    try:
        return EnquiryStatus(cleaned)
    except ValueError as exc:
        allowed = ", ".join(item.value for item in EnquiryStatus)
        raise AppAPIError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="VALIDATION_ERROR",
            message="Invalid query parameter",
            details=[
                ErrorDetailItem(
                    field="status",
                    message=f"Status must be one of: {allowed}",
                )
            ],
        ) from exc


def _normalize_optional_city(raw_city: str | None) -> str | None:
    """Trim optional city query parameter and convert blank strings to None."""
    if raw_city is None:
        return None
    cleaned = raw_city.strip()
    return cleaned or None


@router.post(
    "",
    response_model=EnquiryResponse,
    status_code=status.HTTP_201_CREATED,
    responses={422: {"model": ErrorResponse}},
)
def create_enquiry(
    payload: EnquiryCreate,
    response: Response,
    db: DatabaseExecutor = Depends(get_db),
) -> EnquiryResponse:
    """Create a new coaching enquiry with initial status 'new'."""
    repo = EnquiryRepository(db)
    created = repo.create(payload)
    response.headers["Location"] = f"/enquiries/{created.id}"
    return created


@router.get(
    "",
    response_model=EnquiryListResponse,
    status_code=status.HTTP_200_OK,
    responses={422: {"model": ErrorResponse}},
)
def list_enquiries(
    status_filter: str | None = Query(default=None, alias="status", max_length=32),
    city: str | None = Query(default=None, max_length=80),
    db: DatabaseExecutor = Depends(get_db),
) -> EnquiryListResponse:
    """List coaching enquiries optionally filtered by status and/or city."""
    parsed_status = _parse_optional_status(status_filter)
    cleaned_city = _normalize_optional_city(city)
    repo = EnquiryRepository(db)
    items = repo.list(status=parsed_status, city=cleaned_city)
    return EnquiryListResponse(items=items, total=len(items))


@router.patch(
    "/{enquiry_id}/status",
    response_model=EnquiryResponse,
    status_code=status.HTTP_200_OK,
    responses={
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
)
def update_enquiry_status(
    payload: EnquiryStatusUpdate,
    enquiry_id: int = Path(..., ge=1),
    db: DatabaseExecutor = Depends(get_db),
) -> EnquiryResponse:
    """Update the lifecycle status of an existing coaching enquiry."""
    repo = EnquiryRepository(db)
    updated = repo.update_status(enquiry_id, payload.status)
    if updated is None:
        raise AppAPIError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="ENQUIRY_NOT_FOUND",
            message=f"Enquiry with id {enquiry_id} was not found",
        )
    return updated
