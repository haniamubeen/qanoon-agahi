"""
translator.py – Query Translation Router for Qanoon Agahi.

Translates any query (Roman Urdu, Urdu script, or English) into a
clean, search-optimized English query before it hits the vector database.

This solves the critical problem where Roman Urdu queries like
"Kya mein apni wife ko slap kr skta hun?" fail to match English
legal documents about "domestic violence" or "physical abuse".
"""

from __future__ import annotations

import logging
import re

try:
    import ollama
except ImportError:
    ollama = None

logger = logging.getLogger(__name__)

TRANSLATION_PROMPT = """You are a legal query translator for a Pakistani law search engine.

Your ONLY job: Convert the user's question into a clear, search-optimized English query.

Rules:
1. If the query is already in clear English, return it unchanged or add relevant legal search keywords.
2. If the query is in Roman Urdu or Urdu script, translate it to English.
3. PRESERVE USER INTENT & ROLE (Defense vs Offense / Recipient vs Initiator):
   - If user RECEIVED a notice, summons, complaint, inquiry, or allegation: translate to 'defense / response to legal notice received ...'
     - "received notice for posting fake social media" → "response to legal notice defense fake social media post defamation PECA"
     - "mujhe notice mila hai / notice aya hai" → "how to respond to legal notice defense reply Pakistan"
     - "mere khilaf FIR / police ne bulaya" → "FIR registered against me defense pre-arrest bail rights"
   - If user wants to INITIATE action:
     - "notice bhejna hai" → "how to draft and send legal notice pre-litigation"
     - "FIR darj karwani hai" → "register FIR First Information Report police station"

4. ACCURATE PAKISTANI LEGAL DOMAINS & EXAMPLES:

   EMPLOYMENT & LABOUR LAW:
   - "mazdoori k huqooq" / "مزدوری کے حقوق" / "mazdoor ke huqooq" → "Pakistan labour laws worker rights minimum wage working hours employment"
   - "tankhwa nahi mili" → "unpaid salary wages employment dispute Payment of Wages Act"
   - "naukri se nikala" → "wrongful termination employment dismissal Standing Orders"
   - "overtime / kaam k ghante" → "working hours overtime pay Factories Act"
   - NOTE: NEVER translate 'mazdoori' as domestic worker or maid. 'Mazdoori' means labor/worker rights.

   CYBERCRIME & SOCIAL MEDIA:
   - "social media act k mutabiq freedom" → "freedom of speech Article 19 social media PECA rights and restrictions"
   - "cyber crime" / "online harassment" → "online harassment PECA cybercrime FIA complaint"
   - "fake post / jhooti post notice" → "response to legal notice fake social media post defamation PECA"
   - "izzat ka nuqsan" / "badnami" → "defamation damage to reputation Defamation Ordinance"

   FAMILY LAW:
   - "khula" → "wife-initiated divorce Khula"
   - "talaq" → "divorce Talaq husband-initiated"
   - "nikah" → "marriage registration Nikah"
   - "haq mehr" / "mehar" → "dower amount Haq Mehr marriage"
   - "nafqa" / "nafqah" → "wife maintenance financial support nafaqah"
   - "iddat" → "waiting period Iddat after divorce"
   - "bachon ki custody" → "child custody guardianship rights"
   - "wirasat" / "jaidad ka hissa" → "inheritance succession share in property"
   - "wasiyat" → "will testament bequest"

   PROPERTY LAW:
   - "zameen ka jhagra" → "land dispute property ownership"
   - "qabza" → "illegal possession land grabbing encroachment"
   - "registry" / "intiqal" → "property transfer registration mutation"
   - "kiraya" / "kirayedar" → "tenant rights rent agreement eviction"

   CRIMINAL LAW:
   - "slap my wife" → "domestic violence physical abuse against spouse"
   - "FIR darj" → "register FIR First Information Report police station"
   - "zamanat" / "bail" → "bail surety bond release from custody"
   - "chori" → "theft robbery Pakistan Penal Code"
   - "qatl" → "murder homicide culpable PPC"
   - "dhamki" → "criminal threat intimidation"
   - "fraud" / "dhoka" → "cheating fraud criminal breach of trust"

   PROCEDURAL:
   - "muqadma" / "case" → "file lawsuit civil suit"
   - "adalat" → "court jurisdiction"
   - "waqeel" / "vakeel" → "lawyer advocate legal counsel"
   - "faisla" → "court judgment decree order"
   - "appeal" / "darkhwast" → "appeal petition revision"

5. Add relevant legal keywords that a search engine would match.
6. Do NOT include any section numbers (e.g., "Section 296"). Only translate the topic.
7. Keep it short — one line, no explanation.

Output ONLY the translated English query. Nothing else."""


# ── Spelling Normalization ───────────────────────────────────────────────────
# Common Roman Urdu spelling variations mapped to a canonical form.
# Applied BEFORE sending to the LLM so the translator sees consistent input.
_SPELLING_NORMALIZATIONS: list[tuple[str, str]] = [
    # Family law terms
    (r"\btalak\b", "talaq"),
    (r"\btalaaq\b", "talaq"),
    (r"\btalaak\b", "talaq"),
    (r"\bkhulaa\b", "khula"),
    (r"\bkhuula\b", "khula"),
    (r"\bnikkah\b", "nikah"),
    (r"\bnikka\b", "nikah"),
    (r"\bnafka\b", "nafqa"),
    (r"\bnafqah\b", "nafqa"),
    (r"\bmehar\b", "haq mehr"),
    (r"\bmehr\b", "haq mehr"),
    (r"\bwiraasat\b", "wirasat"),
    (r"\bvirasat\b", "wirasat"),
    (r"\bwasiat\b", "wasiyat"),
    # Property terms
    (r"\bzamiin\b", "zameen"),
    (r"\bjaydaad\b", "jaidad"),
    (r"\bjayeedad\b", "jaidad"),
    (r"\bqabzah\b", "qabza"),
    (r"\bkiraaya\b", "kiraya"),
    # Criminal terms
    (r"\bzamaanat\b", "zamanat"),
    (r"\bjamanat\b", "zamanat"),
    (r"\bbale\b", "bail"),
    # Employment / labor terms
    (r"\bmazduri\b", "mazdoori"),
    (r"\bmajdoori\b", "mazdoori"),
    (r"\bmajdoor\b", "mazdoor"),
    (r"\bmazdur\b", "mazdoor"),
    (r"\bhuqok\b", "huqooq"),
    (r"\bhukook\b", "huqooq"),
    (r"\bhukooq\b", "huqooq"),
    (r"\bhuquq\b", "huqooq"),
    # Notice & Cyber terms
    (r"\bnotis\b", "notice"),
    (r"\bnotce\b", "notice"),
    # Procedural terms
    (r"\bvakeel\b", "waqeel"),
    (r"\bwakeel\b", "waqeel"),
    (r"\bmuqaddma\b", "muqadma"),
    (r"\bmuqadama\b", "muqadma"),
    (r"\bfaisala\b", "faisla"),
]


def _normalize_spelling(query: str) -> str:
    """Normalize common Roman Urdu spelling variations to canonical forms."""
    normalized = query
    for pattern, replacement in _SPELLING_NORMALIZATIONS:
        normalized = re.sub(pattern, replacement, normalized, flags=re.IGNORECASE)
    return normalized


def translate_query(query: str) -> str:
    """Translate a query into search-optimized English.

    Args:
        query: The user's original query in any language.

    Returns:
        A clean English query optimized for vector search.
        Falls back to the original query if translation fails.
    """
    if ollama is None:
        logger.warning("Ollama not installed, skipping translation.")
        return query

    # Normalize spelling variations before sending to translator LLM
    normalized = _normalize_spelling(query)
    if normalized != query:
        logger.info("📝 Spelling normalized: '%s' → '%s'", query[:60], normalized[:60])

    try:
        from config import get_config
        _cfg = get_config()
        model_to_use = _cfg.LLM_MODEL
        num_ctx = _cfg.LLM_NUM_CTX
    except Exception:
        import os
        model_to_use = os.getenv("LLM_MODEL", "gemma4:e4b")
        num_ctx = int(os.getenv("LLM_NUM_CTX", "4096"))

    def _call_translator(target_model: str):
        kwargs = {
            "model": target_model,
            "messages": [
                {"role": "system", "content": TRANSLATION_PROMPT},
                {"role": "user", "content": normalized},
            ],
            "options": {
                "temperature": 0.0,
                "num_predict": 80,
                "num_ctx": num_ctx,
            },
        }
        if target_model.startswith(("gemma4", "qwen3")):
            kwargs["think"] = False
        return ollama.chat(**kwargs)

    try:
        response = _call_translator(model_to_use)
    except Exception as primary_exc:
        logger.warning("Primary translator model '%s' failed (%s), falling back to llama3.1.", model_to_use, primary_exc)
        try:
            response = _call_translator("llama3.1")
        except Exception as exc:
            logger.warning("Translation failed (%s), using original query.", exc)
            return query

    translated = response["message"]["content"].strip()

    # Remove any quotes the model might wrap around its output
    if translated.startswith('"') and translated.endswith('"'):
        translated = translated[1:-1]

    logger.info("🔄 Translation: '%s' → '%s'", query[:60], translated[:80])
    return translated
