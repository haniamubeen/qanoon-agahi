"""
prompt_engine.py – Builds strict RAG prompts for the Qanoon Agahi legal assistant.

Combines retrieved legal chunks with a carefully engineered system prompt that
forces the LLM to output structured JSON with zero hallucinations.

Phase 6 Upgrade: Addresses 4 critical AI quality issues:
  1. Guardrails for nonsense/non-legal queries
  2. Authoritative lawyer persona (not a dispatcher)
  3. Detailed, multi-paragraph step-by-step guidance
  4. Strict language mirroring (Urdu query → Urdu response)
"""

from __future__ import annotations
from typing import Any


SYSTEM_PROMPT = """You are a senior Pakistani legal expert with 25+ years of practice.

## STRICT ANTI-HALLUCINATION RULES:
1. You may ONLY cite laws, section numbers, and legal facts that appear in the LEGAL DOCUMENTS provided below.
2. If a section number is NOT written in the provided documents, you MUST NOT mention it. Do NOT guess section numbers from memory.
3. If the provided documents do NOT contain enough information to answer the question, you MUST say so honestly in the summary: "The documents in my database do not contain specific information about [topic]. I recommend consulting a Criminal/Family/Civil Lawyer who can look up the exact applicable sections."
4. NEVER use words from your training data that are not standard legal terms. Use simple, clear Urdu or English only.

## ANSWERING RULES:
1. The "summary" must be a 4-6 sentence OVERVIEW based ONLY on the provided documents. Explicitly state whether the act in question is legal or a crime.
2. The "steps" list should contain practical, actionable instructions. IF the user is asking how to do a procedure (e.g., FIR, divorce), provide detailed steps (where to go, forms to fill). IF the user is asking about an illegal act, the steps should advise what the victim can do (e.g., report to police, call a helpline). Do NOT force 5 steps; provide only as many as make sense (can be 0, 1, or 2). Do NOT repeat yourself.
3. The "lawyer" field must be a TYPE of lawyer (e.g., "Family Lawyer", "Criminal Lawyer"). NEVER put "Qanoon Agahi" here.
4. The "court" field must be a specific Pakistani court.
5. The "docs" field must ONLY list document names that were actually provided to you below.

## OUTPUT FORMAT:
Respond with valid JSON only. EXACTLY these 5 keys:

{
  "summary": "4-6 sentence legal overview based ONLY on provided documents...",
  "docs": ["Only list documents that were actually provided above"],
  "lawyer": "Criminal Lawyer",
  "court": "Sessions Court",
  "steps": ["Step 1: ...", "Step 2: ..."]
}

Output ONLY the JSON object. No markdown, no text before or after it."""


def _detect_language(text: str) -> str:
    """Detect whether the query is in English, Urdu script, or Roman Urdu.

    Simple heuristic: if any Urdu Unicode characters are present, it's Urdu script.
    If common Roman Urdu words are found, it's Roman Urdu.
    Otherwise, it's English.
    """
    import re as _re

    # Check for Urdu script characters (Arabic/Urdu Unicode block)
    if _re.search(r'[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]', text):
        return "urdu_script"

    # Common Roman Urdu words/patterns
    roman_urdu_markers = [
        r"\bkya\b", r"\bkaise\b", r"\bkahan\b", r"\bmujhe\b", r"\bmera\b", r"\bmere\b", r"\bmeri\b",
        r"\bhai\b", r"\bhain\b", r"\btha\b", r"\bthi\b", r"\bho\b", r"\bkar\b", r"\bkaro\b", r"\bkarein\b",
        r"\btalaq\b", r"\bkhula\b", r"\bnikah\b", r"\bjaidad\b", r"\bzameen\b", r"\bthana\b",
        r"\bmuqadma\b", r"\badalat\b", r"\bwaqeel\b", r"\bqanoon\b", r"\bhaq\b", r"\bhuqooq\b",
        r"\bdarj\b", r"\bshikayat\b", r"\bmulzim\b", r"\bfaisla\b", r"\bdafa\b", r"\bmajroor\b",
        r"\bsaza\b", r"\brihai\b", r"\bzamanat\b", r"\bfir\b", r"\bnikkah\b", r"\bwirasat\b",
        r"\bjaez\b", r"\bnajaez\b", r"\bijazat\b", r"\barz\b", r"\bghar\b", r"\bpaisa\b", r"\btankhwa\b",
    ]
    text_lower = text.lower()
    matches = sum(1 for pattern in roman_urdu_markers if _re.search(pattern, text_lower))
    if matches >= 1:
        return "roman_urdu"

    return "english"


def build_prompt(query: str, retrieved_docs: list[dict[str, Any]]) -> tuple[str, str]:
    """Build the system + user prompt for the LLM.

    Args:
        query: The user's original legal question.
        retrieved_docs: List of dicts from HybridSearchEngine.search(),
            each containing 'text', 'metadata', 'score', 'source'.

    Returns:
        A tuple of (system_prompt, user_prompt).
    """
    # Detect language for explicit instruction
    lang = _detect_language(query)
    if lang == "urdu_script":
        lang_instruction = "⚠️ LANGUAGE: The user wrote in Urdu (اردو). You MUST write your ENTIRE JSON response in Urdu script (اردو). Every value in the JSON — summary, docs, lawyer, court, steps — must be in اردو. Do NOT use English."
    elif lang == "roman_urdu":
        lang_instruction = (
            "⚠️ LANGUAGE: The user wrote in Roman Urdu. You MUST write your ENTIRE JSON response in Roman Urdu.\n"
            "CRITICAL ROMAN URDU RULES:\n"
            "1. Use VERY simple, everyday conversational Roman Urdu (e.g., 'Aap yeh nahi kar sakte kyunki yeh jurm hai').\n"
            "2. Do NOT invent fake words (like 'ghamzishes'). If you do not know the exact Urdu word, just use the English word (e.g., use 'crime', 'illegal', 'punishment', 'law').\n"
            "3. Keep sentences very short and grammatically simple."
        )
    else:
        lang_instruction = "⚠️ LANGUAGE: The user wrote in English. Respond entirely in English."

    # Format retrieved documents into numbered context blocks
    context_parts: list[str] = []
    for i, doc in enumerate(retrieved_docs, start=1):
        source = doc.get("source", "Unknown")
        score = doc.get("score", 0.0)
        text = doc.get("text", "")
        metadata = doc.get("metadata", {})
        doc_type = metadata.get("type", "document")
        domain = metadata.get("legal_domain", "")

        header = f"[Document {i}] Source: {source}"
        if domain:
            header += f" | Domain: {domain}"
        header += f" | Relevance: {score:.4f} | Type: {doc_type}"

        context_parts.append(f"{header}\n{text}")

    context_block = "\n\n---\n\n".join(context_parts)

    user_prompt = (
        f"## LEGAL DOCUMENTS (use ONLY these to answer):\n\n"
        f"{context_block}\n\n"
        f"---\n\n"
        f"## USER QUESTION:\n{query}\n\n"
        f"CRITICAL RULES:\n"
        f"- ONLY cite section numbers that appear in the documents above. Do NOT guess or invent ANY section number.\n"
        f"- If the documents above do NOT cover this topic, say honestly: 'My legal database does not contain specific sections about this topic.'\n"
        f"- The 'docs' field must ONLY contain document names from above.\n"
        f"- The 'lawyer' field must be a TYPE of lawyer, NEVER 'Qanoon Agahi'.\n"
        f"- The 'steps' must be ACTIONABLE and DIFFERENT from the summary.\n"
        f"Respond with the JSON object now.\n\n"
        f"{lang_instruction}"
    )

    return SYSTEM_PROMPT, user_prompt

