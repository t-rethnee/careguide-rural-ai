"""Authenticated user report submission and history APIs."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, selectinload

from database import get_db
from dependencies import get_current_user
from models import (
    Conversation,
    ConversationMessage,
    HealthcareFacility,
    User,
    UserReport,
)
from schemas import (
    ReportCreate,
    UserReportDeleteResponse,
    UserReportListResponse,
    UserReportResponse,
)


router = APIRouter(prefix="/api/reports", tags=["User Reports"])


def serialize_report(report: UserReport) -> dict:
    facility = report.facility
    conversation = report.conversation
    message = report.message
    return {
        "id": report.id,
        "user_id": report.user_id,
        "question": report.question,
        "ai_response": report.ai_response,
        "report_type": report.report_type,
        "report_category": report.report_type,
        "description": report.description,
        "status": report.status,
        "facility_id": report.facility_id,
        "conversation_id": report.conversation_id,
        "message_id": report.message_id,
        "facility": (
            {
                "id": facility.id,
                "name": facility.name,
                "name_bangla": facility.name_bangla,
                "district": facility.district,
                "upazila": facility.upazila,
            }
            if facility
            else None
        ),
        "conversation": (
            {"id": conversation.id, "title": conversation.title}
            if conversation
            else None
        ),
        "message": (
            {"id": message.id, "role": message.role, "content": message.content}
            if message
            else None
        ),
        "created_at": report.created_at,
    }


def validate_report_references(
    report_data: ReportCreate,
    current_user: User,
    db: Session,
) -> tuple[int | None, int | None, int | None]:
    if report_data.facility_id is not None:
        facility = db.query(HealthcareFacility.id).filter(
            HealthcareFacility.id == report_data.facility_id
        ).first()
        if facility is None:
            raise HTTPException(status_code=404, detail="Facility not found.")

    conversation = None
    if report_data.conversation_id is not None:
        conversation = (
            db.query(Conversation)
            .filter(
                Conversation.id == report_data.conversation_id,
                Conversation.user_id == current_user.id,
            )
            .first()
        )
        if conversation is None:
            raise HTTPException(status_code=404, detail="Conversation not found.")

    message = None
    if report_data.message_id is not None:
        message = (
            db.query(ConversationMessage)
            .join(Conversation, Conversation.id == ConversationMessage.conversation_id)
            .filter(
                ConversationMessage.id == report_data.message_id,
                Conversation.user_id == current_user.id,
            )
            .first()
        )
        if message is None:
            raise HTTPException(status_code=404, detail="Message not found.")

        if conversation is not None and message.conversation_id != conversation.id:
            raise HTTPException(
                status_code=422,
                detail="The message does not belong to the supplied conversation.",
            )
        if conversation is None:
            conversation = db.query(Conversation).filter(
                Conversation.id == message.conversation_id,
                Conversation.user_id == current_user.id,
            ).first()
            if conversation is None:
                raise HTTPException(status_code=404, detail="Conversation not found.")

    return (
        report_data.facility_id,
        conversation.id if conversation is not None else None,
        message.id if message is not None else None,
    )


@router.post(
    "/",
    response_model=UserReportResponse,
    status_code=status.HTTP_201_CREATED,
)
def submit_report(
    report_data: ReportCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    facility_id, conversation_id, message_id = validate_report_references(
        report_data,
        current_user,
        db,
    )
    new_report = UserReport(
        user_id=current_user.id,
        facility_id=facility_id,
        conversation_id=conversation_id,
        message_id=message_id,
        question=report_data.question,
        ai_response=report_data.ai_response,
        report_type=report_data.report_type,
        description=report_data.description,
        status="pending",
    )
    try:
        db.add(new_report)
        db.commit()
        db.refresh(new_report)
        return serialize_report(new_report)
    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to submit report.",
        ) from error


@router.get("/", response_model=UserReportListResponse)
def list_my_reports(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = (
        db.query(UserReport)
        .options(
            selectinload(UserReport.facility),
            selectinload(UserReport.conversation),
            selectinload(UserReport.message),
        )
        .filter(UserReport.user_id == current_user.id)
    )
    total = query.count()
    reports = (
        query.order_by(UserReport.created_at.desc(), UserReport.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return {
        "reports": [serialize_report(report) for report in reports],
        "total": total,
        "offset": offset,
        "limit": limit,
    }


@router.get("/{report_id}", response_model=UserReportResponse)
def get_my_report(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = (
        db.query(UserReport)
        .options(
            selectinload(UserReport.facility),
            selectinload(UserReport.conversation),
            selectinload(UserReport.message),
        )
        .filter(
            UserReport.id == report_id,
            UserReport.user_id == current_user.id,
        )
        .first()
    )
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found.")
    return serialize_report(report)


@router.delete("/{report_id}", response_model=UserReportDeleteResponse)
def delete_my_pending_report(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = db.query(UserReport).filter(
        UserReport.id == report_id,
        UserReport.user_id == current_user.id,
    ).first()
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found.")
    if report.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only pending reports can be deleted.",
        )

    try:
        db.delete(report)
        db.commit()
    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete report.",
        ) from error
    return {"message": "Report deleted successfully.", "report_id": report_id}
