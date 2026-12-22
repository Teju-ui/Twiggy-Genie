from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field


class AgentChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: str | None = None


class ToolTraceItem(BaseModel):
    tool_name: str
    arguments: dict[str, Any]
    ok: bool
    result: dict[str, Any] | None = None
    error: str | None = None
    duration_ms: int


class AgentChatResponse(BaseModel):
    conversation_id: str
    reply: str
    tool_trace: list[ToolTraceItem] = Field(default_factory=list)
    iterations: int
    pending_preview: dict[str, Any] | None = None
    latest_order: dict[str, Any] | None = None
    degraded: bool = False
    token_usage: dict[str, int] | None = None
    transcript: str | None = None


class ConversationSummary(BaseModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class MessageItem(BaseModel):
    id: str
    role: str
    content: str
    tool_calls: list[dict[str, Any]] | dict[str, Any] | None = None
    tool_results: list[dict[str, Any]] | dict[str, Any] | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ConversationDetailResponse(BaseModel):
    id: str
    title: str
    messages: list[MessageItem]
