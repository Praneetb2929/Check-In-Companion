from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from models import ChatMessage, ChatResponse
import guardrail
import llm
import safety_log

app = FastAPI(title="Check-In Companion API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten before any real deployment
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
def chat(msg: ChatMessage):
    decision = guardrail.route_message(msg.text)
    risk_info = decision["risk_info"]

    if decision["route"] == "crisis_flagged":
        # Raw message text is NOT persisted for crisis-flagged messages —
        # only the routing metadata is logged, to minimize retained sensitive data.
        safety_log.record(
            session_id=msg.session_id,
            route="crisis_flagged",
            confidence=risk_info["confidence"],
            reasoning=risk_info["reasoning"],
            stored_message=False,
        )
        return ChatResponse(
            reply=decision["response"],
            route="crisis_flagged",
            safety_note="This message was routed to a fixed safety response. See your safety log for details.",
        )

    # Normal (or "elevated" but not crisis) route — passes to the journaling LLM
    elevated = risk_info["risk"] == "elevated"
    reply = llm.get_journal_response(msg.text, elevated_context=elevated)

    safety_log.record(
        session_id=msg.session_id,
        route="normal",
        confidence=risk_info["confidence"],
        reasoning=risk_info["reasoning"],
        stored_message=True,
    )
    return ChatResponse(reply=reply, route="normal")


@app.get("/safety-log/{session_id}")
def get_safety_log(session_id: str):
    return {
        "entries": safety_log.get_log(session_id),
        "stats": safety_log.summary_stats(),
    }
