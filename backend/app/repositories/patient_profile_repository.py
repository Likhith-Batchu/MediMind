"""
Patient profile repository — the only module that runs SQL/ORM queries
against the `patient_profiles` table.
"""

import uuid

from sqlalchemy.orm import Session

from app.models.patient_profile import PatientProfile


def get_profile_by_user_id(
    db: Session, user_id: uuid.UUID
) -> PatientProfile | None:
    return (
        db.query(PatientProfile)
        .filter(PatientProfile.user_id == user_id)
        .first()
    )


def create_profile(
    db: Session, user_id: uuid.UUID, data: dict
) -> PatientProfile:
    profile = PatientProfile(user_id=user_id, **data)
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile


def update_profile(
    db: Session, profile: PatientProfile, updates: dict
) -> PatientProfile:
    for field, value in updates.items():
        setattr(profile, field, value)
    db.commit()
    db.refresh(profile)
    return profile
