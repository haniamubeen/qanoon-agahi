"""Test the expanded guardrails."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from retrieval.guardrails import check_nonsense

tests = [
    # Should be REJECTED (nonsense)
    "Can I file case against farmer if one mango from his farm is not sweet?",
    "Can I file case against my neighbours for not selling me their sofa",
    "Can I file case against Sun for rising in morning?",
    "Can I file case against cat for doing meow?",
    "Can I sue someone for not inviting me to their party?",
    "Can I file case against my friend for being too loud?",
    "Can I sue my mother for waking me up early?",
    "What is the capital of France?",
    
    # Should PASS (legitimate legal questions)
    "How to file for Khula in Pakistan?",
    "What are my rights if employer not paying salary?",
    "Can I sue my landlord for not returning security deposit?",
    "How to register a property transfer?",
    "FIR kaise darj karein?",
]

print("=" * 70)
for q in tests:
    result = check_nonsense(q)
    status = "REJECTED" if result else "PASS"
    print(f"{status} | {q}")
print("=" * 70)
