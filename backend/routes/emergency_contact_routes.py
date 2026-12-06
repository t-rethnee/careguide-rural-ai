"""Public retrieval of verified emergency contacts."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from database import get_db
from models import EmergencyContact, HealthcareFacility
from schemas import EmergencyContactFacilityInfo, VerifiedEmergencyContactResponse


router = APIRouter(prefix="/api/emergency-contacts", tags=["Emergency Contacts"])


def serialize_emergency_contact(
    contact: EmergencyContact,
    facility: HealthcareFacility | None,
) -> dict:
    facility_info = None
    if facility is not None:
        facility_info = EmergencyContactFacilityInfo(
            id=facility.id,
            name=facility.name,
            name_bangla=facility.name_bangla,
            address=facility.address,
            area_name=facility.area_name,
            upazila=facility.upazila,
            district=facility.district,
        ).model_dump()

    return {
        "id": contact.id,
        "facility_id": contact.facility_id,
        "contact_name": contact.contact_name,
        "contact_number": contact.contact_number,
        "contact_type": contact.contact_type,
        "is_verified": contact.is_verified,
        "facility": facility_info,
    }


@router.get("/", response_model=list[VerifiedEmergencyContactResponse])
def list_verified_emergency_contacts(db: Session = Depends(get_db)):
    try:
        rows = (
            db.query(EmergencyContact, HealthcareFacility)
            .outerjoin(
                HealthcareFacility,
                HealthcareFacility.id == EmergencyContact.facility_id,
            )
            .filter(EmergencyContact.is_verified.is_(True))
            .order_by(EmergencyContact.contact_type, EmergencyContact.id)
            .all()
        )
        return [serialize_emergency_contact(contact, facility) for contact, facility in rows]
    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Verified emergency contacts could not be loaded.",
        ) from error
