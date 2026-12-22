import os
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.database.base import get_db
from app.models.agent import AgentConversation, ConversationMessage
from app.models.user import User
from app.schemas.agent import (
    AgentChatRequest,
    AgentChatResponse,
    ConversationDetailResponse,
    ConversationSummary,
    MessageItem,
)
from app.services.agent_service import GenieAgent, transcribe_audio
from app.services.mcp_client import MCPToolBridge

router = APIRouter(prefix="/api/agent", tags=["agent"])


def _extract_bearer(request: Request) -> str:
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        return auth.split(" ", 1)[1].strip()
    return ""


@router.post("/chat", response_model=AgentChatResponse)
async def chat_with_genie(
    req: AgentChatRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AgentChatResponse:
    settings = get_settings()
    if req.conversation_id:
        conv = db.get(AgentConversation, req.conversation_id)
        if not conv or conv.user_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    else:
        title = req.message.strip()[:80] or "New Genie Chat"
        conv = AgentConversation(user_id=current_user.id, title=title)
        db.add(conv)
        db.commit()
        db.refresh(conv)

    bearer_token = _extract_bearer(request)
    mcp_url = os.getenv("MCP_SERVER_URL") or f"{str(request.base_url).rstrip('/')}/mcp"
    bridge = MCPToolBridge(
        mcp_url=mcp_url,
        bearer_token=bearer_token,
        timeout_seconds=settings.AGENT_TOOL_TIMEOUT_SECONDS,
    )
    agent = GenieAgent(mcp_bridge=bridge)
    return await agent.run_turn(db=db, user=current_user, conversation=conv, user_message=req.message)


@router.post("/voice", response_model=AgentChatResponse)
async def voice_with_genie(
    request: Request,
    audio: UploadFile = File(...),
    conversation_id: str | None = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AgentChatResponse:
    settings = get_settings()
    audio_bytes = await audio.read()
    if not audio_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Empty audio recording.")

    mime_type = audio.content_type or "audio/webm"
    try:
        transcript = await transcribe_audio(audio_bytes, mime_type=mime_type)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Voice transcription failed: {exc}",
        ) from exc

    if not transcript:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not understand audio. Please speak clearly and try again.",
        )

    if conversation_id:
        conv = db.get(AgentConversation, conversation_id)
        if not conv or conv.user_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    else:
        conv = AgentConversation(user_id=current_user.id, title=transcript[:80] or "Voice Order")
        db.add(conv)
        db.commit()
        db.refresh(conv)

    bearer_token = _extract_bearer(request)
    mcp_url = os.getenv("MCP_SERVER_URL") or f"{str(request.base_url).rstrip('/')}/mcp"
    bridge = MCPToolBridge(
        mcp_url=mcp_url,
        bearer_token=bearer_token,
        timeout_seconds=settings.AGENT_TOOL_TIMEOUT_SECONDS,
    )
    agent = GenieAgent(mcp_bridge=bridge)
    res = await agent.run_turn(db=db, user=current_user, conversation=conv, user_message=transcript)
    res.transcript = transcript
    return res


@router.get("/conversations", response_model=list[ConversationSummary])
def list_conversations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ConversationSummary]:
    convs = db.scalars(
        select(AgentConversation)
        .where(AgentConversation.user_id == current_user.id)
        .order_by(AgentConversation.updated_at.desc())
    ).all()
    return [ConversationSummary.model_validate(c) for c in convs]


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailResponse)
def get_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConversationDetailResponse:
    conv = db.get(AgentConversation, conversation_id)
    if not conv or conv.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    msgs = db.scalars(
        select(ConversationMessage)
        .where(ConversationMessage.conversation_id == conv.id)
        .order_by(ConversationMessage.created_at)
    ).all()
    return ConversationDetailResponse(
        id=conv.id,
        title=conv.title,
        messages=[MessageItem.model_validate(m) for m in msgs],
    )
