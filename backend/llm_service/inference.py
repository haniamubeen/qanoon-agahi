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
    summary: str = Field(default="No summary provided.", description="A brief, clear explanation of the legal answer.")
    docs: list[str] = Field(default_factory=list, description="Relevant legal references")
    lawyer: str = Field(default="General Lawyer", description="Type of lawyer to consult")
    court: str = Field(default="Relevant Court", description="Court or authority")
    steps: list[str] = Field(default_factory=list, description="Step-by-step guidance")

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
DEFAULT_MODEL = "llama3"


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


def generate_response(
    system_prompt: str,
    user_prompt: str,
    model: str = DEFAULT_MODEL,
) -> dict[str, Any]:
    """Send a prompt to the local Ollama instance and return structured JSON.

    Args:
        system_prompt: The system-level instructions.
        user_prompt: The user query + retrieved documents.
        model: Ollama model name (default: 'llama3').

    Returns:
        A validated dictionary with keys: docs, lawyer, court, steps.

    Raises:
        RuntimeError: If Ollama is not installed or not running.
    """
    if ollama is None:
        raise RuntimeError(
            "The 'ollama' package is not installed. "
            "Run: pip install ollama"
        )

    logger.info("🟢 Sending prompt to Ollama model '%s'…", model)

    try:
        response = ollama.chat(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            options={
                "temperature": 0.1,      # Low temperature for factual accuracy
                "num_predict": 4096,     # Increased for detailed Phase 6 responses
            },
        )
    except Exception as exc:
        raise RuntimeError(
            f"Failed to connect to Ollama. Is it running? Error: {exc}"
        ) from exc

    raw_content = response["message"]["content"]
    logger.info("🟢 Received response (%d chars). Parsing JSON…", len(raw_content))

    # Parse and validate
    try:
        parsed = _extract_json(raw_content)

        # If LLM used wrong keys, try to remap them to our expected schema
        expected_keys = {"summary", "docs", "lawyer", "court", "steps"}
        if not expected_keys.issubset(parsed.keys()):
            logger.warning("⚠️  LLM used unexpected keys: %s. Attempting remap...", list(parsed.keys()))
            remapped = _remap_keys(parsed)
            validated = LegalResponse(**remapped)
        else:
            validated = LegalResponse(**parsed)

        result = validated.model_dump()
        logger.info("🟢 Response validated successfully.")
        return result
    except (ValueError, ValidationError) as exc:
        logger.warning("⚠️  JSON validation failed: %s", exc)
        logger.warning("⚠️  Returning raw text as fallback.")
        return {
            "summary": raw_content[:500],
            "docs": [],
            "lawyer": "Please consult a qualified lawyer.",
            "court": "Relevant Court",
            "steps": [raw_content],
        }


def _remap_keys(parsed: dict) -> dict:
    """Attempt to remap unexpected LLM output keys to our expected schema.

    Llama-3 sometimes creates its own JSON structure instead of following
    the exact format. This function salvages what it can.
    """
    remapped: dict[str, Any] = {}

    # Try to find a summary-like field
    for key in ["summary", "answer", "response", "explanation", "detail", "details"]:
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
        for key in ["docs", "documents", "references", "laws", "sources"]:
            if key in parsed and isinstance(parsed[key], list):
                remapped["docs"] = parsed[key]
                break

    # Try to find lawyer
    if "lawyer" not in remapped:
        for key in ["lawyer", "lawyer_type", "advocate", "legal_expert"]:
            if key in parsed and isinstance(parsed[key], str):
                remapped["lawyer"] = parsed[key]
                break

    # Try to find court
    if "court" not in remapped:
        for key in ["court", "forum", "jurisdiction", "authority"]:
            if key in parsed and isinstance(parsed[key], str):
                remapped["court"] = parsed[key]
                break

    # Try to find steps
    if "steps" not in remapped:
        for key in ["steps", "procedure", "process", "guidance", "actions"]:
            if key in parsed and isinstance(parsed[key], list):
                remapped["steps"] = parsed[key]
                break

    return remapped
