
from typing import Literal, Optional

from pydantic import BaseModel, EmailStr, Field, model_validator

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


class ExtractedMedicineDetails(BaseModel):
    """Medicine details transcribed from a prescription; unknown values stay null."""

    medicine_name: Optional[str] = None
    strength: Optional[str] = None
    instructions: Optional[str] = None
    duration: Optional[str] = None
    uncertain_fields: list[str] = Field(default_factory=list)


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

    medicines: list[ExtractedMedicineDetails] = Field(min_length=1)
    other_instructions: list[str] = Field(default_factory=list)
    confirmed: Literal[True]


class BanglaPrescriptionExplanation(BaseModel):
    """Simple Bangla explanation generated from user-verified prescription details."""

    explanation_bangla: str = Field(min_length=1)
    medicine_explanations: list[str] = Field(default_factory=list)
