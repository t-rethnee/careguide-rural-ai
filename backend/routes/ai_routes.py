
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

from ai_service import generate_healthcare_response
from voice_service import transcribe_audio, generate_speech

from database import get_db
from dependencies import get_current_user
from models import Conversation, ConversationMessage, User
from schemas import (
    ConversationDeleteResponse,
    ConversationDetail,
    ConversationListResponse,
)


router = APIRouter(
    prefix="/api/assistant",
    tags=["Healthcare Assistant"]
)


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


class TranscriptResponse(BaseModel):
    transcript: str


class SpeechRequest(BaseModel):
    text: str = Field(
        min_length=1,
        max_length=5000
    )


# =====================================
# Text Chat Endpoint
# =====================================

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

    try:
        if conversation is not None and conversation.messages:
            history = [
                {"role": message.role, "content": message.content}
                for message in conversation.messages[-10:]
            ]
            answer = generate_healthcare_response(
                data.question,
                conversation_history=history,
            )
        else:
            answer = generate_healthcare_response(data.question)
    except Exception as error:
        print("CHAT ERROR: response generation failed")

        raise HTTPException(
            status_code=502,
            detail="Unable to generate a response. Please try again later."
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
