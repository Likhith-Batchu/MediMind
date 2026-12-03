"""
Authenticated patient profile routes.

Restricted to users with the `patient` role via `require_patient`, and
always scoped to `current_user.id` so a patient can only access or modify
their own profile.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import require_patient
from app.models.user import User
from app.schemas.patient_profile import (
    PatientProfileCreate,
    PatientProfileResponse,
    PatientProfileUpdate,
)
from app.services import patient_profile_service

router = APIRouter(prefix="/patients/me/profile", tags=["patient-profile"])


@router.get("", response_model=PatientProfileResponse)
def get_my_profile(
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
):
    try:
        return patient_profile_service.get_own_profile(db, current_user.id)
    except patient_profile_service.PatientProfileNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient profile not found",
        )


@router.post(
    "",
    response_model=PatientProfileResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_my_profile(
    payload: PatientProfileCreate,
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
):
    try:
        return patient_profile_service.create_own_profile(
            db, current_user.id, payload
        )
    except patient_profile_service.PatientProfileAlreadyExistsError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Patient profile already exists",
        )


@router.put("", response_model=PatientProfileResponse)
def replace_my_profile(
    payload: PatientProfileCreate,
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
):
    try:
        return patient_profile_service.replace_own_profile(
            db, current_user.id, payload
        )
    except patient_profile_service.PatientProfileNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient profile not found",
        )


@router.patch("", response_model=PatientProfileResponse)
def update_my_profile(
    payload: PatientProfileUpdate,
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
):
    try:
        return patient_profile_service.update_own_profile(
            db, current_user.id, payload
        )
    except patient_profile_service.PatientProfileNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient profile not found",
        )
