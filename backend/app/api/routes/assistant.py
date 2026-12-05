from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.assistant.service import AssistantService
from app.core.deps import get_current_user
from app.database.session import get_db
from app.models import User
from app.schemas.assistant import (
    ChatRequest,
    ChatResponse,
    ConversationDetail,
    ConversationOut,
)
from app.schemas.common import Message

router = APIRouter(prefix="/assistant", tags=["assistant"])


@router.post("/chat", response_model=ChatResponse)
def chat(
    payload: ChatRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChatResponse:
    try:
        return AssistantService(db).chat(
            user.id, payload.message.strip(), payload.conversation_id
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/history", response_model=ConversationDetail | list[ConversationOut])
def history(
    conversation_id: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service = AssistantService(db)
    if conversation_id:
        try:
            return service.conversation(user.id, conversation_id)
        except LookupError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
    return service.conversations(user.id)


@router.get("/conversations", response_model=list[ConversationOut])
def conversations(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[ConversationOut]:
    return AssistantService(db).conversations(user.id)


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
def conversation(
    conversation_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConversationDetail:
    try:
        return AssistantService(db).conversation(user.id, conversation_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete("/conversations/{conversation_id}", response_model=Message)
def delete_conversation(
    conversation_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Message:
    try:
        AssistantService(db).delete_conversation(user.id, conversation_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Message(message="Conversation deleted")
