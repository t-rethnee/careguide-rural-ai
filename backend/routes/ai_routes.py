
from datetime import datetime, timezone

from fastapi import (
    APIRouter,
    HTTPException,
    Depends,
    UploadFile,
    File
)
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, selectinload

from assistant_facility_intent import (
    detect_facility_intent,
    split_question_segments,
)
from ai_service import generate_healthcare_response
from facility_search_service import search_facilities as search_facility_records
from voice_service import transcribe_audio, generate_speech

from database import get_db
from dependencies import get_current_user
from models import Conversation, ConversationMessage, User
from schemas import (
    ConversationDeleteResponse,
    ConversationDetail,
    ConversationListResponse,
    FacilitySearchResponse,
)


router = APIRouter(
    prefix="/api/assistant",
    tags=["Healthcare Assistant"]
)

FACILITY_SECTION_MARKER = "\u09b8\u09cd\u09ac\u09be\u09b8\u09cd\u09a5\u09cd\u09af\u0995\u09c7\u09a8\u09cd\u09a6\u09cd\u09b0\u09c7\u09b0 \u09a1\u09be\u099f\u09be\u09ac\u09c7\u09b8\u09ad\u09bf\u09a4\u09cd\u09a4\u09bf\u0995 \u09a4\u09a5\u09cd\u09af:"

_SERVICE_LABELS_BN = {
    "cardiology": "হৃদরোগ বিভাগ",
    "emergency": "জরুরি চিকিৎসা",
    "opd": "বহির্বিভাগে ডাক্তার দেখানো",
    "pharmacy": "ওষুধের সেবা",
    "pathology": "পরীক্ষা-নিরীক্ষা",
    "ambulance": "অ্যাম্বুলেন্স",
    "ophthalmology": "চক্ষু বিভাগ",
    "oncology": "ক্যানসার বিভাগ",
}


def _bangla_number(value: int) -> str:
    return str(value).translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯"))


def _facility_location(facility: FacilitySearchResponse) -> str:
    values = []
    for value in (facility.address, facility.area_name, facility.upazila, facility.district):
        if value:
            values.extend(part.strip() for part in value.replace(";", ",").replace("|", ",").split(","))
    unique_values = list(dict.fromkeys(value for value in values if value))
    return ", ".join(unique_values[:3])


# =====================================
# Request / Response Models
# =====================================

class ChatRequest(BaseModel):
    question: str = Field(
        min_length=2,
        max_length=2000
    )

    conversation_id: int | None = Field(default=None, gt=0)


class ChatResponse(BaseModel):
    answer: str
    conversation_id: int
    facilities: list[FacilitySearchResponse] = Field(default_factory=list)


class FAQResponse(BaseModel):
    answer: str
    sources: list[dict] = Field(default_factory=list)


class TranscriptResponse(BaseModel):
    transcript: str


class SpeechRequest(BaseModel):
    text: str = Field(
        min_length=1,
        max_length=5000
    )


def _format_facility_answer(
    facilities: list[FacilitySearchResponse],
    *,
    needs_location: bool = False,
    no_verified_service: bool = False,
    needs_service_clarification: bool = False,
) -> str:
    """Create text from database records only; no facility facts go to Gemini."""
    if needs_service_clarification:
        return FACILITY_SECTION_MARKER + "\n" + "\u0995\u09cb\u09a8 \u09b8\u09c7\u09ac\u09be\u099f\u09bf \u0996\u09c1\u0981\u099c\u099b\u09c7\u09a8\u2014\u09a1\u09be\u0995\u09cd\u09a4\u09be\u09b0 \u09a6\u09c7\u0996\u09be\u09a8\u09cb, \u0993\u09b7\u09c1\u09a7, \u09aa\u09b0\u09c0\u0995\u09cd\u09b7\u09be, \u0985\u09cd\u09af\u09be\u09ae\u09cd\u09ac\u09c1\u09b2\u09c7\u09a8\u09cd\u09b8, \u09a8\u09be\u0995\u09bf \u099c\u09b0\u09c1\u09b0\u09bf \u09b8\u09c7\u09ac\u09be?"

    if needs_location:
        return FACILITY_SECTION_MARKER + "\n" + "\u0995\u09cb\u09a8 \u098f\u09b2\u09be\u0995\u09be \u09ac\u09be \u0989\u09aa\u099c\u09c7\u09b2\u09be\u09b0 \u09b9\u09be\u09b8\u09aa\u09be\u09a4\u09be\u09b2/\u09b8\u09cd\u09ac\u09be\u09b8\u09cd\u09a5\u09cd\u09af\u0995\u09c7\u09a8\u09cd\u09a6\u09cd\u09b0 \u0996\u09c1\u0981\u099c\u099b\u09c7\u09a8? \u098f\u09b2\u09be\u0995\u09be\u09b0 \u09a8\u09be\u09ae \u09ac\u09b2\u09c1\u09a8\u0964"

    if not facilities:
        if no_verified_service:
            return FACILITY_SECTION_MARKER + "\n" + "দুঃখিত, এই সেবা বা বিভাগের কোনো যাচাই করা তথ্য এখন পাওয়া যায়নি।"
        return FACILITY_SECTION_MARKER + "\n" + "\u09a6\u09c1\u0983\u0996\u09bf\u09a4, \u09a1\u09be\u099f\u09be\u09ac\u09c7\u09b8\u09c7 \u09ae\u09c7\u09b2\u09c7 \u098f\u09ae\u09a8 \u0995\u09cb\u09a8\u09cb \u09b8\u09cd\u09ac\u09be\u09b8\u09cd\u09a5\u09cd\u09af\u0995\u09c7\u09a8\u09cd\u09a6\u09cd\u09b0 \u09aa\u09be\u0993\u09af\u09bc\u09be \u09af\u09be\u09af\u09bc\u09a8\u09bf\u0964"

    lines = [FACILITY_SECTION_MARKER, f"আপনার খোঁজ অনুযায়ী {_bangla_number(len(facilities))}টি হাসপাতাল বা স্বাস্থ্যকেন্দ্র পাওয়া গেছে।"]
    for facility in facilities:
        name = facility.name_bangla or facility.name
        lines.extend(("", name))
        address = _facility_location(facility)
        if address:
            lines.append(f"📍 ঠিকানা: {address}")
        if facility.contact_number:
            lines.append(f"📞 ফোন: {facility.contact_number}")
        if facility.matched_services:
            services = []
            for item in facility.matched_services:
                service_name = item.service_name.strip()
                label = _SERVICE_LABELS_BN.get(service_name.casefold())
                services.append(f"{label} ({service_name})" if label else service_name)
            lines.append(f"🏥 সেবার বিভাগ: {', '.join(services)}")
    lines.extend(("", "যাওয়ার আগে সেবাটি চালু আছে কি না নিশ্চিত হয়ে নিন।"))
    return "\n".join(lines)

def _merge_facility_results(
    groups: list[list[FacilitySearchResponse]],
) -> list[FacilitySearchResponse]:
    merged: dict[int, dict] = {}
    for group in groups:
        for facility in group:
            data = facility.model_dump()
            existing = merged.get(facility.id)
            if existing is None:
                merged[facility.id] = data
                continue
            services = {
                (item["service_name"], item["service_category"]): item
                for item in existing["matched_services"]
            }
            services.update({
                (item["service_name"], item["service_category"]): item
                for item in data["matched_services"]
            })
            existing["matched_services"] = list(services.values())
    return [FacilitySearchResponse(**data) for data in merged.values()]


def _history_without_facility_facts(
    history: list[dict[str, str]],
) -> list[dict[str, str]]:
    """Keep DB result text in saved history, but never feed it to Gemini."""
    filtered = []
    for message in history:
        content = message.get("content", "")
        if message.get("role") == "assistant" and FACILITY_SECTION_MARKER in content:
            content = content.split(FACILITY_SECTION_MARKER, 1)[0].rstrip()
            if not content:
                continue
        filtered.append({**message, "content": content})
    return filtered


def _generate_general_answer(
    question: str,
    history: list[dict[str, str]],
) -> str:
    try:
        if history:
            return generate_healthcare_response(
                question,
                conversation_history=history,
            )
        return generate_healthcare_response(question)
    except Exception as error:
        print("CHAT ERROR: response generation failed")
        raise HTTPException(
            status_code=502,
            detail="Unable to generate a response. Please try again later.",
        ) from error


# =====================================
# Text Chat Endpoint
# =====================================

@router.post("/faq", response_model=FAQResponse)
def answer_faq_question(
    data: ChatRequest,
    current_user: User = Depends(get_current_user),
):
    """Answer a suggested FAQ using the same approved-source RAG pipeline."""
    del current_user  # Authentication is required; FAQ turns are not saved as chat history.
    try:
        result = generate_healthcare_response(data.question, include_sources=True)
        return FAQResponse(**result)
    except Exception as error:
        print("FAQ ERROR: response generation failed")
        raise HTTPException(
            status_code=503,
            detail="Unable to retrieve a verified answer right now.",
        ) from error

@router.post("/chat", response_model=ChatResponse)
def chat_with_assistant(
    data: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conversation = None
    if data.conversation_id is not None:
        try:
            conversation = (
                db.query(Conversation)
                .options(selectinload(Conversation.messages))
                .filter(
                    Conversation.id == data.conversation_id,
                    Conversation.user_id == current_user.id,
                )
                .first()
            )
        except Exception as error:
            db.rollback()
            print("CHAT DATABASE ERROR: conversation lookup failed")
            raise HTTPException(
                status_code=503,
                detail="Conversation history is temporarily unavailable.",
            ) from error

        if conversation is None:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found.",
            )

    history = []
    if conversation is not None and conversation.messages:
        history = _history_without_facility_facts([
            {"role": message.role, "content": message.content}
            for message in conversation.messages[-10:]
        ])

    facility_results: list[FacilitySearchResponse] = []
    try:
        facility_intents = []
        general_questions = []
        for segment in split_question_segments(data.question):
            intent = detect_facility_intent(segment, db)
            if intent.is_facility_request:
                facility_intents.append(intent)
            else:
                general_questions.append(segment)

        if facility_intents:
            result_groups = []
            for intent in facility_intents:
                if intent.needs_location or intent.needs_service_clarification:
                    continue
                if intent.service_search_requested and not intent.service_was_recognized:
                    continue
                result_groups.append(
                    search_facility_records(
                        db,
                        location=intent.location,
                        service=intent.service,
                    )
                )
            facility_results = _merge_facility_results(result_groups)
            facility_answer = _format_facility_answer(
                facility_results,
                needs_location=any(item.needs_location for item in facility_intents),
                no_verified_service=any(
                    item.service_search_requested and not item.service_was_recognized
                    for item in facility_intents
                ),
                needs_service_clarification=any(
                    item.needs_service_clarification for item in facility_intents
                ),
            )

            # For clearly separated mixed questions, Gemini receives only the
            # general healthcare clauses; facility facts remain database-only.
            if general_questions:
                medical_answer = _generate_general_answer(
                    "\n".join(general_questions), history
                )
                answer = f"{medical_answer}\n\n{facility_answer}"
            else:
                answer = facility_answer
        else:
            answer = _generate_general_answer(data.question, history)
    except HTTPException:
        raise
    except Exception as error:
        db.rollback()
        print("CHAT ERROR: intent routing or response generation failed")
        raise HTTPException(
            status_code=503,
            detail="Unable to search facility information right now.",
        ) from error

    try:
        if conversation is None:
            title = next(
                (line.strip() for line in data.question.splitlines() if line.strip()),
                "New conversation",
            )
            if len(title) > 117:
                title = title[:117].rstrip() + "..."
            conversation = Conversation(
                user_id=current_user.id,
                title=title,
            )
            db.add(conversation)
            db.flush()
        else:
            conversation.updated_at = datetime.now(timezone.utc)

        db.add_all(
            [
                ConversationMessage(
                    conversation_id=conversation.id,
                    role="user",
                    content=data.question,
                ),
                ConversationMessage(
                    conversation_id=conversation.id,
                    role="assistant",
                    content=answer,
                ),
            ]
        )
        saved_conversation_id = conversation.id
        db.commit()
    except Exception as error:
        db.rollback()
        print("CHAT DATABASE ERROR: conversation save failed")
        raise HTTPException(
            status_code=503,
            detail="Unable to save this conversation. Please try again.",
        ) from error

    return {
        "answer": answer,
        "conversation_id": saved_conversation_id,
        "facilities": facility_results,
    }


@router.get("/conversations", response_model=ConversationListResponse)
def list_conversations(
    offset: int = 0,
    limit: int = 20,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if offset < 0 or limit < 1 or limit > 100:
        raise HTTPException(
            status_code=422,
            detail="offset must be non-negative and limit must be between 1 and 100.",
        )

    try:
        query = db.query(Conversation).filter(
            Conversation.user_id == current_user.id
        )
        total = query.count()
        conversations = (
            query.order_by(
                Conversation.updated_at.desc(),
                Conversation.id.desc(),
            )
            .offset(offset)
            .limit(limit)
            .all()
        )
        return {
            "conversations": conversations,
            "total": total,
            "offset": offset,
            "limit": limit,
        }
    except HTTPException:
        raise
    except Exception as error:
        print("CHAT DATABASE ERROR: conversation list failed")
        raise HTTPException(
            status_code=503,
            detail="Conversation history is temporarily unavailable.",
        ) from error


@router.get(
    "/conversations/{conversation_id}",
    response_model=ConversationDetail,
)
def get_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        conversation = (
            db.query(Conversation)
            .options(selectinload(Conversation.messages))
            .filter(
                Conversation.id == conversation_id,
                Conversation.user_id == current_user.id,
            )
            .first()
        )
    except Exception as error:
        print("CHAT DATABASE ERROR: conversation retrieval failed")
        raise HTTPException(
            status_code=503,
            detail="Conversation history is temporarily unavailable.",
        ) from error

    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return conversation


@router.delete(
    "/conversations/{conversation_id}",
    response_model=ConversationDeleteResponse,
)
def delete_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        conversation = (
            db.query(Conversation)
            .filter(
                Conversation.id == conversation_id,
                Conversation.user_id == current_user.id,
            )
            .first()
        )
        if conversation is None:
            raise HTTPException(status_code=404, detail="Conversation not found.")
        db.delete(conversation)
        db.commit()
    except HTTPException:
        raise
    except Exception as error:
        db.rollback()
        print("CHAT DATABASE ERROR: conversation deletion failed")
        raise HTTPException(
            status_code=503,
            detail="Unable to delete this conversation. Please try again.",
        ) from error

    return {
        "message": "Conversation deleted successfully.",
        "conversation_id": conversation_id,
    }


# =====================================
# Speech-to-Text Endpoint
# =====================================

@router.post(
    "/transcribe",
    response_model=TranscriptResponse
)
async def transcribe_voice(
    audio: UploadFile = File(...),
    current_user: User = Depends(get_current_user)
):
    try:
        audio_bytes = await audio.read()

        print("Audio filename:", audio.filename)
        print("Audio content type:", audio.content_type)
        print("Audio size:", len(audio_bytes), "bytes")

        if not audio_bytes:
            raise HTTPException(
                status_code=400,
                detail="Audio file is empty."
            )

        transcript = transcribe_audio(
            audio_bytes,
            audio.content_type or "audio/webm"
        )

        if not transcript or not transcript.strip():
            raise ValueError("No speech detected in the audio.")

        return {
            "transcript": transcript
        }

    except HTTPException:
        raise

    except ValueError as error:
        print("STT VALUE ERROR:", repr(error))

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:
        print("STT ERROR:", repr(error))

        raise HTTPException(
            status_code=502,
            detail="Unable to transcribe audio. Please try again."
        )

    finally:
        await audio.close()


# =====================================
# Text-to-Speech Endpoint
# =====================================

@router.post("/speech")
def generate_voice_response(
    data: SpeechRequest,
    current_user: User = Depends(get_current_user)
):
    try:
        audio_bytes, mime_type = generate_speech(
            data.text
        )

        return Response(
            content=audio_bytes,
            media_type=mime_type,
            headers={
                "Content-Disposition":
                    'inline; filename="careguide-response.wav"'
            }
        )

    except ValueError as error:
        print("TTS VALUE ERROR:", repr(error))

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:
        print("TTS ERROR:", repr(error))

        raise HTTPException(
            status_code=502,
            detail="Unable to generate speech. Please try again."
        )
