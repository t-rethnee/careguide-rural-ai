"""Shared database search for public and assistant facility search."""

from sqlalchemy import or_
from sqlalchemy.orm import Session

from models import FacilityService, HealthcareFacility
from schemas import FacilitySearchResponse


def search_facilities(
    db: Session,
    location: str | None = None,
    service: str | None = None,
    service_terms: tuple[str, ...] | list[str] | None = None,
) -> list[FacilitySearchResponse]:
    """Search searchable facilities and attach applicable service records."""
    query = db.query(HealthcareFacility).filter(
        HealthcareFacility.is_searchable.is_(True)
    )

    if location and location.strip():
        search_term = f"%{location.strip()}%"
        query = query.filter(
            or_(
                HealthcareFacility.area_name.ilike(search_term),
                HealthcareFacility.upazila.ilike(search_term),
                HealthcareFacility.district.ilike(search_term),
                HealthcareFacility.address.ilike(search_term),
                HealthcareFacility.name.ilike(search_term),
                HealthcareFacility.name_bangla.ilike(search_term),
            )
        )

    cleaned_terms = [
        term.strip()
        for term in (service_terms or (() if not (service and service.strip()) else (service,)))
        if term and term.strip()
    ]
    matching_services = []
    if cleaned_terms:
        service_filters = [
            or_(
                FacilityService.service_name.ilike(f"%{term}%"),
                FacilityService.service_category.ilike(f"%{term}%"),
            )
            for term in cleaned_terms
        ]
        matching_services = (
            db.query(FacilityService)
            .filter(or_(*service_filters))
            .order_by(FacilityService.service_name)
            .all()
        )
        matching_facility_ids = {item.facility_id for item in matching_services}
        if not matching_facility_ids:
            return []
        query = query.filter(HealthcareFacility.id.in_(matching_facility_ids))

    facilities = query.distinct().order_by(HealthcareFacility.name).all()
    facility_ids = [facility.id for facility in facilities]

    if not cleaned_terms and facility_ids:
        matching_services = (
            db.query(FacilityService)
            .filter(FacilityService.facility_id.in_(facility_ids))
            .order_by(FacilityService.service_name)
            .all()
        )

    services_by_facility: dict[int, list[FacilityService]] = {}
    for item in matching_services:
        services_by_facility.setdefault(item.facility_id, []).append(item)

    return [
        FacilitySearchResponse(
            **{
                column.name: getattr(facility, column.name)
                for column in HealthcareFacility.__table__.columns
            },
            matched_services=services_by_facility.get(facility.id, []),
        )
        for facility in facilities
    ]
