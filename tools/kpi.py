"""Print the pilot funnel from testing/metrics/events.jsonl (anonymous page loads)."""
import json
from pathlib import Path
f = Path(__file__).resolve().parents[1] / "testing/metrics/events.jsonl"
S = {}
for l in (f.read_text().splitlines() if f.exists() else []):
    d = json.loads(l); S.setdefault(d["sid"], set()).add(d["e"])
v = sum("visit" in x for x in S.values()); a = sum(bool(x & {"check_listing", "cmp"}) for x in S.values())
print(f"Visits (page loads): {v}\nChecked or compared: {a} ({a / v:.0%} of visits)" if v else "No events yet.")
for e in ("share", "req"): print(f"{e}: {sum(e in x for x in S.values())}")
