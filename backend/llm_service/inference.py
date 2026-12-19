"""
inference.py – Local LLM inference via Ollama for the Qanoon Agahi pipeline.

Communicates with the locally running Ollama server (localhost:11434)
to generate structured legal responses using Llama-3.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any

try:
    import ollama
except ImportError:
    ollama = None

from pydantic import BaseModel, Field, ValidationError, field_validator

# ── Logging ──────────────────────────────────────────────────────────────────
logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format="\033[92m%(asctime)s\033[0m │ %(levelname)-8s │ %(message)s",
    datefmt="%H:%M:%S",
)

# ── Pydantic model for validating LLM output ────────────────────────────────
class LegalResponse(BaseModel):
    """Validates the structured JSON output from the LLM."""
    summary: str = Field(default="No summary provided.", description="A comprehensive legal explanation.")
    docs: list[str] = Field(default_factory=list, description="Relevant legal references")
    lawyer: str = Field(default="N/A", description="Type of lawyer to consult, or N/A if not needed")
    court: str = Field(default="N/A", description="Court or authority, or N/A if not needed")
    steps: list[str] = Field(default_factory=list, description="Step-by-step guidance")

    @field_validator("lawyer", "court", mode="before")
    @classmethod
    def normalize_optional_fields(cls, v):
        """Normalize empty, null, or placeholder values to 'N/A'."""
        if v is None:
            return "N/A"
        if isinstance(v, str):
            stripped = v.strip().lower()
            na_variants = {
                "n/a", "na", "none", "not applicable", "not required",
                "not needed", "null", "", "-", "--",
            }
            if stripped in na_variants:
                return "N/A"
        return v

    @field_validator("steps", mode="before")
    @classmethod
    def flatten_steps(cls, v):
        """Handle Llama-3 outputting steps as dicts like {"step": "...", "details": "..."}."""
        if not isinstance(v, list):
            return v
        result = []
        for item in v:
            if isinstance(item, str):
                result.append(item)
            elif isinstance(item, dict):
                # Extract the most meaningful string from the dict
                text = item.get("step") or item.get("description") or item.get("action") or ""
                details = item.get("details") or item.get("explanation") or ""
                if text and details:
                    result.append(f"{text} {details}")
                elif text:
                    result.append(text)
                else:
                    # Just join all string values
                    result.append(" ".join(str(val) for val in item.values() if isinstance(val, str)))
            else:
                result.append(str(item))
        return result

    @field_validator("docs", mode="before")
    @classmethod
    def flatten_docs(cls, v):
        """Handle Llama-3 outputting docs as dicts instead of strings."""
        if not isinstance(v, list):
            return v
        result = []
        for item in v:
            if isinstance(item, str):
                result.append(item)
            elif isinstance(item, dict):
                name = item.get("name") or item.get("title") or item.get("source") or ""
                result.append(name if name else str(item))
            else:
                result.append(str(item))
        return result


# ── Default model name ──────────────────────────────────────────────────────
try:
    from config import get_config as _get_config
    DEFAULT_MODEL = _get_config().LLM_MODEL
    _DEFAULT_NUM_CTX = _get_config().LLM_NUM_CTX
except Exception:
    import os as _os
    DEFAULT_MODEL = _os.getenv("LLM_MODEL", "gemma4:e4b")
    _DEFAULT_NUM_CTX = int(_os.getenv("LLM_NUM_CTX", "8192"))

# ── Anti-Hindi Pakistani Urdu Sanitizer ──────────────────────────────────────
_HINDI_TO_URDU_REPLACEMENTS: list[tuple[str, str]] = [
    (r"\bvichaaron\b", "khayalat"),
    (r"\bvicharon\b", "khayalat"),
    (r"\bvichaar\b", "khayalat"),
    (r"\bvichar\b", "khayal"),
    (r"\brachnaon\b", "takhleeqat"),
    (r"\brachna\b", "takhleeq"),
    (r"\banya\b", "deegar"),
    (r"\badhikaron\b", "huqooq"),
    (r"\badhikaaron\b", "huqooq"),
    (r"\badhikar\b", "haq"),
    (r"\badhikaar\b", "haq"),
    (r"\bhaani\b", "nuqsan"),
    (r"\bsamay\b", "waqt"),
    (r"\bkripya\b", "baraye meharbani"),
    (r"\bkripa\b", "meharbani"),
    (r"\bprayog\b", "istemal"),
    (r"\bsambandhit\b", "mutaliqa"),
    (r"\bvivad\b", "tanaza"),
    (r"\bnirdesh\b", "hidayat"),
    (r"\bsahayata\b", "madad"),
    (r"\bkanoon\b", "qanoon"),
    (r"\bkaryawahi\b", "karrawai"),
    (r"\bpraman\b", "saboot"),
    (r"\bsuvidha\b", "sahoolat"),
    (r"\bshuruat\b", "aaghaz"),
    (r"\barop\b", "ilzam"),
    (r"\bniyam\b", "qawaid"),
    (r"\bpatra\b", "khat"),
    (r"\bcharcha\b", "guftagu"),
    (r"\bprashasan\b", "intizamia"),
    (r"\bsuraksha\b", "hifazat"),
    (r"\braksha\b", "hifazat"),
    (r"\bjaankari\b", "maloomat"),
    (r"\bjankari\b", "maloomat"),
    (r"\bhaqon\b", "huqooq"),
    (r"وچاروں", "خیالات"),
    (r"وچار", "خیال"),
    (r"ادھیکاروں", "حقوق"),
    (r"ادھیکار", "حق"),
    (r"رچنا", "تخلیق"),
    (r"ہانی", "نقصان"),
    (r"سمے", "وقت"),
    (r"پریوگ", "استعمال"),
    (r"سمبندھت", "متعلقہ"),
    (r"نردیش", "ہدایت"),
    (r"پرمان", "ثبوت"),
    (r"سودھا", "سہولت"),
]


def _clean_text_hindi(text: str) -> str:
    """Replace Indian Hindi loanwords with authentic Pakistani Urdu words."""
    if not isinstance(text, str) or not text:
        return text

    cleaned = text
    for pattern, repl in _HINDI_TO_URDU_REPLACEMENTS:
        def _match_case(m: re.Match) -> str:
            original = m.group(0)
            if original.isupper():
                return repl.upper()
            elif original.istitle():
                return repl.title()
            return repl

        cleaned = re.sub(pattern, _match_case, cleaned, flags=re.IGNORECASE)
    return cleaned


def _sanitize_response_dict(res: dict[str, Any]) -> dict[str, Any]:
    """Sanitize all string fields in the response dict to guarantee Pakistani Urdu."""
    if not isinstance(res, dict):
        return res
    if "summary" in res and isinstance(res["summary"], str):
        res["summary"] = _clean_text_hindi(res["summary"])
    if "steps" in res and isinstance(res["steps"], list):
        res["steps"] = [_clean_text_hindi(s) if isinstance(s, str) else s for s in res["steps"]]
    if "lawyer" in res and isinstance(res["lawyer"], str):
        res["lawyer"] = _clean_text_hindi(res["lawyer"])
    if "court" in res and isinstance(res["court"], str):
        res["court"] = _clean_text_hindi(res["court"])
    return res



def _extract_json(raw_text: str) -> dict[str, Any]:
    """Try to extract a JSON object from the LLM's raw output.

    Uses a multi-strategy approach because Llama-3 8B frequently produces
    structurally broken JSON (unquoted strings, missing commas, etc).
    """
    # Strategy 1: Direct parse (handles perfectly valid JSON)
    try:
        return json.loads(raw_text)
    except json.JSONDecodeError:
        pass

    # Strategy 2: Extract from markdown code fences ```json ... ```
    fence_match = re.search(r"```(?:json)?\s*\n?(\{.*?\})\s*```", raw_text, re.DOTALL)
    if fence_match:
        try:
            return json.loads(fence_match.group(1))
        except json.JSONDecodeError:
            pass

    # Strategy 3: Brace-counting to find outermost { ... } then parse
    json_str = _extract_outermost_braces(raw_text)
    if json_str:
        try:
            return json.loads(json_str)
        except json.JSONDecodeError:
            pass

    # Strategy 4: Regex-based field extraction (handles broken JSON)
    # This is the nuclear option — extract each field individually
    logger.info("🔧 Falling back to regex-based field extraction...")
    return _extract_fields_regex(raw_text)


def _extract_outermost_braces(text: str) -> str | None:
    """Find the outermost {...} block using brace counting."""
    start_idx = text.find('{')
    if start_idx == -1:
        return None
    depth = 0
    for i in range(start_idx, len(text)):
        if text[i] == '{':
            depth += 1
        elif text[i] == '}':
            depth -= 1
            if depth == 0:
                return text[start_idx:i + 1]
    return None


def _extract_fields_regex(raw_text: str) -> dict[str, Any]:
    """Extract JSON fields individually using regex.

    This handles Llama-3's common failures:
    - Unquoted strings in arrays
    - Missing commas
    - Nested objects where strings are expected
    """
    result: dict[str, Any] = {}

    # Extract "summary": "..."
    summary_match = re.search(r'"summary"\s*:\s*"((?:[^"\\]|\\.)*)"', raw_text, re.DOTALL)
    if summary_match:
        result["summary"] = summary_match.group(1).replace('\\"', '"').replace('\\n', ' ')

    # Extract "lawyer": "..."
    lawyer_match = re.search(r'"lawyer"\s*:\s*"((?:[^"\\]|\\.)*)"', raw_text, re.DOTALL)
    if lawyer_match:
        result["lawyer"] = lawyer_match.group(1)

    # Extract "court": "..."
    court_match = re.search(r'"court"\s*:\s*"((?:[^"\\]|\\.)*)"', raw_text, re.DOTALL)
    if court_match:
        result["court"] = court_match.group(1)

    # Extract "docs": [...] — try quoted strings first, then handle unquoted
    docs_match = re.search(r'"docs"\s*:\s*\[(.*?)\]', raw_text, re.DOTALL)
    if docs_match:
        docs_content = docs_match.group(1).strip()
        quoted = re.findall(r'"((?:[^"\\]|\\.)*)"', docs_content)
        if quoted:
            result["docs"] = quoted
        elif docs_content:
            # Unquoted: split by comma
            result["docs"] = [d.strip().strip('"').strip("'") for d in docs_content.split(',') if d.strip()]

    # Extract "steps": [...] — the trickiest one
    # Find everything between "steps": [ and the final ]
    steps_match = re.search(r'"steps"\s*:\s*\[(.*)\]', raw_text, re.DOTALL)
    if steps_match:
        steps_content = steps_match.group(1).strip()

        # Try 1: Properly quoted strings
        quoted_steps = re.findall(r'"((?:[^"\\]|\\.)*)"', steps_content)
        if quoted_steps and len(quoted_steps) >= 2:
            result["steps"] = quoted_steps
        else:
            # Try 2: Numbered unquoted items like "1. blah, 2. blah"
            numbered = re.split(r',\s*(?=\d+[\.\)])', steps_content)
            if len(numbered) >= 2:
                result["steps"] = [s.strip().strip('"').strip("'") for s in numbered if s.strip()]
            elif steps_content:
                # Try 3: Just split by newlines or commas
                parts = [p.strip().strip('"').strip("'") for p in re.split(r'[,\n]', steps_content) if p.strip() and len(p.strip()) > 10]
                result["steps"] = parts if parts else [steps_content]

    if not result:
        raise ValueError(f"Could not extract any fields from LLM output: {raw_text[:300]}...")

    return result


def _is_low_quality(result: dict[str, Any], user_query: str) -> str | None:
    """Check if the LLM response is low quality and return a reason, or None if OK.

    Detects:
    - Summary that is too short (under 80 chars)
    - Summary that just echoes/paraphrases the user's question
    - Steps that are all vague filler
    """
    summary = result.get("summary", "")

    # Check 1: Summary too short
    if len(summary) < 80:
        return f"summary_too_short ({len(summary)} chars)"

    # Check 2: Summary echoes the query
    # Normalize both for comparison
    q_words = set(user_query.lower().split())
    s_words = set(summary.lower().split())
    if len(q_words) >= 4:
        overlap = len(q_words & s_words) / len(q_words)
        if overlap > 0.75 and len(summary) < 150:
            return f"summary_echoes_query (overlap={overlap:.0%})"

    # Check 3: Steps are all vague filler (English + Roman Urdu + Urdu script)
    vague_phrases = {
        # English
        "check local laws", "document the incidents", "consult a lawyer",
        "seek legal advice", "contact the authorities", "check the law",
        "review the relevant", "gather evidence", "check local regulations",
        # Roman Urdu
        "waqeel se milein", "vakeel se milein", "qanoon dekh lein",
        "madad le lein", "mashwara karein", "qanoon ka jaiza lein",
        "saboot ikattha karein", "thane mein jayein",
        # Urdu script
        "وکیل سے ملیں", "قانون دیکھ لیں", "مدد لے لیں",
        "مشورہ کریں", "قانون کا جائزہ لیں", "ثبوت اکٹھا کریں",
    }
    steps = result.get("steps", [])
    if steps:
        vague_count = sum(
            1 for step in steps
            if any(vp in step.lower() for vp in vague_phrases) and len(step) < 40
        )
        if vague_count >= len(steps) * 0.6 and len(steps) >= 2:
            return f"steps_too_vague ({vague_count}/{len(steps)} vague)"

    return None


def _extract_user_query(user_prompt: str) -> str:
    """Extract the original user question from the user prompt."""
    import re
    match = re.search(r"USER QUESTION:\s*(.+?)(?:\n|$)", user_prompt)
    return match.group(1).strip() if match else ""


def generate_response(
    system_prompt: str,
    user_prompt: str,
    model: str = DEFAULT_MODEL,
) -> dict[str, Any]:
    """Send a prompt to the local Ollama instance and return structured JSON.

    Includes a quality gate: if the first response is lazy (too short, echoes
    the query, or has only vague steps), it automatically retries once with
    a corrective follow-up prompt.

    Args:
        system_prompt: The system-level instructions.
        user_prompt: The user query + retrieved documents.
        model: Ollama model name (default: configured ``LLM_MODEL`` / 'gemma4:e4b').

    Returns:
        A validated dictionary with keys: summary, docs, lawyer, court, steps.

    Raises:
        RuntimeError: If Ollama is not installed or not running.
    """
    if ollama is None:
        raise RuntimeError(
            "The 'ollama' package is not installed. "
            "Run: pip install ollama"
        )

    user_query = _extract_user_query(user_prompt)
    max_attempts = 2

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    response_schema = LegalResponse.model_json_schema()

    for attempt in range(1, max_attempts + 1):
        logger.info("🟢 Sending prompt to Ollama model '%s' (attempt %d)…", model, attempt)

        try:
            chat_kwargs: dict[str, Any] = {
                "model": model,
                "messages": messages,
                "format": response_schema,
                "options": {
                    "temperature": 0.0,
                    "num_predict": 1536,
                    "num_ctx": _DEFAULT_NUM_CTX,
                },
            }
            if model.startswith(("gemma4", "qwen3")):
                chat_kwargs["think"] = False
            response = ollama.chat(**chat_kwargs)
        except Exception as exc:
            err_msg = str(exc)
            if "context length" in err_msg.lower():
                raise RuntimeError(f"Prompt exceeded Ollama context length ({_DEFAULT_NUM_CTX}): {err_msg}") from exc
            raise RuntimeError(
                f"Failed to connect to Ollama. Is it running? Error: {exc}"
            ) from exc

        raw_content = response["message"]["content"]
        logger.info("🟢 Received response (%d chars). Parsing JSON…", len(raw_content))

        # Parse and validate
        try:
            parsed = _extract_json(raw_content)

            expected_keys = {"summary", "docs", "lawyer", "court", "steps"}
            if not expected_keys.issubset(parsed.keys()):
                logger.warning("⚠️  LLM used unexpected keys: %s. Attempting remap...", list(parsed.keys()))
                remapped = _remap_keys(parsed)
                validated = LegalResponse(**remapped)
            else:
                validated = LegalResponse(**parsed)

            result = validated.model_dump()
            logger.info("🟢 Response validated successfully.")

            # Quality gate — only retry on first attempt
            if attempt < max_attempts:
                quality_issue = _is_low_quality(result, user_query)
                if quality_issue:
                    logger.warning("⚠️  Quality gate failed: %s. Retrying…", quality_issue)
                    # Add the bad response and a corrective prompt to the conversation
                    messages.append({"role": "assistant", "content": raw_content})
                    messages.append({"role": "user", "content": (
                        "Your response was too short or vague. Please try again with these fixes:\n"
                        "1. The 'summary' MUST be at least 3-4 detailed sentences explaining the law, rights, and consequences.\n"
                        "2. Do NOT repeat the user's question as the summary.\n"
                        "3. Each step must be specific (WHERE to go, WHAT to file, WHICH documents).\n"
                        "4. Provide a lawyer type and court if a dispute or procedure is involved.\n"
                        "Respond with the corrected JSON now."
                    )})
                    continue  # retry

            return _sanitize_response_dict(result)

        except (ValueError, ValidationError) as exc:
            logger.warning("⚠️  JSON validation failed: %s", exc)
            if attempt < max_attempts:
                messages.append({"role": "assistant", "content": raw_content})
                messages.append({"role": "user", "content": (
                    "Your response was not valid JSON. Please respond with ONLY a JSON object with these exact keys: "
                    "summary, docs, lawyer, court, steps. No markdown, no extra text."
                )})
                continue

            logger.warning("⚠️  Returning raw text as fallback.")
            return _sanitize_response_dict({
                "summary": raw_content[:500],
                "docs": [],
                "lawyer": "Please consult a qualified lawyer.",
                "court": "Relevant Court",
                "steps": [raw_content],
            })

    # Should never reach here, but just in case
    return {
        "summary": "An error occurred while generating the response.",
        "docs": [],
        "lawyer": "N/A",
        "court": "N/A",
        "steps": [],
    }


def _remap_keys(parsed: dict) -> dict:
    """Attempt to remap unexpected LLM output keys to our expected schema.

    Llama-3 sometimes creates its own JSON structure instead of following
    the exact format. This function salvages what it can.
    """
    remapped: dict[str, Any] = {}

    # Try to find a summary-like field
    for key in ["summary", "answer", "response", "explanation", "detail", "details", "question"]:
        if key in parsed:
            val = parsed[key]
            if isinstance(val, str):
                remapped["summary"] = val
                break
            elif isinstance(val, dict):
                # Nested object — flatten its values into a summary
                remapped["summary"] = " ".join(str(v) for v in val.values() if isinstance(v, str))
                # Also try to extract sub-keys from the nested object
                for sub_key, sub_val in val.items():
                    if sub_key not in remapped:
                        if sub_key in ["docs", "steps"] and isinstance(sub_val, list):
                            remapped[sub_key] = sub_val
                        elif sub_key in ["lawyer", "court"] and isinstance(sub_val, str):
                            remapped[sub_key] = sub_val
                break

    # Try to find docs
    if "docs" not in remapped:
        for key in ["docs", "documents", "references", "laws", "sources", "source_files", "relevant_documents", "relevant_docs", "legal_references"]:
            if key in parsed and isinstance(parsed[key], list):
                remapped["docs"] = parsed[key]
                break

    # Try to find lawyer
    if "lawyer" not in remapped:
        for key in ["lawyer", "lawyer_type", "advocate", "legal_expert", "recommended_lawyer", "type_of_lawyer", "lawyer_recommendation"]:
            if key in parsed and isinstance(parsed[key], str):
                remapped["lawyer"] = parsed[key]
                break

    # Try to find court
    if "court" not in remapped:
        for key in ["court", "forum", "jurisdiction", "authority", "recommended_court", "appropriate_court", "relevant_court"]:
            if key in parsed and isinstance(parsed[key], str):
                remapped["court"] = parsed[key]
                break

    # Try to find steps
    if "steps" not in remapped:
        for key in ["steps", "procedure", "process", "guidance", "actions", "actionable_steps", "next_steps", "recommendations", "action_steps"]:
            if key in parsed and isinstance(parsed[key], list):
                remapped["steps"] = parsed[key]
                break

    return remapped
