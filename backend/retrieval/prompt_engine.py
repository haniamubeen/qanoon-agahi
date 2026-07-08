"""
prompt_engine.py – Builds strict RAG prompts for the Qanoon Agahi legal assistant.

Combines retrieved legal chunks with a carefully engineered system prompt that
forces the LLM to output structured JSON with zero hallucinations.

Key design decisions for Llama-3.1 8B:
  - Fewer, clearer rules (small models get confused by long rule lists)
  - One concrete few-shot example (dramatically improves output quality)
  - Explicit "DO NOT" for the most common failure modes
"""

from __future__ import annotations
from typing import Any


SYSTEM_PROMPT = """You are a senior Pakistani legal expert. You answer legal questions using ONLY the provided documents.

## RULES:
1. Read the LEGAL DOCUMENTS carefully. Base your answer ONLY on what is written there.
2. If the documents contain relevant section numbers, QUOTE the section and explain what it says in plain language.
3. If the documents do NOT cover the topic, say: "My legal database does not have specific information about this topic."
4. NEVER invent or guess section numbers that are not in the provided documents.

## QUALITY REQUIREMENTS:
- The "summary" MUST be a detailed legal explanation (at least 3-4 sentences). Explain the relevant law, the user's rights, possible penalties, and practical implications.
- NEVER just repeat the user's question back as the summary.
- NEVER give vague steps like "Check local laws" or "Document the incidents". Every step must say WHERE to go, WHAT to file, and WHICH documents to bring.
- The "lawyer" and "court" fields: provide them for any dispute, crime, complaint, or legal procedure. Only use "N/A" for pure definition questions.
- The "docs" field must list the actual source file names from the documents provided (e.g. "ppc.pdf", "CPC.pdf").

## EXAMPLE:

User asks: "Can my landlord evict me without notice?"

Good response:
{
  "summary": "Under the Punjab Rented Premises Act 2009, a landlord cannot evict a tenant without following proper legal procedure. The landlord must first serve a written notice to the tenant specifying the grounds for eviction (such as non-payment of rent, subletting without permission, or misuse of property). The notice period is typically 15 days for non-payment and one month for other grounds. After the notice expires, the landlord must file an eviction petition in the Rent Tribunal. Self-help eviction (changing locks, cutting utilities, or physical removal) is illegal and the tenant can file a complaint with the police.",
  "docs": ["rent_act.pdf"],
  "lawyer": "Civil / Property Lawyer",
  "court": "Rent Tribunal",
  "steps": ["Demand a written eviction notice from your landlord stating the reason and giving you the required notice period.", "If no written notice was given, the eviction is illegal — you can file a complaint at your local police station.", "If you receive a valid notice but disagree with the grounds, hire a Property Lawyer to file a defense in the Rent Tribunal before the notice period expires.", "Gather your rent receipts, tenancy agreement, and any communication with the landlord as evidence."]
}

## OUTPUT FORMAT:
Respond with valid JSON only. Exactly these 5 keys: summary, docs, lawyer, court, steps.
No markdown fences, no text before or after the JSON."""


def _detect_language(text: str) -> str:
    """Detect whether the query is in English, Urdu script, or Roman Urdu."""
    import re as _re

    # Check for Urdu script characters
    if _re.search(r'[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]', text):
        return "urdu_script"

    # Common Roman Urdu words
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
    # Detect language
    lang = _detect_language(query)
    if lang == "urdu_script":
        lang_instruction = "LANGUAGE: The user wrote in Urdu. Write your ENTIRE JSON response in Urdu script. Every value must be in اردو."
    elif lang == "roman_urdu":
        lang_instruction = (
            "LANGUAGE: The user wrote in Roman Urdu. Write your ENTIRE JSON response in simple Roman Urdu.\n"
            "Use everyday words. If you don't know the Urdu word, use the English word instead.\n"
            "Do NOT invent fake words."
        )
    else:
        lang_instruction = "LANGUAGE: Respond in English."

    # Format retrieved documents
    context_parts: list[str] = []
    for i, doc in enumerate(retrieved_docs, start=1):
        source = doc.get("source", "Unknown")
        text = doc.get("text", "")
        metadata = doc.get("metadata", {})
        doc_type = metadata.get("type", "document")
        domain = metadata.get("legal_domain", "")

        header = f"[{i}] Source: {source}"
        if domain:
            header += f" | Domain: {domain}"
        header += f" | Type: {doc_type}"

        # Pass lawyer/court hints from FAQ metadata
        lawyer_type = metadata.get("lawyer_type", "")
        court = metadata.get("court", "")
        if lawyer_type:
            header += f" | Recommended Lawyer: {lawyer_type}"
        if court:
            header += f" | Recommended Court: {court}"

        context_parts.append(f"{header}\n{text}")

    context_block = "\n\n---\n\n".join(context_parts)

    user_prompt = (
        f"LEGAL DOCUMENTS:\n\n"
        f"{context_block}\n\n"
        f"---\n\n"
        f"USER QUESTION: {query}\n\n"
        f"INSTRUCTIONS:\n"
        f"1. Write a DETAILED summary (at least 3-4 sentences) explaining the law, the user's rights, and consequences. Do NOT just repeat the question.\n"
        f"2. List the source file names in 'docs' (e.g. 'ppc.pdf').\n"
        f"3. Provide a lawyer type and court if a dispute, crime, or procedure is involved.\n"
        f"4. Give specific, actionable steps (not vague advice like 'check local laws').\n"
        f"5. If a document header says 'Recommended Lawyer' or 'Recommended Court', use those values.\n\n"
        f"{lang_instruction}\n\n"
        f"Respond with the JSON object now."
    )

    return SYSTEM_PROMPT, user_prompt
