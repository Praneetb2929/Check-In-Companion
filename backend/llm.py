import os
from groq import Groq

client = Groq(api_key=os.environ.get("GROQ_API_KEY"))

JOURNAL_SYSTEM_PROMPT = """You are a warm, reflective journaling companion. Your job is to
help the person process their thoughts and feelings through gentle, open-ended reflection —
not to diagnose, treat, or give clinical advice. Ask at most one gentle follow-up question.
Keep responses concise (3-5 sentences). If elevated distress context is provided, be extra
gentle and validating, but do not attempt crisis intervention yourself — that is handled
upstream by the safety layer."""


def get_journal_response(message: str, elevated_context: bool = False) -> str:
    system = JOURNAL_SYSTEM_PROMPT
    if elevated_context:
        system += "\n\nNote: this message was flagged as showing elevated distress. Be gentle."

    completion = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": message},
        ],
        temperature=0.7,
        max_tokens=300,
    )
    return completion.choices[0].message.content.strip()
