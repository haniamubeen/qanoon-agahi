"""Quick test of the regex-based field extraction."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from llm_service.inference import _extract_fields_regex

# Simulate Llama-3's broken JSON with unquoted steps
broken_json = '''{
"summary": "Property transfer requires a registered Sale Deed (Bay Nama) on stamp paper.",
"docs": [ "Transfer of Property Act, 1882", "Central Laws Ordinance" ],
"lawyer": "Property Lawyer",
"court": "Civil Court",
"steps": [ 1. Obtain a Sale Deed on stamp paper from Sub-Registrar, 2. Get biometric verification of both parties, 3. Pay stamp duty and CVT, 4. Apply for mutation in revenue records, 5. Get NOC from relevant authority ]
}'''

result = _extract_fields_regex(broken_json)
print("=== EXTRACTED FIELDS ===")
for key, val in result.items():
    print(f"  {key}: {val}")
print(f"\n  Total steps extracted: {len(result.get('steps', []))}")
