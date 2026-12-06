"""Admin-only facility contact management APIs."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from database import get_db
from dependencies import get_current_admin
from models import HealthcareFacility, User
from schemas import (
    FacilityAdminListResponse,
    FacilityContactUpdate,
    FacilityResponse,
)


router = APIRouter(prefix="/api/admin/facilities", tags=["Admin Facilities"])


@router.get("/", response_model=FacilityAdminListResponse)
def list_facilities_for_admin(
    search: str | None = Query(default=None, max_length=200),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=200),
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    query = db.query(HealthcareFacility)
    if search and search.strip():
        words = [word for word in search.strip().split() if word]
        word_filters = []
        for word in words:
            term = f"%{word}%"
            word_filters.append(
                or_(
                    HealthcareFacility.name.ilike(term),
                    HealthcareFacility.name_bangla.ilike(term),
                    HealthcareFacility.address.ilike(term),
                    HealthcareFacility.area_name.ilike(term),
                    HealthcareFacility.upazila.ilike(term),
                    HealthcareFacility.district.ilike(term),
                    HealthcareFacility.contact_number.ilike(term),
                    HealthcareFacility.email.ilike(term),
                )
            )
        if word_filters:
            query = query.filter(and_(*word_filters))

    try:
        total = query.count()
        facilities = (
            query.order_by(HealthcareFacility.name, HealthcareFacility.id)
            .offset(offset)
            .limit(limit)
            .all()
        )
    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Facility list could not be loaded.",
        ) from error
    return {
        "facilities": facilities,
        "total": total,
        "offset": offset,
        "limit": limit,
    }


@router.patch("/{facility_id}", response_model=FacilityResponse)
def update_facility_contact_details(
    facility_id: int,
    update_data: FacilityContactUpdate,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    try:
        facility = db.query(HealthcareFacility).filter(
            HealthcareFacility.id == facility_id
        ).first()
    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Facility could not be loaded.",
        ) from error
    if facility is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Healthcare facility not found.",
        )

    try:
        for field, value in update_data.model_dump(exclude_unset=True).items():
            setattr(facility, field, value)
        db.commit()
        db.refresh(facility)
        return facility
    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Facility contact details could not be saved.",
        ) from error
