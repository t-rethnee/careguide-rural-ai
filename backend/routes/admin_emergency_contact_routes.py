"""Admin-only emergency contact management and verification APIs."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from database import get_db
from dependencies import get_current_admin
from models import EmergencyContact, HealthcareFacility, User
from routes.emergency_contact_routes import serialize_emergency_contact
from schemas import (
    EmergencyContactAdminListResponse,
    EmergencyContactAdminResponse,
    EmergencyContactCreate,
    EmergencyContactUpdate,
    EmergencyContactVerificationUpdate,
)


router = APIRouter(
    prefix="/api/admin/emergency-contacts",
    tags=["Admin Emergency Contacts"],
)


def _serialize_admin_contact(
    contact: EmergencyContact,
    facility: HealthcareFacility | None,
) -> dict:
    return {
        **serialize_emergency_contact(contact, facility),
        "source_name": contact.source_name,
        "source_url": contact.source_url,
        "verification_date": contact.verification_date,
        "created_at": contact.created_at,
    }


def _get_contact_with_facility(db: Session, contact_id: int):
    return (
        db.query(EmergencyContact, HealthcareFacility)
        .outerjoin(
            HealthcareFacility,
            HealthcareFacility.id == EmergencyContact.facility_id,
        )
        .filter(EmergencyContact.id == contact_id)
        .first()
    )


@router.get("/", response_model=EmergencyContactAdminListResponse)
def list_emergency_contacts_for_admin(
    search: str | None = Query(default=None, max_length=200),
    is_verified: bool | None = Query(default=None),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=200),
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    query = db.query(EmergencyContact, HealthcareFacility).outerjoin(
        HealthcareFacility,
        HealthcareFacility.id == EmergencyContact.facility_id,
    )
    if is_verified is not None:
        query = query.filter(EmergencyContact.is_verified.is_(is_verified))
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                EmergencyContact.contact_name.ilike(term),
                EmergencyContact.contact_number.ilike(term),
                EmergencyContact.contact_type.ilike(term),
                EmergencyContact.source_name.ilike(term),
                HealthcareFacility.name.ilike(term),
                HealthcareFacility.name_bangla.ilike(term),
            )
        )

    try:
        total = query.count()
        rows = (
            query.order_by(EmergencyContact.created_at.desc(), EmergencyContact.id.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )
        return {
            "contacts": [
                _serialize_admin_contact(contact, facility)
                for contact, facility in rows
            ],
            "total": total,
            "offset": offset,
            "limit": limit,
        }
    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Emergency contacts could not be loaded.",
        ) from error


@router.post("/", response_model=EmergencyContactAdminResponse, status_code=201)
def create_emergency_contact(
    data: EmergencyContactCreate,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    try:
        facility = db.query(HealthcareFacility).filter(
            HealthcareFacility.id == data.facility_id
        ).first()
    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Healthcare facility could not be loaded.",
        ) from error
    if facility is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Healthcare facility not found.",
        )

    contact = EmergencyContact(
        **data.model_dump(),
        is_verified=False,
        verification_date=None,
    )
    try:
        db.add(contact)
        db.commit()
        db.refresh(contact)
        return _serialize_admin_contact(contact, facility)
    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Emergency contact could not be created.",
        ) from error


@router.patch("/{contact_id}", response_model=EmergencyContactAdminResponse)
def update_emergency_contact(
    contact_id: int,
    data: EmergencyContactUpdate,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    try:
        row = _get_contact_with_facility(db, contact_id)
    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Emergency contact could not be loaded.",
        ) from error
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Emergency contact not found.",
        )

    contact, facility = row
    values = data.model_dump(exclude_unset=True)
    if "facility_id" in values:
        try:
            facility = db.query(HealthcareFacility).filter(
                HealthcareFacility.id == values["facility_id"]
            ).first()
        except Exception as error:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Healthcare facility could not be loaded.",
            ) from error
        if facility is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Healthcare facility not found.",
            )

    changed = any(getattr(contact, field) != value for field, value in values.items())
    try:
        for field, value in values.items():
            setattr(contact, field, value)
        if changed and contact.is_verified:
            contact.is_verified = False
            contact.verification_date = None
        db.commit()
        db.refresh(contact)
        return _serialize_admin_contact(contact, facility)
    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Emergency contact could not be updated.",
        ) from error


@router.patch(
    "/{contact_id}/verification",
    response_model=EmergencyContactAdminResponse,
)
def set_emergency_contact_verification(
    contact_id: int,
    data: EmergencyContactVerificationUpdate,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    try:
        row = _get_contact_with_facility(db, contact_id)
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Emergency contact not found.",
            )
        contact, facility = row
        contact.is_verified = data.is_verified
        contact.verification_date = datetime.now(timezone.utc) if data.is_verified else None
        db.commit()
        db.refresh(contact)
        return _serialize_admin_contact(contact, facility)
    except HTTPException:
        raise
    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Emergency contact verification could not be saved.",
        ) from error
