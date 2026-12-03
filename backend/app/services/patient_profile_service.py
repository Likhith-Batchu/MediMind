"""
Patient profile business logic.

All operations are scoped strictly to the authenticated patient's `user_id`
from the verified JWT — never accepted from client payloads or URL params.
"""

import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.patient_profile import PatientProfile
from app.repositories import patient_profile_repository
from app.schemas.patient_profile import (
    PatientProfileCreate,
    PatientProfileUpdate,
)


class PatientProfileNotFoundError(Exception):
    pass


class PatientProfileAlreadyExistsError(Exception):
    pass


def get_own_profile(db: Session, user_id: uuid.UUID) -> PatientProfile:
    profile = patient_profile_repository.get_profile_by_user_id(db, user_id)
    if profile is None:
        raise PatientProfileNotFoundError("Patient profile not found")
    return profile


def create_own_profile(
    db: Session, user_id: uuid.UUID, payload: PatientProfileCreate
) -> PatientProfile:
    existing = patient_profile_repository.get_profile_by_user_id(db, user_id)
    if existing is not None:
        raise PatientProfileAlreadyExistsError(
            "Patient profile already exists for this user"
        )

    try:
        return patient_profile_repository.create_profile(
            db, user_id=user_id, data=payload.model_dump()
        )
    except IntegrityError:
        db.rollback()
        raise PatientProfileAlreadyExistsError(
            "Patient profile already exists for this user"
        )


def replace_own_profile(
    db: Session, user_id: uuid.UUID, payload: PatientProfileCreate
) -> PatientProfile:
    profile = get_own_profile(db, user_id)
    return patient_profile_repository.update_profile(
        db, profile=profile, updates=payload.model_dump()
    )


def update_own_profile(
    db: Session, user_id: uuid.UUID, payload: PatientProfileUpdate
) -> PatientProfile:
    profile = get_own_profile(db, user_id)
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        return profile
    return patient_profile_repository.update_profile(
        db, profile=profile, updates=updates
    )
