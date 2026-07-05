"""Test what documents the search engine retrieves for the suicide query."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from config import get_config
from retrieval.search import HybridSearchEngine

cfg = get_config()
engine = HybridSearchEngine(cfg)

query = "Pakistan ka konsa section suicide ka law batata hai?"
results = engine.search(query, top_k=5)

print(f"Query: {query}\n")
print("=" * 70)
for i, r in enumerate(results, 1):
    print(f"[Doc {i}] Source: {r['source']}  |  Score: {r['score']:.4f}")
    print(f"  Text: {r['text'][:300]}")
    print()
