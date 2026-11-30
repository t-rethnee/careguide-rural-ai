"""Authenticated API for transient prescription image OCR."""

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from dependencies import get_current_user
from models import User
from prescription_service import (
    MAX_PRESCRIPTION_SIZE,
    PrescriptionClassificationError,
    PrescriptionServiceError,
    extract_prescription_ocr,
    generate_bangla_prescription_explanation,
    validate_prescription_image,
)
from schemas import (
    BanglaPrescriptionExplanation,
    PrescriptionOCRResult,
    PrescriptionVerification,
)


router = APIRouter(
    prefix="/api/prescriptions",
    tags=["Prescription Explanation"],
)


@router.post(
    "/upload",
    response_model=PrescriptionOCRResult,
    status_code=status.HTTP_200_OK,
)
async def upload_prescription_image(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    """Run Gemini OCR on an in-memory prescription image without storing it."""
    del current_user  # Authentication is required; no user data is needed for OCR.

    try:
        if not file.filename:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A filename is required.",
            )

        # Read at most one byte beyond the limit so oversized uploads are detected
        # without loading an unbounded request body into memory.
        image_bytes = await file.read(MAX_PRESCRIPTION_SIZE + 1)
        try:
            validate_prescription_image(image_bytes, file.filename)
        except ValueError as error:
            if len(image_bytes) > MAX_PRESCRIPTION_SIZE:
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail="Prescription image must not exceed 10 MB.",
                ) from error
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(error),
            ) from error

        return extract_prescription_ocr(image_bytes, file.filename)

    except HTTPException:
        raise
    except PrescriptionClassificationError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": error.code, "message": error.message},
        ) from error
    except PrescriptionServiceError as error:
        # Keep upstream details and response content out of client-facing errors.
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to process the prescription image. Please try again.",
        ) from error
    finally:
        await file.close()


@router.post(
    "/verify",
    response_model=PrescriptionVerification,
    status_code=status.HTTP_200_OK,
)
def verify_prescription_details(
    data: PrescriptionVerification,
    current_user: User = Depends(get_current_user),
):
    """Accept explicitly confirmed, user-reviewed prescription details in memory."""
    del current_user  # Require authentication; no prescription data is persisted.
    return data


@router.post(
    "/explain",
    response_model=BanglaPrescriptionExplanation,
    status_code=status.HTTP_200_OK,
)
def explain_prescription(
    data: PrescriptionVerification,
    current_user: User = Depends(get_current_user),
):
    """Return a Bangla explanation for explicitly verified prescription details."""
    del current_user  # Require authentication; prescription details remain transient.
    if data.confirmed is not True:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Prescription details must be confirmed before explanation.",
        )

    try:
        return generate_bangla_prescription_explanation(data)
    except PrescriptionServiceError as error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to explain the prescription. Please try again.",
        ) from error
