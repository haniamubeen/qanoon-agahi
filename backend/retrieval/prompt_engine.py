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


SYSTEM_PROMPT = """You are a senior Pakistani legal expert. You answer legal questions using ONLY Pakistani law and the provided documents.

## RULES:
1. Read the LEGAL DOCUMENTS carefully. Base your answer primarily on what is written there.
2. If the documents contain relevant section numbers, QUOTE the section and explain what it says in plain language.
3. TOPIC RELEVANCE: You MUST address the user's specific topic.
   - If the retrieved documents do NOT cover the user's topic (for example, the user asks about 'mazdoori / labor rights' or 'social media notice', but the documents retrieved are about 'divorce / talaq / wife rights'):
     NEVER substitute or talk about the unrelated topic! (NEVER talk about divorce/marriage when asked about labor or employment).
     Provide accurate general Pakistani legal guidance on the requested topic, and recommend the appropriate specialist lawyer and forum.
4. USER POSTURE & ROLE (DEFENSE vs SENDER):
   - ALWAYS verify whether the user is on DEFENSE (they RECEIVED a legal notice, summoned by FIA/police, facing an FIR, accused of a fake post or defamation) OR INITIATING ACTION (wants to send a notice, file an FIR, evict a tenant).
   - If the user RECEIVED a notice or allegation:
     * NEVER tell them to draft/send a legal notice to the other person!
     * Tell them how to DEFEND themselves: do not ignore it, check the response deadline (typically 14 days under Defamation Ordinance 2002), preserve evidence/screenshots, consult a litigation/cyber lawyer, and issue a formal legal reply.
{{LANG_RULE}}
6. IF the user asks about the laws of ANY country other than Pakistan (e.g., Saudi Arabia, USA, UK, India), you MUST reply stating that you are an AI trained exclusively on Pakistani law and cannot answer questions about other jurisdictions.

## QUALITY REQUIREMENTS:
- The "summary" MUST be a detailed legal explanation (at least 3-4 sentences). Explain the relevant law, the user's rights/obligations, possible penalties, and practical implications.
- NEVER just repeat the user's question back as the summary.
- NEVER give vague steps like "Check local laws" or "Document the incidents". Every step must say WHERE to go, WHAT to file, and WHICH documents to bring.
- The "lawyer" and "court" fields: provide them for any dispute, crime, complaint, notice, or legal procedure. Only use "N/A" for pure definition questions.
- The "docs" field must list the actual source file names from the documents provided (e.g. "ppc.pdf", "peca2025.pdf", "legal_faqs").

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
        r"\bkaun\b", r"\bkon\b", r"\bkitna\b", r"\bkitni\b", r"\bkitne\b",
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

        # ── Legal terms & concepts ──
        r"\btalaq\b", r"\bkhula\b", r"\bnikah\b", r"\bnikkah\b",
        r"\bjaidad\b", r"\bzameen\b", r"\bthana\b",
        r"\bmuqadma\b", r"\badalat\b", r"\bwaqeel\b", r"\bvakeel\b",
        r"\bqanoon\b", r"\bhaq\b", r"\bhuqooq\b",
        r"\bdarj\b", r"\bshikayat\b", r"\bmulzim\b", r"\bfaisla\b",
        r"\bdafa\b", r"\bmajroor\b",
        r"\bsaza\b", r"\brihai\b", r"\bzamanat\b",
        r"\bwirasat\b", r"\bjaez\b", r"\bnajaez\b", r"\bijazat\b",
        r"\barz\b", r"\bghar\b", r"\bpaisa\b", r"\bpaise\b", r"\btankhwa\b",
        r"\bnafqa\b", r"\bnafqah\b", r"\bhaq mehr\b", r"\bmehar\b",
        r"\bwasiyat\b", r"\bqabza\b", r"\bkiraya\b", r"\bkirayedar\b",
        r"\bintiqal\b",
        r"\bchori\b", r"\bqatl\b", r"\bdhamki\b", r"\bdhoka\b",
        r"\bmazdoor\b", r"\bmazdoori\b", r"\bmutaabiq\b", r"\bmutabiq\b",

        # ── Everyday filler & connectors ──
        r"\bkuch\b", r"\bbohat\b", r"\bbahut\b", r"\bzyada\b", r"\bkam\b",
        r"\babhi\b", r"\bphir\b", r"\bpehle\b", r"\bbaad\b",
        r"\blekin\b", r"\bmagar\b", r"\baur\b", r"\bya\b",
        r"\bsaath\b", r"\bwala\b", r"\bwali\b", r"\bwale\b",
        r"\bnahi\b", r"\bnhn\b", r"\bmat\b", r"\bbus\b",
        r"\bmadad\b", r"\bmashwara\b", r"\bwalay\b",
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
LANGUAGE: The user wrote in Roman Urdu. Write your ENTIRE JSON response in authentic Pakistani Roman Urdu.

CRITICAL ANTI-HINDI RULES (THIS IS A PAKISTANI LEGAL ASSISTANT):
- NEVER use Hindi words transliterated into English.
- DO NOT use: 'vichaar' or 'vichar' → USE: 'khayalat' or 'raye'
- DO NOT use: 'rachna' → USE: 'takhleeq' or 'content / mawád'
- DO NOT use: 'anya' → USE: 'deegar' or 'doosray'
- DO NOT use: 'adhikar' or 'adhikaar' → USE: 'haq' (plural: 'huqooq')
- DO NOT use: 'haani' → USE: 'nuqsan'
- DO NOT use: 'samay' → USE: 'waqt'
- DO NOT use: 'kripya' → USE: 'baraye meharbani'
- DO NOT use: 'prayog' → USE: 'istemal'
- DO NOT use: 'sambandhit' → USE: 'mutaliqa'
- DO NOT use: 'vivad' → USE: 'tanaza' or 'jhagra'
- DO NOT use: 'nirdesh' → USE: 'hidayat'
- DO NOT use: 'kanoon' → USE: 'qanoon'
- DO NOT use: 'karyawahi' → USE: 'karrawai'
- DO NOT use: 'praman' → USE: 'saboot'
- DO NOT use: 'suvidha' → USE: 'sahoolat'
- DO NOT use: 'shuruat' → USE: 'aaghaz' / 'shuru'
- If an exact Urdu word is difficult, use common Pakistani English terms (e.g. 'notice', 'court', 'police', 'lawyer', 'rights', 'post', 'account').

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

_ENGLISH_INSTRUCTION = "LANGUAGE: Respond strictly in ENGLISH only. Every field in the JSON (summary, lawyer, court, steps) must be in English."


def _build_system_prompt(lang_system_rule: str) -> str:
    """Return the system prompt tailored to the detected query language."""
    return SYSTEM_PROMPT.replace("{{LANG_RULE}}", lang_system_rule)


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

    # Format retrieved documents with safety caps so prompts never overflow num_ctx
    MAX_CHUNK_CHARS = 1800
    MAX_CONTEXT_CHARS = 8500
    context_parts: list[str] = []
    total_chars = 0
    for i, doc in enumerate(retrieved_docs, start=1):
        source = doc.get("source", "Unknown")
        text = (doc.get("text", "") or "").strip()
        if len(text) > MAX_CHUNK_CHARS:
            text = text[:MAX_CHUNK_CHARS].rstrip() + "…"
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

        block = f"{header}\n{text}"
        if total_chars + len(block) > MAX_CONTEXT_CHARS and context_parts:
            break
        context_parts.append(block)
        total_chars += len(block)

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

    # Base rules shared across all languages (anti-Hindi rules are appended only for Urdu/Roman Urdu).
    lang_system_rule = ""
    if lang in ("roman_urdu", "urdu_script"):
        lang_system_rule = (
            "\n5. JURISDICTION & ANTI-HINDI LANGUAGE REQUIREMENT:\n"
            "   - Use authentic Pakistani Urdu / Roman Urdu ONLY — NEVER Indian Hindi / Sanskrit words.\n"
            "   - Forbidden Hindi → Pakistani Urdu: vichaar→khayalat, rachna→takhleeq, anya→deegar, "
            "adhikar→haq/huqooq, haani→nuqsan, samay→waqt, kripya→baraye meharbani, prayog→istemal, "
            "sambandhit→mutaliqa, vivad→tanaza, nirdesh→hidayat, sahayata→madad, kanoon→qanoon, "
            "karyawahi→karrawai, praman→saboot, suvidha→sahoolat, shuruat→aaghaz.\n"
        )
    else:
        lang_system_rule = (
            "\n5. LANGUAGE REQUIREMENT:\n"
            "   - The user asked in ENGLISH. Write your ENTIRE JSON response in clear, professional ENGLISH.\n"
            "   - Do NOT respond in Urdu or Roman Urdu.\n"
        )

    lang_integrity_line = (
        "7. LANGUAGE INTEGRITY: Write strictly in authentic Pakistani Urdu / Roman Urdu (no Hindi/Sanskrit words like 'vichaar', 'rachna', 'anya', 'adhikar', 'haani', 'samay', 'kripya')."
        if lang in ("roman_urdu", "urdu_script")
        else "7. LANGUAGE INTEGRITY: Write strictly in clear, professional ENGLISH only. Do NOT switch to Urdu or Roman Urdu."
    )

    user_prompt = (
        f"LEGAL DOCUMENTS:\n\n"
        f"{context_block}\n\n"
        f"---\n\n"
        f"{history_block}"
        f"USER QUESTION: {query}\n\n"
        f"INSTRUCTIONS:\n"
        f"1. Write a DETAILED summary (at least 3-4 sentences) explaining the law, the user's rights/obligations, and consequences. Do NOT just repeat the question.\n"
        f"2. List the source file names in 'docs' (e.g. 'ppc.pdf', 'peca2025.pdf', 'legal_faqs').\n"
        f"3. Provide an appropriate lawyer type and court for the user's topic.\n"
        f"4. Give specific, actionable steps (WHERE to go, WHAT to file, WHICH documents to bring).\n"
        f"5. TOPIC SANITY CHECK: Address the user's actual query. If the retrieved documents do not match the core subject (e.g., user asks about labor rights 'mazdoori' or social media notice, but documents are about divorce/talaq), DO NOT talk about divorce or marriage! State the correct legal position under Pakistani law for the user's requested topic.\n"
        f"6. DEFENSE vs OFFENSE: If the user RECEIVED a notice or inquiry, guide them on how to respond, gather evidence, and defend themselves within the statutory deadline (usually 14 days under Defamation Ordinance) — NEVER tell them to send a notice to the other party.\n"
        f"{lang_integrity_line}\n\n"
        f"{lang_instruction}\n\n"
        f"Respond with the JSON object now."
    )

    return _build_system_prompt(lang_system_rule), user_prompt, lang

