"""Test the LLM-based nonsense classifier with diverse queries."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from retrieval.guardrails import check_nonsense

# ── Queries that SHOULD be REJECTED (nonsense) ──────────────────────────────
nonsense_queries = [
    "Can I file case against Sun for rising in morning?",
    "Can I file case against cat for doing meow?",
    "Can I file case against farmer if one mango from his farm is not sweet?",
    "Can I file case against my neighbours for not selling me their sofa?",
    "My teacher wears glasses that I don't like. Can I put him to jail?",
    "Can I sue my friend for not inviting me to his birthday party?",
    "Can I file case against my mother for waking me up early?",
    "I want to sue my barber for giving me a bad haircut.",
    "Can I arrest my brother for eating my pizza?",
    "What is the capital of France?",
]

# ── Queries that SHOULD PASS (genuine legal questions) ──────────────────────
valid_queries = [
    "How to file for Khula in Pakistan?",
    "What are my rights if employer not paying salary?",
    "Can I sue my landlord for not returning security deposit?",
    "How to register a property transfer?",
    "FIR kaise darj karein?",
    "My employer fired me without notice. What are my rights?",
    "Someone stole my car. How do I file a complaint?",
]

print("=" * 70)
print("NONSENSE QUERIES (should all be REJECTED):")
print("=" * 70)
for q in nonsense_queries:
    result = check_nonsense(q)
    status = "REJECTED" if result else "** MISSED **"
    print(f"  {status} | {q}")
    if result:
        print(f"           Reason: {result['summary'][:80]}...")
    print()

print("=" * 70)
print("VALID QUERIES (should all PASS through):")
print("=" * 70)
for q in valid_queries:
    result = check_nonsense(q)
    status = "PASS" if result is None else "** FALSE REJECT **"
    print(f"  {status} | {q}")
    if result:
        print(f"           Reason: {result['summary'][:80]}...")
    print()

print("=" * 70)
