
from typing import Optional

from fastapi import (
    APIRouter,
    Depends,
    Query,
    HTTPException,
    status
)
from sqlalchemy.orm import Session

from database import get_db
from facility_search_service import search_facilities as search_facility_records
from models import HealthcareFacility
from schemas import FacilityResponse, FacilitySearchResponse


router = APIRouter(
    prefix="/api/facilities",
    tags=["Healthcare Facilities"]
)


# Location-based and service-based facility search
@router.get("/search", response_model=list[FacilitySearchResponse])
def search_facilities(
    location: Optional[str] = Query(None),
    service: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    return search_facility_records(db, location=location, service=service)


# Individual facility details
@router.get(
    "/{facility_id}",
    response_model=FacilityResponse
)
def get_facility_details(
    facility_id: int,
    db: Session = Depends(get_db)
):
    facility = db.query(HealthcareFacility).filter(
        HealthcareFacility.id == facility_id,
        HealthcareFacility.is_searchable == True
    ).first()

    if not facility:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Healthcare facility not found"
        )

    return facility
