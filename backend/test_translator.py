"""Test the translation router with various Roman Urdu queries."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from retrieval.translator import translate_query
from config import get_config
from retrieval.search import HybridSearchEngine

cfg = get_config()
engine = HybridSearchEngine(cfg)

test_queries = [
    "Kya mein apni wife ko slap kr skta hun?",
    "Pakistan ka konsa section suicide ka law batata hai?",
    "FIR kaise darj karein?",
    "talaq ka tareeqa kya hai?",
    "How to register a property transfer?",
]

for q in test_queries:
    print("=" * 70)
    print(f"ORIGINAL:   {q}")
    translated = translate_query(q)
    print(f"TRANSLATED: {translated}")
    results = engine.search(translated, top_k=2)
    for i, r in enumerate(results, 1):
        src = r['metadata'].get('source', 'unknown')
        faq_id = r['metadata'].get('faq_id', '')
        print(f"  Doc {i}: {src} {faq_id} (score: {r['score']:.4f})")
    print()
