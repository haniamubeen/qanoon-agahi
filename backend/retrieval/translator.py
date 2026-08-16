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
1. If the query is already in clear English, return it unchanged.
2. If the query is in Roman Urdu or Urdu script, translate it to English.
3. Expand informal language into proper legal terms. Examples:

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

   EMPLOYMENT & CIVIL:
   - "tankhwa nahi mili" → "unpaid salary wages employment dispute"
   - "naukri se nikala" → "wrongful termination employment dismissal"
   - "consumer shikayat" → "consumer complaint defective product service"
   - "cyber crime" → "online harassment PECA cybercrime"
   - "izzat ka nuqsan" → "defamation damage to reputation"

   PROCEDURAL:
   - "muqadma" / "case" → "file lawsuit civil suit"
   - "adalat" → "court jurisdiction"
   - "waqeel" / "vakeel" → "lawyer advocate legal counsel"
   - "faisla" → "court judgment decree order"
   - "appeal" / "darkhwast" → "appeal petition revision"

4. Add relevant legal keywords that a search engine would match.
5. Do NOT include any section numbers (e.g., "Section 296"). Only translate the topic.
6. Keep it short — one line, no explanation.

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
        response = ollama.chat(
            model="llama3",
            messages=[
                {"role": "system", "content": TRANSLATION_PROMPT},
                {"role": "user", "content": normalized},
            ],
            options={
                "temperature": 0.0,
                "num_predict": 80,
            },
        )
    except Exception as exc:
        logger.warning("Translation failed (%s), using original query.", exc)
        return query

    translated = response["message"]["content"].strip()

    # Remove any quotes the model might wrap around its output
    if translated.startswith('"') and translated.endswith('"'):
        translated = translated[1:-1]

    logger.info("🔄 Translation: '%s' → '%s'", query[:60], translated[:80])
    return translated
