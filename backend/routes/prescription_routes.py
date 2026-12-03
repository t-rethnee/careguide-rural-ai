"""Authenticated API for transient prescription image OCR."""

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from pydantic import ValidationError
from sqlalchemy.orm import Session

from database import get_db
from dependencies import get_current_user
from models import PrescriptionExplanationHistory, User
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
    PrescriptionExplanationRequest,
    PrescriptionHistoryDeleteResponse,
    PrescriptionHistoryDetail,
    PrescriptionHistoryListResponse,
    PrescriptionHistoryContent,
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
    data: PrescriptionExplanationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Explain verified details and persist them only with explicit user consent."""
    if data.confirmed is not True:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Prescription details must be confirmed before explanation.",
        )

    try:
        explanation = generate_bangla_prescription_explanation(data)
    except PrescriptionServiceError as error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to explain the prescription. Please try again.",
        ) from error

    if data.consent_to_save is True:
        try:
            history_content = PrescriptionHistoryContent(
                confirmed_details=data.model_dump(
                    mode="json",
                    exclude={"consent_to_save"},
                ),
                explanation_bangla=explanation.explanation_bangla,
                medicine_explanations=explanation.medicine_explanations,
            )
        except ValidationError as error:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail={
                    "code": "HISTORY_CONTENT_TOO_LARGE",
                    "message": "The generated explanation exceeds saved-history size limits; nothing was saved.",
                },
            ) from error

        history_entry = PrescriptionExplanationHistory(
            user_id=current_user.id,
            confirmed_details=history_content.confirmed_details.model_dump(
                mode="json",
            ),
            explanation_bangla=history_content.explanation_bangla,
            medicine_explanations=history_content.medicine_explanations,
        )
        try:
            db.add(history_entry)
            db.commit()
        except Exception as error:
            db.rollback()
            print("PRESCRIPTION HISTORY DATABASE ERROR: save failed")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="The explanation was generated, but could not be saved.",
            ) from error

    return explanation


@router.get(
    "/history",
    response_model=PrescriptionHistoryListResponse,
)
def list_prescription_history(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        query = db.query(PrescriptionExplanationHistory).filter(
            PrescriptionExplanationHistory.user_id == current_user.id
        )
        total = query.count()
        items = (
            query.order_by(
                PrescriptionExplanationHistory.created_at.desc(),
                PrescriptionExplanationHistory.id.desc(),
            )
            .offset(offset)
            .limit(limit)
            .all()
        )
        return {"items": items, "total": total, "offset": offset, "limit": limit}
    except Exception as error:
        print("PRESCRIPTION HISTORY DATABASE ERROR: list failed")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Prescription history is temporarily unavailable.",
        ) from error


@router.get(
    "/history/{history_id}",
    response_model=PrescriptionHistoryDetail,
)
def get_prescription_history(
    history_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        history_entry = (
            db.query(PrescriptionExplanationHistory)
            .filter(
                PrescriptionExplanationHistory.id == history_id,
                PrescriptionExplanationHistory.user_id == current_user.id,
            )
            .first()
        )
    except Exception as error:
        print("PRESCRIPTION HISTORY DATABASE ERROR: retrieval failed")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Prescription history is temporarily unavailable.",
        ) from error

    if history_entry is None:
        raise HTTPException(status_code=404, detail="Prescription history not found.")
    return history_entry


@router.delete(
    "/history/{history_id}",
    response_model=PrescriptionHistoryDeleteResponse,
)
def delete_prescription_history(
    history_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        history_entry = (
            db.query(PrescriptionExplanationHistory)
            .filter(
                PrescriptionExplanationHistory.id == history_id,
                PrescriptionExplanationHistory.user_id == current_user.id,
            )
            .first()
        )
        if history_entry is None:
            raise HTTPException(status_code=404, detail="Prescription history not found.")
        db.delete(history_entry)
        db.commit()
    except HTTPException:
        raise
    except Exception as error:
        db.rollback()
        print("PRESCRIPTION HISTORY DATABASE ERROR: delete failed")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to delete prescription history right now.",
        ) from error

    return {
        "message": "Prescription history deleted successfully.",
        "history_id": history_id,
    }
