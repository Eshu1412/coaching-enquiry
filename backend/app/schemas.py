"""Pydantic request, response, and error schemas."""

from datetime import datetime
import re

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models import EnquiryStatus

_PHONE_ALLOWED_RE = re.compile(r"^\+?[\d\s().-]+$")
_HAS_LETTER_RE = re.compile(r"[^\W\d_]", re.UNICODE)


class EnquiryCreate(BaseModel):
    """Payload to create a new coaching enquiry."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str = Field(..., min_length=2, max_length=120, examples=["Aarav Sharma"])
    email: EmailStr = Field(..., examples=["aarav@example.com"])
    phone: str = Field(..., min_length=7, max_length=25, examples=["+91 98765 43210"])
    city: str = Field(..., min_length=2, max_length=80, examples=["Bengaluru"])
    course_interest: str | None = Field(
        default=None,
        max_length=100,
        examples=["System Design Coaching"],
    )
    notes: str | None = Field(
        default=None,
        max_length=500,
        examples=["Prefers weekend evening batch"],
    )

    @field_validator("course_interest", "notes", mode="before")
    @classmethod
    def empty_str_to_none(cls, value: object) -> object:
        """Convert blank optional text fields to None."""
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        """Ensure name contains letters and normalized spacing."""
        normalized = re.sub(r"\s+", " ", value)
        if not _HAS_LETTER_RE.search(normalized):
            raise ValueError("Name must contain alphabetic characters")
        return normalized

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        """Store email addresses in lowercase."""
        return str(value).lower()

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        """Validate phone formatting and 7-15 digit count."""
        normalized = re.sub(r"\s+", " ", value)
        if not _PHONE_ALLOWED_RE.match(normalized):
            raise ValueError(
                "Phone may contain only digits, spaces, hyphens, parentheses, and an optional leading +"
            )
        digits = re.sub(r"\D", "", normalized)
        if not (7 <= len(digits) <= 15):
            raise ValueError("Phone number must contain between 7 and 15 digits")
        return normalized

    @field_validator("city")
    @classmethod
    def validate_city(cls, value: str) -> str:
        """Ensure city contains alphabetic characters and clean spacing."""
        normalized = re.sub(r"\s+", " ", value)
        if not _HAS_LETTER_RE.search(normalized):
            raise ValueError("City must contain alphabetic characters")
        return normalized


class EnquiryStatusUpdate(BaseModel):
    """Payload to update an enquiry's workflow status."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    status: EnquiryStatus


class EnquiryResponse(BaseModel):
    """Serialized coaching enquiry resource."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    phone: str
    city: str
    course_interest: str | None
    notes: str | None
    status: EnquiryStatus
    created_at: datetime
    updated_at: datetime


class EnquiryListResponse(BaseModel):
    """Collection envelope for enquiry listings."""

    items: list[EnquiryResponse]
    total: int


class ErrorDetailItem(BaseModel):
    """Individual validation or field error."""

    field: str
    message: str


class ErrorBody(BaseModel):
    """Structured error body returned by all API error responses."""

    code: str
    message: str
    details: list[ErrorDetailItem] | None = None


class ErrorResponse(BaseModel):
    """Top-level error response envelope."""

    error: ErrorBody
