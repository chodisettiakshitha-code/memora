import json
from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.config import settings
from app.database import get_db
from app.models import ChatMessage, User
from app.schemas import AssistantQueryRequest
from app.services.ai_assistant import answer_student_query


router = APIRouter(prefix="/api/assistant", tags=["AI Learning Assistant"])


@router.get("/history")
def get_chat_history(
    topic_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(ChatMessage).filter(ChatMessage.user_id == current_user.id)
    if topic_id:
        q = q.filter(ChatMessage.topic_id == topic_id)
    messages = q.order_by(ChatMessage.created_at.asc()).limit(60).all()

    result = []
    for m in messages:
        citations = []
        try:
            citations = json.loads(m.citations_json or "[]")
        except Exception:
            citations = []
        result.append({
            "id": m.id,
            "role": m.role,
            "topic_id": m.topic_id,
            "content": m.content,
            "citations": citations,
            "is_external_explanation": m.is_external_explanation,
            "created_at": m.created_at.isoformat(),
        })
    return {
        "llm_configured": settings.has_llm_key,
        "provider": "openai" if settings.OPENAI_API_KEY else ("gemini" if settings.GEMINI_API_KEY else "local_document_grounded"),
        "messages": result,
    }


@router.post("/query")
def query_assistant(
    payload: AssistantQueryRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return answer_student_query(
        db=db,
        user_id=current_user.id,
        message=payload.message.strip(),
        topic_id=payload.topic_id,
        action=payload.action,
    )


@router.delete("/history")
def clear_chat_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db.query(ChatMessage).filter(ChatMessage.user_id == current_user.id).delete()
    db.commit()
    return {"cleared": True}
