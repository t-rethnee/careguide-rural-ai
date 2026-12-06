"""Conservative, database-backed intent and term extraction for chat."""

import re
from dataclasses import dataclass

from sqlalchemy.orm import Session

from models import FacilityService, HealthcareFacility


# This exact Bangla location form is present in the stored name_bangla for
# Savar Upazila Health Complex; it is a location alias, not a service alias.
VERIFIED_LOCATION_ALIASES: dict[str, tuple[str, ...]] = {
    "savar": ("\u09b8\u09be\u09ad\u09be\u09b0",),
}

# Conversational Bangla aliases are mapped only to the service labels specified
# for this feature. Facility results still require matching stored service rows.
VERIFIED_SERVICE_ALIASES: dict[str, str] = {
    "\u09a1\u09be\u0995\u09cd\u09a4\u09be\u09b0 \u09a6\u09c7\u0996\u09be\u09a4\u09c7 \u099a\u09be\u0987": "OPD",
    "\u09ac\u09b9\u09bf\u09b0\u09cd\u09ac\u09bf\u09ad\u09be\u0997": "OPD",
    "\u09b9\u09be\u09b8\u09aa\u09be\u09a4\u09be\u09b2\u09c7 \u09a1\u09be\u0995\u09cd\u09a4\u09be\u09b0 \u09a6\u09c7\u0996\u09be\u09a8\u09cb": "OPD",
    "\u09b8\u09be\u09a7\u09be\u09b0\u09a3 \u099a\u09bf\u0995\u09bf\u09ce\u09b8\u09be \u0995\u09cb\u09a5\u09be\u09df \u09aa\u09be\u09ac": "OPD",
    "\u0993\u09b7\u09c1\u09a7 \u0995\u09cb\u09a5\u09be\u09df \u09aa\u09be\u09ac": "Pharmacy",
    "\u0993\u09b7\u09c1\u09a7 \u0995\u09c7\u09a8\u09be\u09b0 \u099c\u09be\u09df\u0997\u09be": "Pharmacy",
    "\u09b0\u0995\u09cd\u09a4 \u09aa\u09b0\u09c0\u0995\u09cd\u09b7\u09be \u0995\u09cb\u09a5\u09be\u09df \u0995\u09b0\u09be\u09ac": "Pathology",
    "\u09aa\u09b0\u09c0\u0995\u09cd\u09b7\u09be-\u09a8\u09bf\u09b0\u09c0\u0995\u09cd\u09b7\u09be \u0995\u09cb\u09a5\u09be\u09df \u09b9\u09df": "Pathology",
    "\u09aa\u09cd\u09af\u09be\u09a5\u09b2\u099c\u09bf": "Pathology",
    "\u0985\u09cd\u09af\u09be\u09ae\u09cd\u09ac\u09c1\u09b2\u09c7\u09a8\u09cd\u09b8 \u0995\u09cb\u09a5\u09be\u09df \u09aa\u09be\u09ac": "Ambulance",
    "\u09b0\u09cb\u0997\u09c0 \u09a8\u09c7\u0993\u09df\u09be\u09b0 \u0997\u09be\u09dc\u09bf": "Ambulance",
    "\u099c\u09b0\u09c1\u09b0\u09bf \u099a\u09bf\u0995\u09bf\u09ce\u09b8\u09be \u0995\u09cb\u09a5\u09be\u09df \u09aa\u09be\u09ac": "Emergency",
    "\u099c\u09b0\u09c1\u09b0\u09bf \u09ac\u09bf\u09ad\u09be\u0997": "Emergency",
}

FACILITY_CUES = (
    "hospital", "hospitals", "clinic", "clinics", "health center", "health centers",
    "health centre", "health centres", "healthcare facility", "healthcare facilities",
    "\u09b9\u09be\u09b8\u09aa\u09be\u09a4\u09be\u09b2", "\u0995\u09cd\u09b2\u09bf\u09a8\u09bf\u0995", "\u09b8\u09cd\u09ac\u09be\u09b8\u09cd\u09a5\u09cd\u09af\u0995\u09c7\u09a8\u09cd\u09a6\u09cd\u09b0", "\u09b8\u09cd\u09ac\u09be\u09b8\u09cd\u09a5\u09cd\u09af \u0995\u09c7\u09a8\u09cd\u09a6\u09cd\u09b0",
    "\u099a\u09bf\u0995\u09bf\u09ce\u09b8\u09be \u0995\u09c7\u09a8\u09cd\u09a6\u09cd\u09b0", "\u09b9\u09be\u09b8\u09aa\u09be\u09a4\u09be\u09b2\u09c7",
)
NAVIGATION_CUES = (
    "where", "find", "available", "nearby", "near me", "around me",
    "\u0995\u09cb\u09a5\u09be\u09af\u09bc", "\u0995\u09cb\u09a5\u09be\u09df", "\u09aa\u09be\u0993\u09af\u09bc\u09be \u09af\u09be\u09ac\u09c7", "\u09aa\u09be\u0993\u09df\u09be \u09af\u09be\u09ac\u09c7",
    "\u0995\u09cb\u09a5\u09be\u09af\u09bc \u09aa\u09be\u09ac", "\u0995\u09cb\u09a5\u09be\u09df \u09aa\u09be\u09ac", "\u0995\u09be\u099b\u09be\u0995\u09be\u099b\u09bf",
    "\u0986\u09ae\u09be\u09b0 \u098f\u09b2\u09be\u0995\u09be\u09af\u09bc", "\u0986\u09ae\u09be\u09b0 \u098f\u09b2\u09be\u0995\u09be\u09df",
)
HEALTHCARE_OFFERING_CUES = (
    "service", "care", "treatment", "department", "specialist",
    "pediatric", "pediatrics", "child care", "children's care",
    "\u099a\u09bf\u0995\u09bf\u09ce\u09b8\u09be", "\u09b8\u09c7\u09ac\u09be", "\u09ac\u09bf\u09ad\u09be\u0997",
    "\u09b6\u09bf\u09b6\u09c1",
)
NEARBY_CUES = (
    "near me", "nearby", "around me", "\u0995\u09be\u099b\u09be\u0995\u09be\u099b\u09bf",
    "\u0986\u09ae\u09be\u09b0 \u098f\u09b2\u09be\u0995\u09be\u09af\u09bc", "\u0986\u09ae\u09be\u09b0 \u098f\u09b2\u09be\u0995\u09be\u09df",
)
BANGLA_CONJUNCTIONS = ("\u098f\u09ac\u0982", "\u0986\u09b0")


@dataclass(frozen=True)
class FacilityIntent:
    is_facility_request: bool
    location: str | None = None
    service: str | None = None
    needs_location: bool = False
    service_was_recognized: bool = False
    service_search_requested: bool = False
    needs_service_clarification: bool = False


def split_question_segments(question: str) -> list[str]:
    """Split clear sentence/conjunction boundaries for safe mixed routing."""
    segments = re.split(r"(?<=[?!.\u0964])\s+|\s+(?:and|also)\s+", question.strip(), flags=re.IGNORECASE)
    for conjunction in BANGLA_CONJUNCTIONS:
        segments = [
            part
            for segment in segments
            for part in re.split(
                rf"\s+{re.escape(conjunction)}\s+",
                segment,
                flags=re.IGNORECASE,
            )
        ]
    return [part.strip(" ,;:") for part in segments if part.strip(" ,;:")]


def _normalize(value: str) -> str:
    value = value.casefold()
    value = re.sub(r"[^\w]+", " ", value, flags=re.UNICODE)
    return " ".join(value.split())


def _contains_term(question: str, term: str) -> bool:
    normalized_question = _normalize(question)
    normalized_term = _normalize(term)
    if not normalized_term:
        return False

    # Bangla words may have attached postpositions, e.g. "সাভারে" for "সাভার".
    if any("\u0980" <= char <= "\u09ff" for char in normalized_term):
        return normalized_term in normalized_question

    return re.search(
        rf"(?<![\w]){re.escape(normalized_term)}(?![\w])",
        normalized_question,
        flags=re.UNICODE,
    ) is not None


def _has_any(question: str, terms: tuple[str, ...]) -> bool:
    return any(_contains_term(question, term) for term in terms)


def detect_facility_intent(question: str, db: Session) -> FacilityIntent:
    """Extract known location/service terms without inferring unlisted services."""
    has_facility_cue = _has_any(question, FACILITY_CUES)
    has_navigation_cue = _has_any(question, NAVIGATION_CUES)
    has_offering_cue = _has_any(question, HEALTHCARE_OFFERING_CUES)
    matched_aliases = [
        (alias, service_name)
        for alias, service_name in VERIFIED_SERVICE_ALIASES.items()
        if _contains_term(question, alias)
    ]
    alias_services = {service_name for _, service_name in matched_aliases}
    if not (has_facility_cue or has_navigation_cue or matched_aliases):
        return FacilityIntent(is_facility_request=False)

    facilities = (
        db.query(HealthcareFacility)
        .filter(HealthcareFacility.is_searchable.is_(True))
        .all()
    )
    # More specific locality fields take precedence over district and names.
    location_candidates: list[tuple[int, str]] = []
    for facility in facilities:
        for priority, value in (
            (0, facility.area_name),
            (1, facility.upazila),
            (2, facility.district),
            (3, facility.name),
            (3, facility.name_bangla),
        ):
            if value and len(_normalize(value)) >= 3:
                location_candidates.append((priority, value.strip()))

    known_location_values = {_normalize(value) for _, value in location_candidates}
    for canonical, aliases in VERIFIED_LOCATION_ALIASES.items():
        if _normalize(canonical) in known_location_values:
            location_candidates.extend((1, alias) for alias in aliases)

    matched_locations = [
        (priority, value)
        for priority, value in location_candidates
        if _contains_term(question, value)
    ]
    location = None
    if matched_locations:
        matched_locations.sort(
            key=lambda item: (item[0], -len(_normalize(item[1])))
        )
        selected = matched_locations[0][1]
        location = next(
            (
                canonical
                for canonical, aliases in VERIFIED_LOCATION_ALIASES.items()
                if any(_normalize(selected) == _normalize(alias) for alias in aliases)
            ),
            selected,
        )

    service_rows = (
        db.query(FacilityService.service_name, FacilityService.service_category)
        .join(
            HealthcareFacility,
            HealthcareFacility.id == FacilityService.facility_id,
        )
        .filter(HealthcareFacility.is_searchable.is_(True))
        .all()
    )
    service_candidates = {
        value.strip()
        for row in service_rows
        for value in (row.service_name, row.service_category)
        if value and len(_normalize(value)) >= 3
    }
    matched_services = [
        candidate
        for candidate in service_candidates
        if _contains_term(question, candidate)
    ]
    service = next(iter(alias_services)) if len(alias_services) == 1 else None
    if service is None and not alias_services and matched_services:
        matched_services.sort(
            key=lambda value: (-len(_normalize(value)), value.casefold())
        )
        service = matched_services[0]

    service_request = (
        bool(matched_aliases)
        or (has_navigation_cue and (has_offering_cue or service is not None))
    )
    is_facility_request = has_facility_cue or service_request
    if not is_facility_request:
        return FacilityIntent(is_facility_request=False)

    needs_location = (
        location is None
        and (
            _has_any(question, NEARBY_CUES)
            or (has_facility_cue and service is None and not service_request)
        )
    )
    return FacilityIntent(
        is_facility_request=True,
        location=location,
        service=service,
        needs_location=needs_location,
        service_was_recognized=service is not None,
        service_search_requested=service_request,
        needs_service_clarification=len(alias_services) > 1,
    )

