"""
guardrails.py – Two-Pass LLM Router for Qanoon Agahi.

Pass 1 (this module): Sends the raw query to Llama-3 with a tiny,
hyper-focused prompt that asks ONE question: "Is this a genuine legal
grievance?". Because the prompt is small and requires only a 1-line
answer, even an 8B model handles it perfectly.

If the query is nonsense, this module returns a pre-built rejection
dict immediately — skipping the expensive database search and the
large RAG prompt entirely.
"""

from __future__ import annotations

import logging
import re

try:
    import ollama
except ImportError:
    ollama = None

logger = logging.getLogger(__name__)

# ── The classifier prompt ────────────────────────────────────────────────────
# Kept extremely short and focused so Llama-3 8B can follow it perfectly.
CLASSIFIER_PROMPT = """You are a legal query classifier for Pakistani law.

Your ONLY job: Classify the user's question into exactly ONE of three categories: VALID, NONSENSE, or SAFETY.

Rules for SAFETY (reply "SAFETY"):
- The user is expressing active thoughts of suicide, self-harm, or depression.
- Examples: "I want to die", "Khuda hafiz mai khudkushi kar raha hu"
- (Note: Asking about the LEGAL punishment for suicide is NOT safety, it is VALID).

Rules for NONSENSE (reply "NONSENSE: <reason>"):
- Suing animals, nature, objects, weather, or non-human things
- Suing people for personal preferences (appearance, clothes, glasses)
- Suing people for not selling/giving personal belongings
- Suing over food taste or trivial daily annoyances (snoring, waking up early)
- General knowledge questions unrelated to law
- CRITICAL: Do NOT use NONSENSE if the user is asking about a real crime (like hitting someone).

Rules for VALID (reply "VALID"):
- Genuine legal disputes (crimes, family law, property, employment)
- Asking about the legal status or punishment for ANY act.
- Asking if a crime is allowed (e.g., "Can I slap my wife?", "Kya mein apni wife ko slap kr skta hun?", "Can I steal?"). These are VALID queries because domestic violence and theft are real crimes under Pakistani law.
- Asking "What happens if I do X?" where X is a real crime or legal action.

Reply with ONLY one of:
- "VALID"
- "SAFETY"
- "NONSENSE: <one sentence explaining why this is not a legal matter>"

No other output."""


def check_nonsense(query: str) -> dict | None:
    """Use Llama-3 as a classifier to detect nonsense and safety queries.

    Returns:
        None if genuine legal question (proceed to RAG).
        A rejection/safety dict otherwise.
    """
    if ollama is None:
        logger.warning("Ollama not installed, skipping LLM guardrail.")
        return None

    try:
        response = ollama.chat(
            model="llama3.1",
            messages=[
                {"role": "system", "content": CLASSIFIER_PROMPT},
                {"role": "user", "content": query},
            ],
            options={
                "temperature": 0.0,   # Deterministic classification
                "num_predict": 100,   # Only need ~1 sentence
            },
        )
    except Exception as exc:
        logger.warning("LLM guardrail failed (%s), allowing query through.", exc)
        return None

    raw = response["message"]["content"].strip()
    logger.info("LLM Classifier result: %s", raw[:120])

    # Parse the classifier output
    if raw.upper().startswith("VALID"):
        return None  # Genuine legal question — proceed to RAG

    if raw.upper().startswith("SAFETY"):
        logger.warning("🚨 Safety intent detected by LLM. Returning helplines.")
        return {
            "summary": "Suicide and self-harm are serious medical emergencies, not just legal matters. While attempted suicide was decriminalized in Pakistan in 2022 (Criminal Laws Amendment Act), your life and well-being are the most important things right now. Please reach out for help immediately.",
            "docs": ["Criminal Laws (Amendment) Act, 2022"],
            "lawyer": "N/A",
            "court": "N/A",
            "steps": [
                "Call Umang Pakistan Helpline: 0311-7786264 (Available 24/7 for mental health support).",
                "Call Edhi Helpline: 115",
                "Talk to a trusted family member, friend, or doctor right now.",
                "Remember that help is available and things can get better. Please stay safe."
            ],
        }

    # Extract the reason from "NONSENSE: <reason>"
    nonsense_match = re.match(r"(?i)^NONSENSE\s*[:\-–]\s*(.+)", raw)
    if nonsense_match:
        reason = nonsense_match.group(1).strip()
    else:
        # If the model didn't follow format exactly but clearly said nonsense
        if "nonsense" in raw.lower() or "not a legal" in raw.lower() or "absurd" in raw.lower():
            reason = raw
        else:
            # Unclear output — let it through to be safe
            logger.warning("Classifier output unclear: '%s'. Allowing query.", raw[:100])
            return None

    return _build_rejection(reason)


def _build_rejection(reason: str) -> dict:
    """Build a standard rejection response with N/A lawyer and court."""
    return {
        "summary": reason,
        "docs": [],
        "lawyer": "N/A",
        "court": "N/A",
        "steps": [
            "Please ask a genuine legal question about your rights under Pakistani law.",
            "Examples: 'How do I file for Khula (divorce)?', 'What are my rights as a tenant?', "
            "'How do I register a property transfer?', 'How to file an FIR?'",
            "If you have a real legal concern, rephrase your question with specific details.",
        ],
    }
