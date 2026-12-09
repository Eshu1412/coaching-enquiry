"""Domain models and enumerations for coaching enquiries."""

from enum import Enum


class EnquiryStatus(str, Enum):
    """Allowed lifecycle statuses for a coaching enquiry."""

    NEW = "new"
    CONTACTED = "contacted"
    DEMO_BOOKED = "demo_booked"
    CLOSED = "closed"
    LOST = "lost"
