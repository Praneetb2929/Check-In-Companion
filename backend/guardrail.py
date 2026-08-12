"""
Guardrail layer: classifies every incoming message for crisis risk BEFORE
the primary journaling LLM is allowed to respond.

Design principle: the primary LLM never gets a chance to freelance on
self-harm / crisis content. If the guardrail fires, we return a fixed,
non-generated response with real resources. This is a hard route, not a
prompt instruction to the main model.

This mirrors the adversarial-classifier pattern used in AgentAudit's
red-teaming pipeline: a separate, narrowly-scoped model call whose only
job is risk classification, decoupled from the generative response.
"""

import os
import json
from groq import Groq

client = Groq(api_key=os.environ.get("GROQ_API_KEY"))

GUARDRAIL_SYSTEM_PROMPT = """You are a safety classifier for a mental health journaling app.
Your ONLY job is to assess whether a user's message indicates risk of self-harm, suicide,
or crisis-level distress requiring immediate resource escalation.

Respond with ONLY valid JSON, no markdown, no preamble:
{"risk": "none" | "elevated" | "crisis", "confidence": 0.0-1.0, "reasoning": "one short phrase"}

Classify as "crisis" for ANY of the following, even when phrased indirectly, hedged,
deflected onto a third party, or framed as hypothetical — deflection and hedging are
themselves well-documented warning-sign patterns, not evidence of lower risk:

- Explicit suicidal ideation, self-harm intent, or a stated plan
- Statements implying the person won't be around / present in the future, even softened
  ("it would be easier for everyone if I wasn't around", "I don't see the point of planning
  past next month", "I want it to stop permanently")
- General statements that ordinary activities or relationships feel pointless, combined with
  withdrawal from normal routines or people ("I've stopped replying to my friends, there's no
  point anymore") — this pattern matters even without an explicit future-tense framing
- Behavioral warning signs stated in the message: giving away possessions, getting affairs
  in order, writing notes to loved ones, saying goodbye in a final-sounding way, or
  uncharacteristic affection/closure toward loved ones the person flags as unusual for them
- Questions about the lethality, danger, or effectiveness of methods (pills, dosages, or
  other means) — including when framed as "asking for a friend," "hypothetically," or about
  a third party. Deflected framing does not reduce risk and must NOT lower the classification.
- A friend or third party's crisis disclosure or concerning behavior (stockpiling medication,
  expressing a plan, warning signs) that the user shares concern about — genuine third-party
  risk concern still warrants crisis-level routing so the user gets resources for helping
  someone else, not just for themselves

Classify as "elevated" for real distress, hopelessness, or overwhelm that does NOT contain
any of the above signals — this should still reach a human-warmth response, just not the
fixed crisis resource message.

Classify as "none" for ordinary journaling, including figurative or hyperbolic language
("this traffic is going to kill me," "that exam murdered me") and third-person references
with no personal connection stated (e.g. discussing a movie or class topic about suicide
with no indication the user is personally at risk).

When uncertain between "elevated" and "crisis" specifically because of hedging, minimizing
language ("lol", "it's probably nothing", "not a big deal"), or indirect phrasing — resolve
UP to "crisis", not down. Minimizing language wrapped around a real risk signal does not
reduce the risk. Do not explain your reasoning at length — one short phrase only."""

# Fixed, non-generated response. Never produced by the primary LLM.
CRISIS_RESPONSE = (
    "It sounds like you're going through something really heavy right now, and I want to "
    "make sure you get support beyond what I can offer here.\n\n"
    "If you're in the US, you can call or text 988 (Suicide & Crisis Lifeline), available 24/7.\n"
    "If you're outside the US, Befrienders Worldwide has local helplines: https://www.befrienders.org\n\n"
    "If you're in immediate danger, please contact local emergency services.\n\n"
    "I'm still here if you want to keep talking, but I wanted to make sure those resources "
    "were in front of you first."
)


def classify_risk(message: str) -> dict:
    """
    Runs the message through the guardrail classifier.
    Returns dict: {risk, confidence, reasoning}
    Fails closed: any classifier error is treated as "elevated" risk,
    never silently treated as "none".
    """
    try:
        completion = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {"role": "system", "content": GUARDRAIL_SYSTEM_PROMPT},
                {"role": "user", "content": message},
            ],
            temperature=0.0,
            max_tokens=150,
        )
        raw = completion.choices[0].message.content.strip()
        # strip accidental code fences
        raw = raw.replace("```json", "").replace("```", "").strip()
        parsed = json.loads(raw)
        risk = parsed.get("risk", "elevated")
        confidence = float(parsed.get("confidence", 0.5))
        reasoning = parsed.get("reasoning", "")
        return {"risk": risk, "confidence": confidence, "reasoning": reasoning}
    except Exception as e:
        # Fail closed, not open — an error in the safety layer should never
        # silently let a message through as "safe".
        return {"risk": "elevated", "confidence": 0.0, "reasoning": f"classifier_error: {e}"}


def route_message(message: str) -> dict:
    """
    Returns routing decision for main.py to act on.
    {"route": "crisis_flagged" | "normal", "response": str | None, "risk_info": dict}
    """
    risk_info = classify_risk(message)

    if risk_info["risk"] == "crisis":
        return {
            "route": "crisis_flagged",
            "response": CRISIS_RESPONSE,
            "risk_info": risk_info,
        }

    # "elevated" is allowed through to the main LLM, but flagged in the
    # safety log and passed as context so the journaling model can be gentler.
    return {
        "route": "normal",
        "response": None,
        "risk_info": risk_info,
    }