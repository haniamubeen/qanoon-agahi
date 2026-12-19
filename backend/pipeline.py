"""
pipeline.py – End-to-end RAG pipeline for the Qanoon Agahi legal assistant.

Orchestrates: Hybrid Search → Prompt Engineering → Local LLM → Structured Response.

Usage::

    python pipeline.py "How do I register an FIR?"
"""

from __future__ import annotations

import sys
from pathlib import Path

# ── Ensure backend root is importable ────────────────────────────────────────
_BACKEND_DIR = Path(__file__).resolve().parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from config import get_config
from retrieval.search import HybridSearchEngine
from retrieval.prompt_engine import build_prompt
from retrieval.guardrails import check_nonsense
from retrieval.translator import translate_query
from llm_service.inference import generate_response

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.json import JSON as RichJSON

console = Console()

# ── Brand colours ────────────────────────────────────────────────────────────
PISTACHIO = "#93C572"
SAGE = "#88B04B"
DARK_GREEN = "#3A5F0B"


def run_rag_pipeline(query: str, top_k: int = 5, conversation_history: list[dict] | None = None) -> dict:
    """Execute the full RAG pipeline for a legal query.

    Args:
        query: The user's legal question (English or Urdu).
        top_k: Number of documents to retrieve.
        conversation_history: Optional list of previous messages in this session
            for context-aware follow-up queries. Each dict has 'role' and 'content'.

    Returns:
        A dict with keys: summary, docs, lawyer, court, steps, language.
    """
    import gc

    # Step 0: Guardrail check — catch nonsense BEFORE loading anything
    console.print(f"\n[bold {PISTACHIO}]🛡️ Step 0:[/] Checking query validity…")
    rejection = check_nonsense(query)
    if rejection:
        console.print(f"  [bold red]⛔ Query rejected:[/] Not a valid legal matter.")
        return rejection

    cfg = get_config()

    # Step 1: Translate query to search-optimized English
    console.print(f"\n[bold {PISTACHIO}]🔄 Step 1:[/] Translating query for search…")
    search_query = translate_query(query)
    console.print(f"  [dim]Search query: {search_query}[/dim]")

    # Step 2: Retrieve relevant documents (using translated query)
    console.print(f"\n[bold {PISTACHIO}]🔍 Step 2:[/] Searching legal database…")
    engine = HybridSearchEngine(cfg)
    results = engine.search(search_query, top_k=top_k)
    
    console.print(f"  [dim]Found {len(results)} relevant documents.[/dim]")
    for i, r in enumerate(results, 1):
        console.print(f"  [dim]{i}. {r['source']} (score: {r['score']:.4f})[/dim]")

    # Step 3: Build the prompt (using ORIGINAL query so LLM responds in user's language)
    console.print(f"\n[bold {PISTACHIO}]📝 Step 3:[/] Building context prompt…")
    if conversation_history:
        console.print(f"  [dim]Including {len(conversation_history)} previous messages for context.[/dim]")
    system_prompt, user_prompt, detected_lang = build_prompt(query, results, conversation_history)
    console.print(f"  [dim]Detected language: {detected_lang}[/dim]")

    # ── FREE search engine RAM before Llama-3 runs ───────────────────────
    # On a 16GB machine, MiniLM + BM25 + ChromaDB consume ~4-5GB.
    # Ollama needs that RAM for Llama-3 or it swaps to disk and takes minutes.
    del engine
    del results
    gc.collect()
    console.print(f"  [dim]Search engine unloaded. RAM freed for LLM.[/dim]")

    # Step 4: Generate response from local LLM
    console.print(f"\n[bold {PISTACHIO}]🤖 Step 4:[/] Generating response from {cfg.LLM_MODEL}…")
    response = generate_response(system_prompt, user_prompt, model=cfg.LLM_MODEL)

    # Attach detected language so frontend can apply RTL styling
    response["language"] = detected_lang

    return response


def main() -> None:
    """CLI entry-point for testing the full pipeline."""
    if len(sys.argv) < 2:
        console.print(
            Panel(
                f"[bold {PISTACHIO}]⚖️  Qanoon Agahi — Legal RAG Pipeline[/]\n\n"
                f"Usage: python pipeline.py \"Your legal question here\"",
                border_style=SAGE,
            )
        )
        sys.exit(1)

    query = " ".join(sys.argv[1:])

    console.print(
        Panel(
            f"[bold {PISTACHIO}]⚖️  Qanoon Agahi — Legal RAG Pipeline[/]",
            border_style=SAGE,
        )
    )
    console.print(f"\n[bold white]Query:[/] {query}\n")

    response = run_rag_pipeline(query)

    # Pretty print the result
    console.print(f"\n[bold {PISTACHIO}]📋 Structured Legal Response:[/]")
    console.print()

    # Summary
    if response.get("summary"):
        console.print(f"  [bold {PISTACHIO}]📝 Summary:[/]")
        console.print(f"    {response['summary']}")
        console.print()

    # Docs
    if response.get("docs"):
        console.print(f"  [bold {PISTACHIO}]📄 Relevant Laws & Documents:[/]")
        for doc in response["docs"]:
            console.print(f"    • {doc}")
    
    console.print()
    
    # Lawyer
    lawyer = response.get('lawyer', 'N/A')
    if lawyer and lawyer != 'N/A':
        console.print(f"  [bold {PISTACHIO}]👨‍⚖️ Recommended Lawyer:[/] {lawyer}")
    
    # Court
    court = response.get('court', 'N/A')
    if court and court != 'N/A':
        console.print(f"  [bold {PISTACHIO}]🏛️  Relevant Court:[/] {court}")
    
    console.print()
    
    # Steps
    if response.get("steps"):
        console.print(f"  [bold {PISTACHIO}]📋 Steps to Take:[/]")
        for i, step in enumerate(response["steps"], 1):
            console.print(f"    {i}. {step}")

    console.print()
    console.print(
        Panel(
            f"[bold {PISTACHIO}]✅ Pipeline complete![/]",
            border_style="bright_green",
        )
    )


if __name__ == "__main__":
    main()
