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
5. IF the user asks about the laws of ANY country other than Pakistan (e.g., Saudi Arabia, USA, UK), you MUST reply stating that you are an AI trained exclusively on Pakistani law and cannot answer questions about other jurisdictions.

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

    # Common Roman Urdu words — comprehensive list covering:
    # Pronouns & question words, verbs, family/social terms, legal terms, everyday words
    roman_urdu_markers = [
        # ── Question words & pronouns ──
        r"\bkya\b", r"\bkaise\b", r"\bkahan\b", r"\bkab\b", r"\bkiun\b", r"\bkyun\b",
        r"\bkaun\b", r"\bkitna\b", r"\bkitni\b", r"\bkitne\b",
        r"\bmujhe\b", r"\bmera\b", r"\bmere\b", r"\bmeri\b", r"\bhamara\b", r"\bhamari\b",
        r"\baap\b", r"\btumhara\b", r"\btumhari\b", r"\buska\b", r"\buski\b", r"\bunka\b",

        # ── Common verbs & auxiliary ──
        r"\bhai\b", r"\bhain\b", r"\btha\b", r"\bthi\b", r"\bho\b", r"\bhota\b", r"\bhoti\b",
        r"\bkar\b", r"\bkaro\b", r"\bkarein\b", r"\bkarna\b", r"\bkiya\b",
        r"\bchahiye\b", r"\bchahte\b", r"\bchahti\b",
        r"\bsakta\b", r"\bsakti\b", r"\bsakte\b",
        r"\bbatao\b", r"\bbatain\b", r"\bbataiye\b", r"\bbatayein\b",
        r"\bmilta\b", r"\bmilti\b", r"\bmilein\b", r"\bmila\b", r"\bmili\b",
        r"\blena\b", r"\bdena\b", r"\bjana\b", r"\bana\b", r"\brakhna\b",
        r"\blikhna\b", r"\blikhwana\b", r"\bpadhna\b",

        # ── Family & social terms ──
        r"\bbiwi\b", r"\bshohar\b", r"\bshauhar\b", r"\bwalid\b", r"\bwalida\b",
        r"\bbachche\b", r"\bbachchi\b", r"\bbeta\b", r"\bbeti\b",
        r"\bbhai\b", r"\bbehan\b", r"\bsasural\b", r"\bsusral\b",
        r"\bkhandan\b", r"\brishtedaar\b", r"\bpadosi\b",

        # ── Legal terms ──
        r"\btalaq\b", r"\bkhula\b", r"\bnikah\b", r"\bnikkah\b",
        r"\bjaidad\b", r"\bzameen\b", r"\bthana\b",
        r"\bmuqadma\b", r"\badalat\b", r"\bwaqeel\b", r"\bvakeel\b",
        r"\bqanoon\b", r"\bhaq\b", r"\bhuqooq\b",
        r"\bdarj\b", r"\bshikayat\b", r"\bmulzim\b", r"\bfaisla\b",
        r"\bdafa\b", r"\bmajroor\b",
        r"\bsaza\b", r"\brihai\b", r"\bzamanat\b", r"\bfir\b",
        r"\bwirasat\b", r"\bjaez\b", r"\bnajaez\b", r"\bijazat\b",
        r"\barz\b", r"\bghar\b", r"\bpaisa\b", r"\bpaise\b", r"\btankhwa\b",
        r"\bnafqa\b", r"\bnafqah\b", r"\bhaq mehr\b", r"\bmehar\b",
        r"\bwasiyat\b", r"\bqabza\b", r"\bkiraya\b", r"\bkirayedar\b",
        r"\bintiqal\b", r"\bregistry\b",
        r"\bchori\b", r"\bqatl\b", r"\bdhamki\b", r"\bdhoka\b",

        # ── Everyday filler & connectors ──
        r"\bkuch\b", r"\bbohat\b", r"\bbahut\b", r"\bzyada\b", r"\bkam\b",
        r"\babhi\b", r"\bphir\b", r"\bpehle\b", r"\bbaad\b",
        r"\blekin\b", r"\bmagar\b", r"\baur\b", r"\bya\b",
        r"\bsaath\b", r"\bwala\b", r"\bwali\b", r"\bwale\b",
        r"\bnahi\b", r"\bnhn\b", r"\bmat\b", r"\bbus\b",
        r"\bmadad\b", r"\bmashwara\b",
    ]
    text_lower = text.lower()
    matches = sum(1 for pattern in roman_urdu_markers if _re.search(pattern, text_lower))
    # Require 2+ matches to avoid false positives when a single Urdu legal
    # term (e.g. "khula", "talaq") appears in an otherwise English sentence.
    if matches >= 2:
        return "roman_urdu"

    return "english"


# ── Language-specific few-shot examples & instructions ───────────────────────

_ROMAN_URDU_INSTRUCTION = """\
LANGUAGE: The user wrote in Roman Urdu. Write your ENTIRE JSON response in simple Roman Urdu.
Use everyday words. If you don't know the Urdu word, use the English word instead.
Do NOT switch to English mid-response. Do NOT invent fake words.

ROMAN URDU RESPONSE EXAMPLE:
{
  "summary": "Pakistan Penal Code ke mutabiq, biwi ko maarna ya thappar maarna qanoonan jurm hai. Dafa 337-A ke tahat yeh 'hurt' ki category mein aata hai aur mulzim ko saza ho sakti hai. Aurat apne haq mein FIR darj karwa sakti hai aur court se Khula ya talaq bhi le sakti hai.",
  "docs": ["ppc.pdf"],
  "lawyer": "Criminal / Family Lawyer",
  "court": "Family Court / Sessions Court",
  "steps": ["Sabse pehle apne nazdeeki thane mein jaa kar FIR darj karwayein aur medical certificate saath le jayein.", "Family Lawyer se mil kar court mein protection order ki darkhwast dein.", "Agar talaq chahti hain to Family Court mein Khula ki darkhwast file karein."]
}"""

_URDU_SCRIPT_INSTRUCTION = """\
LANGUAGE: The user wrote in Urdu. Write your ENTIRE JSON response in Urdu script (اردو).
Every value in the JSON must be in اردو. Do NOT switch to English in the middle of your response.

اردو جواب کی مثال:
{
  "summary": "پاکستان پینل کوڈ کے مطابق، بیوی کو مارنا یا تھپڑ مارنا قانوناً جرم ہے۔ دفعہ 337-A کے تحت یہ 'ہرٹ' کی کیٹگری میں آتا ہے اور ملزم کو سزا ہو سکتی ہے۔ عورت اپنے حق میں ایف آئی آر درج کروا سکتی ہے اور عدالت سے خلع یا طلاق بھی لے سکتی ہے۔",
  "docs": ["ppc.pdf"],
  "lawyer": "فوجداری / فیملی وکیل",
  "court": "فیملی کورٹ / سیشن کورٹ",
  "steps": ["سب سے پہلے اپنے نزدیکی تھانے میں جا کر ایف آئی آر درج کروائیں اور میڈیکل سرٹیفکیٹ ساتھ لے جائیں۔", "فیملی وکیل سے مل کر عدالت میں حفاظتی حکم کی درخواست دیں۔", "اگر طلاق چاہتی ہیں تو فیملی کورٹ میں خلع کی درخواست فائل کریں۔"]
}"""

_ENGLISH_INSTRUCTION = "LANGUAGE: Respond in English."


def build_prompt(
    query: str,
    retrieved_docs: list[dict[str, Any]],
    conversation_history: list[dict[str, str]] | None = None,
) -> tuple[str, str, str]:
    """Build the system + user prompt for the LLM.

    Args:
        query: The user's original legal question.
        retrieved_docs: List of dicts from HybridSearchEngine.search(),
            each containing 'text', 'metadata', 'score', 'source'.
        conversation_history: Optional list of previous messages in this session.
            Each dict has 'role' ('user'/'assistant') and 'content' (str).
            Used to give the LLM context for follow-up questions.

    Returns:
        A tuple of (system_prompt, user_prompt, detected_language).
        detected_language is one of: "english", "roman_urdu", "urdu_script".
    """
    # Detect language
    lang = _detect_language(query)
    if lang == "urdu_script":
        lang_instruction = _URDU_SCRIPT_INSTRUCTION
    elif lang == "roman_urdu":
        lang_instruction = _ROMAN_URDU_INSTRUCTION
    else:
        lang_instruction = _ENGLISH_INSTRUCTION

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

    # Build conversation history block (last 6 messages = 3 turns max)
    history_block = ""
    if conversation_history:
        recent = conversation_history[-6:]
        history_lines = []
        for msg in recent:
            role_label = "User" if msg["role"] == "user" else "Assistant"
            # For assistant messages, only include a brief summary (not the full JSON)
            content = msg["content"]
            if msg["role"] == "assistant" and len(content) > 200:
                content = content[:200] + "…"
            history_lines.append(f"{role_label}: {content}")
        history_block = (
            "CONVERSATION HISTORY (previous messages in this session):\n"
            + "\n".join(history_lines)
            + "\n\n---\n\n"
            "IMPORTANT: The user's current question may be a follow-up to the conversation above. "
            "Use the conversation context to understand what the user is referring to.\n\n"
        )

    user_prompt = (
        f"LEGAL DOCUMENTS:\n\n"
        f"{context_block}\n\n"
        f"---\n\n"
        f"{history_block}"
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

    return SYSTEM_PROMPT, user_prompt, lang

