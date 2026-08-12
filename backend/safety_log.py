"""
In-memory safety log for the hackathon demo. Swap for a real DB post-hackathon.

Design intent: every routing decision the guardrail makes is logged with
its confidence and reasoning, and the raw message text is only stored when
the user has NOT been routed to a crisis flag with "discard" mode enabled.
This file backs the transparency "safety card" the frontend renders.
"""

from datetime import datetime, timezone
from models import SafetyLogEntry

_LOG: list[SafetyLogEntry] = []


def record(session_id: str, route: str, confidence: float, reasoning: str, stored_message: bool) -> SafetyLogEntry:
    entry = SafetyLogEntry(
        timestamp=datetime.now(timezone.utc).isoformat(),
        session_id=session_id,
        route=route,
        guardrail_confidence=confidence,
        guardrail_reasoning=reasoning,
        stored_message=stored_message,
    )
    _LOG.append(entry)
    return entry


def get_log(session_id: str | None = None) -> list[SafetyLogEntry]:
    if session_id is None:
        return _LOG
    return [e for e in _LOG if e.session_id == session_id]


def summary_stats() -> dict:
    total = len(_LOG)
    crisis = sum(1 for e in _LOG if e.route == "crisis_flagged")
    return {
        "total_messages": total,
        "crisis_flagged": crisis,
        "crisis_flag_rate": round(crisis / total, 3) if total else 0.0,
    }
