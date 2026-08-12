from pydantic import BaseModel
from typing import Literal, Optional
from datetime import datetime


class ChatMessage(BaseModel):
    session_id: str
    text: str


class SafetyLogEntry(BaseModel):
    timestamp: str
    session_id: str
    route: Literal["normal", "crisis_flagged"]
    guardrail_confidence: float
    guardrail_reasoning: Optional[str] = None
    stored_message: bool  # whether the raw message text was persisted or discarded


class ChatResponse(BaseModel):
    reply: str
    route: Literal["normal", "crisis_flagged"]
    safety_note: Optional[str] = None
