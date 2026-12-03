"""
Pydantic schemas for PatientProfile requests and responses.

Validates demographic and contact fields (blood group, date of birth,
phone numbers, emergency contact) and forbids extra fields so clients
cannot inject ownership fields such as `user_id` or `id`.
"""

import re
import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, field_validator

VALID_BLOOD_GROUPS = frozenset({"A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"})
_MIN_DOB = date(1900, 1, 1)
_PHONE_ALLOWED_RE = re.compile(r"^\+?[0-9\s\-()]+$")
_PHONE_MIN_DIGITS = 7
_PHONE_MAX_DIGITS = 15
_PHONE_MAX_LENGTH = 20
_CONTACT_NAME_MAX_LENGTH = 150
_ADDRESS_MAX_LENGTH = 1000


def _validate_optional_blood_group(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = value.strip().upper()
    if normalized not in VALID_BLOOD_GROUPS:
        allowed = ", ".join(sorted(VALID_BLOOD_GROUPS))
        raise ValueError(f"Blood group must be one of: {allowed}")
    return normalized


def _validate_optional_dob(value: date | None) -> date | None:
    if value is None:
        return None
    if value > date.today():
        raise ValueError("Date of birth cannot be in the future")
    if value < _MIN_DOB:
        raise ValueError("Date of birth is out of valid range")
    return value


def _validate_optional_phone(value: str | None, field_label: str) -> str | None:
    if value is None:
        return None
    normalized = value.strip()
    if not normalized:
        raise ValueError(f"{field_label} cannot be blank")
    if len(normalized) > _PHONE_MAX_LENGTH:
        raise ValueError(
            f"{field_label} must be at most {_PHONE_MAX_LENGTH} characters"
        )
    if not _PHONE_ALLOWED_RE.match(normalized):
        raise ValueError(
            f"{field_label} may only contain digits, spaces, '+', '-', and parentheses"
        )
    digits = re.sub(r"\D", "", normalized)
    if not (_PHONE_MIN_DIGITS <= len(digits) <= _PHONE_MAX_DIGITS):
        raise ValueError(
            f"{field_label} must contain between {_PHONE_MIN_DIGITS} and {_PHONE_MAX_DIGITS} digits"
        )
    return normalized


def _validate_optional_text(
    value: str | None,
    *,
    field_label: str,
    min_length: int,
    max_length: int,
) -> str | None:
    if value is None:
        return None
    normalized = value.strip()
    if not normalized:
        raise ValueError(f"{field_label} cannot be blank")
    if len(normalized) < min_length:
        raise ValueError(
            f"{field_label} must be at least {min_length} characters long"
        )
    if len(normalized) > max_length:
        raise ValueError(
            f"{field_label} must be at most {max_length} characters"
        )
    return normalized


class _PatientProfileBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    date_of_birth: date | None = None
    blood_group: str | None = None
    phone_number: str | None = None
    address: str | None = None
    emergency_contact_name: str | None = None
    emergency_contact_phone: str | None = None

    @field_validator("date_of_birth")
    @classmethod
    def validate_date_of_birth(cls, value: date | None) -> date | None:
        return _validate_optional_dob(value)

    @field_validator("blood_group")
    @classmethod
    def validate_blood_group(cls, value: str | None) -> str | None:
        return _validate_optional_blood_group(value)

    @field_validator("phone_number")
    @classmethod
    def validate_phone_number(cls, value: str | None) -> str | None:
        return _validate_optional_phone(value, "Phone number")

    @field_validator("address")
    @classmethod
    def validate_address(cls, value: str | None) -> str | None:
        return _validate_optional_text(
            value,
            field_label="Address",
            min_length=3,
            max_length=_ADDRESS_MAX_LENGTH,
        )

    @field_validator("emergency_contact_name")
    @classmethod
    def validate_emergency_contact_name(cls, value: str | None) -> str | None:
        return _validate_optional_text(
            value,
            field_label="Emergency contact name",
            min_length=2,
            max_length=_CONTACT_NAME_MAX_LENGTH,
        )

    @field_validator("emergency_contact_phone")
    @classmethod
    def validate_emergency_contact_phone(cls, value: str | None) -> str | None:
        return _validate_optional_phone(value, "Emergency contact phone")


class PatientProfileCreate(_PatientProfileBase):
    """Request body for creating or replacing the authenticated patient's profile."""


class PatientProfileUpdate(_PatientProfileBase):
    """Request body for partially updating the authenticated patient's profile."""


class PatientProfileResponse(BaseModel):
    """Safe representation of a patient's profile returned by the API."""

    id: uuid.UUID
    user_id: uuid.UUID
    date_of_birth: date | None
    blood_group: str | None
    phone_number: str | None
    address: str | None
    emergency_contact_name: str | None
    emergency_contact_phone: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
