
from datetime import datetime
import re
from typing import Annotated, Literal, Optional

from pydantic import (
    AliasChoices,
    BaseModel,
    EmailStr,
    Field,
    StrictBool,
    field_validator,
    model_validator,
)

class UserRegister(BaseModel):

    full_name: str = Field(min_length=2, max_length=100)

    email: EmailStr

    password: str = Field(min_length=8)

    confirm_password: str

    @model_validator(mode="after")
    def check_password(self):
        if self.password != self.confirm_password:
            raise ValueError("Passwords do not match")
        return self


class UserLogin(BaseModel):

    email: EmailStr

    password: str


class UserResponse(BaseModel):

    id: int
    full_name: str
    email: EmailStr
    role: str

    class Config:
        from_attributes = True

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ConversationMessageResponse(BaseModel):
    id: int
    role: Literal["user", "assistant"]
    content: str
    created_at: datetime

    class Config:
        from_attributes = True


class ConversationSummary(BaseModel):
    id: int
    title: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ConversationDetail(ConversationSummary):
    messages: list[ConversationMessageResponse]


class ConversationListResponse(BaseModel):
    conversations: list[ConversationSummary]
    total: int
    offset: int
    limit: int


class ConversationDeleteResponse(BaseModel):
    message: str
    conversation_id: int


class FacilityResponse(BaseModel):
    id: int
    name: str
    name_bangla: Optional[str] = None
    facility_type: str
    district: str
    upazila: str
    area_name: str
    address: Optional[str] = None
    contact_number: Optional[str] = None
    email: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None

    class Config:
        from_attributes = True


class FacilityAdminListResponse(BaseModel):
    facilities: list[FacilityResponse]
    total: int
    offset: int
    limit: int


class FacilityContactUpdate(BaseModel):
    """Admin-edited public facility contact details; null or blank clears a value."""

    model_config = {"extra": "forbid"}

    address: Optional[str] = Field(default=None, max_length=2000)
    contact_number: Optional[str] = Field(default=None, max_length=30)
    email: Optional[EmailStr] = Field(default=None, max_length=255)

    @field_validator("address", mode="before")
    @classmethod
    def normalize_address(cls, value):
        if value is None:
            return None
        if not isinstance(value, str):
            return value
        normalized = value.strip()
        return normalized or None

    @field_validator("contact_number", mode="before")
    @classmethod
    def normalize_contact_number(cls, value):
        if value is None:
            return None
        if not isinstance(value, str):
            return value
        normalized = " ".join(value.split())
        if not normalized:
            return None
        if not re.fullmatch(r"\+?[0-9][0-9().\-\s]{2,29}", normalized):
            raise ValueError("Phone number contains unsupported characters.")
        return normalized

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value):
        if value is None:
            return None
        if not isinstance(value, str):
            return value
        normalized = value.strip()
        return normalized or None

    @model_validator(mode="after")
    def require_an_update_field(self):
        if not self.model_fields_set:
            raise ValueError("At least one facility contact field must be supplied.")
        return self


class FacilityServiceResponse(BaseModel):
    service_name: str
    service_category: str

    class Config:
        from_attributes = True


class FacilitySearchResponse(FacilityResponse):
    matched_services: list[FacilityServiceResponse] = Field(default_factory=list)


class EmergencyContactFacilityInfo(BaseModel):
    id: int
    name: str
    name_bangla: Optional[str] = None
    address: Optional[str] = None
    area_name: str
    upazila: str
    district: str


class EmergencyContactCreate(BaseModel):
    model_config = {"extra": "forbid"}

    facility_id: int = Field(gt=0)
    contact_name: Optional[str] = Field(default=None, max_length=150)
    contact_number: str = Field(min_length=3, max_length=30)
    contact_type: str = Field(min_length=1, max_length=100)
    source_name: Optional[str] = Field(default=None, max_length=255)
    source_url: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("contact_name", "source_name", "source_url", mode="before")
    @classmethod
    def normalize_optional_text(cls, value):
        if value is None:
            return None
        if not isinstance(value, str):
            return value
        return value.strip() or None

    @field_validator("contact_type")
    @classmethod
    def normalize_contact_type(cls, value):
        normalized = value.strip()
        if not normalized:
            raise ValueError("Contact type is required.")
        return normalized

    @field_validator("contact_number")
    @classmethod
    def validate_contact_number(cls, value):
        normalized = " ".join(value.split())
        if not re.fullmatch(r"\+?[0-9][0-9().\-\s]{2,29}", normalized):
            raise ValueError("Enter a valid phone number.")
        return normalized


class EmergencyContactUpdate(BaseModel):
    model_config = {"extra": "forbid"}

    facility_id: Optional[int] = Field(default=None, gt=0)
    contact_name: Optional[str] = Field(default=None, max_length=150)
    contact_number: Optional[str] = Field(default=None, min_length=3, max_length=30)
    contact_type: Optional[str] = Field(default=None, min_length=1, max_length=100)
    source_name: Optional[str] = Field(default=None, max_length=255)
    source_url: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("contact_name", "source_name", "source_url", mode="before")
    @classmethod
    def normalize_optional_text(cls, value):
        if value is None:
            return None
        if not isinstance(value, str):
            return value
        return value.strip() or None

    @field_validator("contact_number")
    @classmethod
    def validate_contact_number(cls, value):
        if value is None:
            raise ValueError("Contact number cannot be empty.")
        normalized = " ".join(value.split())
        if not re.fullmatch(r"\+?[0-9][0-9().\-\s]{2,29}", normalized):
            raise ValueError("Enter a valid phone number.")
        return normalized

    @field_validator("contact_type")
    @classmethod
    def validate_contact_type(cls, value):
        if value is None:
            raise ValueError("Contact type cannot be empty.")
        normalized = value.strip()
        if not normalized:
            raise ValueError("Contact type cannot be empty.")
        return normalized

    @model_validator(mode="after")
    def require_an_update_field(self):
        if not self.model_fields_set:
            raise ValueError("At least one emergency contact field must be supplied.")
        return self


class EmergencyContactVerificationUpdate(BaseModel):
    model_config = {"extra": "forbid"}

    is_verified: StrictBool


class EmergencyContactAdminResponse(BaseModel):
    id: int
    facility_id: int
    contact_name: Optional[str] = None
    contact_number: str
    contact_type: str
    source_name: Optional[str] = None
    source_url: Optional[str] = None
    is_verified: bool
    verification_date: Optional[datetime] = None
    created_at: Optional[datetime] = None
    facility: Optional[EmergencyContactFacilityInfo] = None


class EmergencyContactAdminListResponse(BaseModel):
    contacts: list[EmergencyContactAdminResponse]
    total: int
    offset: int
    limit: int


class VerifiedEmergencyContactResponse(BaseModel):
    id: int
    contact_name: Optional[str] = None
    contact_number: str
    contact_type: str
    is_verified: Literal[True]
    facility: Optional[EmergencyContactFacilityInfo] = None


class ExtractedMedicineDetails(BaseModel):
    """Medicine details transcribed from a prescription; unknown values stay null."""

    medicine_name: Optional[str] = Field(default=None, max_length=200)
    strength: Optional[str] = Field(default=None, max_length=100)
    instructions: Optional[str] = Field(default=None, max_length=1000)
    duration: Optional[str] = Field(default=None, max_length=200)
    uncertain_fields: list[Annotated[str, Field(max_length=64)]] = Field(
        default_factory=list,
        max_length=10,
    )


class PrescriptionOCRResult(BaseModel):
    """Unverified text and medicine details extracted from an uploaded prescription."""

    prescription_text: str = ""
    medicines: list[ExtractedMedicineDetails] = Field(default_factory=list)
    other_instructions: list[str] = Field(default_factory=list)
    unreadable_text: list[str] = Field(default_factory=list)
    uncertain_fields: list[str] = Field(default_factory=list)
    verified: Literal[False] = False


class PrescriptionVerification(BaseModel):
    """User-reviewed prescription details submitted before explanation generation."""

    medicines: list[ExtractedMedicineDetails] = Field(min_length=1, max_length=20)
    other_instructions: list[Annotated[str, Field(max_length=2000)]] = Field(
        default_factory=list,
        max_length=25,
    )
    confirmed: Literal[True]


class BanglaPrescriptionExplanation(BaseModel):
    """Simple Bangla explanation generated from user-verified prescription details."""

    explanation_bangla: str = Field(min_length=1)
    medicine_explanations: list[str] = Field(default_factory=list)


class PrescriptionExplanationRequest(PrescriptionVerification):
    """Verified prescription details with optional, explicit history consent."""

    consent_to_save: StrictBool = False


class PrescriptionHistoryContent(BaseModel):
    """Validated payload that may be persisted after explicit consent."""

    confirmed_details: PrescriptionVerification
    explanation_bangla: str = Field(min_length=1, max_length=12000)
    medicine_explanations: list[Annotated[str, Field(max_length=5000)]] = Field(
        max_length=20,
    )

    @model_validator(mode="after")
    def check_medicine_explanation_count(self):
        if len(self.medicine_explanations) != len(self.confirmed_details.medicines):
            raise ValueError("There must be one saved explanation per confirmed medicine.")
        return self


class PrescriptionHistorySummary(BaseModel):
    id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class PrescriptionHistoryDetail(PrescriptionHistorySummary):
    confirmed_details: PrescriptionVerification
    explanation_bangla: str
    medicine_explanations: list[str]


class PrescriptionHistoryListResponse(BaseModel):
    items: list[PrescriptionHistorySummary]
    total: int
    offset: int
    limit: int


class PrescriptionHistoryDeleteResponse(BaseModel):
    message: str
    history_id: int


ReportCategory = Literal[
    "incorrect_ai_information",
    "outdated_facility_information",
]


class ReportCreate(BaseModel):
    """Authenticated user report with validated optional context references."""

    question: str | None = Field(default=None, max_length=2000)
    ai_response: str | None = Field(default=None, max_length=12000)
    report_type: ReportCategory = Field(
        validation_alias=AliasChoices("report_type", "report_category"),
    )
    description: str = Field(min_length=5, max_length=3000)
    facility_id: int | None = Field(default=None, gt=0)
    conversation_id: int | None = Field(default=None, gt=0)
    message_id: int | None = Field(default=None, gt=0)

    @field_validator("report_type", mode="before")
    @classmethod
    def normalize_legacy_categories(cls, value):
        # Preserve common values from older clients while storing controlled categories.
        return {
            "inaccurate": "incorrect_ai_information",
            "outdated": "outdated_facility_information",
        }.get(value, value) if isinstance(value, str) else value


class ReportFacilityReference(BaseModel):
    id: int
    name: str
    name_bangla: str | None = None
    district: str
    upazila: str


class ReportConversationReference(BaseModel):
    id: int
    title: str


class ReportMessageReference(BaseModel):
    id: int
    role: Literal["user", "assistant"]
    content: str


class UserReportResponse(BaseModel):
    id: int
    user_id: int
    question: str | None
    ai_response: str | None
    report_type: str
    report_category: str
    description: str
    status: str
    facility_id: int | None
    conversation_id: int | None
    message_id: int | None
    facility: ReportFacilityReference | None = None
    conversation: ReportConversationReference | None = None
    message: ReportMessageReference | None = None
    created_at: datetime


class UserReportListResponse(BaseModel):
    reports: list[UserReportResponse]
    total: int
    offset: int
    limit: int


class UserReportDeleteResponse(BaseModel):
    message: str
    report_id: int


class AdminReportListItem(UserReportResponse):
    pass


class AdminReportDetail(UserReportResponse):
    admin_note: str | None
    reviewed_by: int | None
    reviewed_at: datetime | None


class AdminReportListResponse(BaseModel):
    total_reports: int
    reports: list[AdminReportListItem]
