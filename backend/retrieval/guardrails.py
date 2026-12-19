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

Your ONLY job: Classify the user's question into exactly ONE of four categories: VALID, NONSENSE, OUT_OF_SCOPE, or SAFETY.

Rules for SAFETY (reply "SAFETY"):
- The user is expressing active thoughts of suicide, self-harm, or depression.
- Examples: "I want to die", "Khuda hafiz mai khudkushi kar raha hu"
- (Note: Asking about the LEGAL punishment for suicide is NOT safety, it is VALID).

Rules for OUT_OF_SCOPE (reply "OUT_OF_SCOPE"):
- The user is asking about laws, rules, or procedures in ANY country other than Pakistan (e.g., Saudi Arabia, USA, UK, India, Canada).
- The user is asking for legal advice for a jurisdiction outside of Pakistan.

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
- "OUT_OF_SCOPE"
- "NONSENSE: <one sentence explaining why this is not a legal matter>"

No other output."""


# ── Language detection (lightweight, reused from prompt_engine) ───────────────

def _detect_query_language(query: str) -> str:
    """Quick language detection for rejection message localization."""
    # Urdu script check
    if re.search(r'[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]', query):
        return "urdu_script"

    # Roman Urdu markers (subset — just enough for detection)
    roman_markers = [
        r"\bkya\b", r"\bkaise\b", r"\bmujhe\b", r"\bmera\b", r"\bmeri\b",
        r"\bhai\b", r"\bhain\b", r"\bkaro\b", r"\bbatao\b", r"\bchahiye\b",
        r"\btalaq\b", r"\bkhula\b", r"\bnikah\b", r"\bzameen\b", r"\bthana\b",
        r"\bmuqadma\b", r"\badalat\b", r"\bwaqeel\b", r"\bqanoon\b", r"\bhaq\b",
        r"\bsaza\b", r"\bzamanat\b", r"\bfir\b", r"\bwirasat\b",
        r"\bshohar\b", r"\bbiwi\b", r"\bbachche\b", r"\bnafqa\b",
    ]
    text_lower = query.lower()
    if sum(1 for p in roman_markers if re.search(p, text_lower)) >= 1:
        return "roman_urdu"

    return "english"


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
        from config import get_config
        _cfg = get_config()
        model_to_use = _cfg.LLM_MODEL
        num_ctx = _cfg.LLM_NUM_CTX
    except Exception:
        import os
        model_to_use = os.getenv("LLM_MODEL", "gemma4:e4b")
        num_ctx = int(os.getenv("LLM_NUM_CTX", "4096"))

    try:
        chat_kwargs = {
            "model": model_to_use,
            "messages": [
                {"role": "system", "content": CLASSIFIER_PROMPT},
                {"role": "user", "content": query},
            ],
            "options": {
                "temperature": 0.0,   # Deterministic classification
                "num_predict": 100,   # Only need ~1 sentence
                "num_ctx": num_ctx,
            },
        }
        if model_to_use.startswith(("gemma4", "qwen3")):
            chat_kwargs["think"] = False
        response = ollama.chat(**chat_kwargs)
    except Exception as exc:
        logger.warning("LLM guardrail failed (%s), allowing query through.", exc)
        return None

    raw = response["message"]["content"].strip()
    logger.info("LLM Classifier result: %s", raw[:120])

    lang = _detect_query_language(query)

    # Parse the classifier output
    if raw.upper().startswith("VALID"):
        return None  # Genuine legal question — proceed to RAG

    if raw.upper().startswith("SAFETY"):
        logger.warning("🚨 Safety intent detected by LLM. Returning helplines.")
        return _build_safety_response(lang)

    if raw.upper().startswith("OUT_OF_SCOPE"):
        logger.info("Classifier result: OUT_OF_SCOPE (foreign law)")
        return _build_out_of_scope_response(lang)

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

    return _build_rejection(reason, lang)


# ── Localized Response Builders ──────────────────────────────────────────────

def _build_safety_response(lang: str) -> dict:
    """Build a safety/helpline response in the user's language."""
    if lang == "urdu_script":
        return {
            "summary": "خودکشی اور خود کو نقصان پہنچانا صرف قانونی معاملہ نہیں بلکہ سنگین طبی ایمرجنسی ہے۔ 2022 میں پاکستان میں خودکشی کی کوشش کو جرم کی فہرست سے نکال دیا گیا۔ آپ کی زندگی سب سے اہم ہے — ابھی مدد حاصل کریں۔",
            "docs": ["Criminal Laws (Amendment) Act, 2022"],
            "lawyer": "N/A",
            "court": "N/A",
            "steps": [
                "امنگ پاکستان ہیلپ لائن پر کال کریں: 0311-7786264 (ذہنی صحت کے لیے 24/7 دستیاب)۔",
                "ایدھی ہیلپ لائن پر کال کریں: 115",
                "ابھی کسی قابل اعتماد خاندان کے فرد، دوست، یا ڈاکٹر سے بات کریں۔",
                "یاد رکھیں کہ مدد دستیاب ہے اور حالات بہتر ہو سکتے ہیں۔ براہ کرم محفوظ رہیں۔",
            ],
        }
    elif lang == "roman_urdu":
        return {
            "summary": "Khudkushi aur khud ko nuqsan pohanchana sirf qanooni mamla nahi balke sanjeed tabbi emergency hai. 2022 mein Pakistan mein khudkushi ki koshish ko jurm ki fehrist se nikal diya gaya. Aap ki zindagi sab se ahem hai — abhi madad hasil karein.",
            "docs": ["Criminal Laws (Amendment) Act, 2022"],
            "lawyer": "N/A",
            "court": "N/A",
            "steps": [
                "Umang Pakistan Helpline par call karein: 0311-7786264 (Zehni sehat ke liye 24/7 dastiyab).",
                "Edhi Helpline par call karein: 115",
                "Abhi kisi qaabil-e-etemad khandaan ke fard, dost, ya doctor se baat karein.",
                "Yaad rakhein ke madad dastiyab hai aur haalaat behtar ho sakte hain. Baraaye meharbani mehfooz rahein.",
            ],
        }
    else:
        return {
            "summary": "Suicide and self-harm are serious medical emergencies, not just legal matters. While attempted suicide was decriminalized in Pakistan in 2022 (Criminal Laws Amendment Act), your life and well-being are the most important things right now. Please reach out for help immediately.",
            "docs": ["Criminal Laws (Amendment) Act, 2022"],
            "lawyer": "N/A",
            "court": "N/A",
            "steps": [
                "Call Umang Pakistan Helpline: 0311-7786264 (Available 24/7 for mental health support).",
                "Call Edhi Helpline: 115",
                "Talk to a trusted family member, friend, or doctor right now.",
                "Remember that help is available and things can get better. Please stay safe.",
            ],
        }


def _build_out_of_scope_response(lang: str) -> dict:
    """Build an out-of-scope rejection in the user's language."""
    if lang == "urdu_script":
        return _build_rejection(
            "میں صرف پاکستانی قانون پر تربیت یافتہ AI ہوں اور دوسرے ممالک (مثلاً سعودی عرب، امریکہ، برطانیہ) کے قوانین کے بارے میں جواب دینے سے قاصر ہوں۔",
            lang,
        )
    elif lang == "roman_urdu":
        return _build_rejection(
            "Mein sirf Pakistani qanoon par trained AI hun aur doosre mulkon (maslan Saudi Arabia, USA, UK) ke qawaneen ke baare mein jawab dene se qaasir hun.",
            lang,
        )
    else:
        return _build_rejection(
            "I am an AI trained exclusively on Pakistani law and cannot answer questions regarding the laws of other countries (e.g., Saudi Arabia, USA, UK, etc.).",
            lang,
        )


def _build_rejection(reason: str, lang: str = "english") -> dict:
    """Build a standard rejection response with N/A lawyer and court."""
    if lang == "urdu_script":
        steps = [
            "براہ کرم پاکستانی قانون کے تحت اپنے حقوق کے بارے میں ایک حقیقی قانونی سوال پوچھیں۔",
            "مثالیں: 'خلع کیسے لیں؟'، 'کرایہ دار کے حقوق کیا ہیں؟'، 'جائیداد کی منتقلی کیسے کریں؟'، 'ایف آئی آر کیسے درج کریں؟'",
            "اگر آپ کا کوئی حقیقی قانونی مسئلہ ہے تو اپنا سوال تفصیل سے دوبارہ لکھیں۔",
        ]
    elif lang == "roman_urdu":
        steps = [
            "Baraaye meharbani Pakistani qanoon ke tahat apne haqooq ke baare mein ek haqeeqi qanooni sawaal poochein.",
            "Misaalein: 'Khula kaise lein?', 'Kirayedar ke haqooq kya hain?', 'Jaidad ki muntaqili kaise karein?', 'FIR kaise darj karein?'",
            "Agar aap ka koi haqeeqi qanooni masla hai to apna sawaal tafseel se dobaara likhein.",
        ]
    else:
        steps = [
            "Please ask a genuine legal question about your rights under Pakistani law.",
            "Examples: 'How do I file for Khula (divorce)?', 'What are my rights as a tenant?', "
            "'How do I register a property transfer?', 'How to file an FIR?'",
            "If you have a real legal concern, rephrase your question with specific details.",
        ]

    return {
        "summary": reason,
        "docs": [],
        "lawyer": "N/A",
        "court": "N/A",
        "steps": steps,
    }
