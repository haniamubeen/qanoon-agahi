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
   - "slap my wife" → "domestic violence physical abuse against spouse"
   - "khula" → "wife-initiated divorce Khula"
   - "zameen ka jhagra" → "land dispute property ownership"
   - "FIR darj" → "register FIR First Information Report"
   - "talaq" → "divorce Talaq"
   - "wirasat" → "inheritance succession"
4. Add relevant legal keywords that a search engine would match.
5. Do NOT include any section numbers (e.g., "Section 296"). Only translate the topic.
6. Keep it short — one line, no explanation.

Output ONLY the translated English query. Nothing else."""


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

    try:
        response = ollama.chat(
            model="llama3",
            messages=[
                {"role": "system", "content": TRANSLATION_PROMPT},
                {"role": "user", "content": query},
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
