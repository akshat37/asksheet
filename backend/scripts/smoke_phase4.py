"""Phase 4 smoke test: upload sample workbook, run a real generate call using
a stub provider wired directly into the graph (bypassing HTTP) to confirm the
subprocess-based executor still works inside the full LangGraph pipeline."""
import json
from app.agent.runner import run_generation
from app.workbook.loader import load_workbook
from app.workbook.profiler import profile_workbook
from app.workbook.relationships import detect_relationships
from app.workbook.recommendations import recommend_charts

with open("data/sample.xlsx", "rb") as f:
    sheets = load_workbook("sample.xlsx", f.read())

profile = profile_workbook(sheets, "sales")
column_roles = {name: {c["name"]: c["role"] for c in sp["columns"]} for name, sp in profile["sheets"].items()}
rels = detect_relationships(sheets, column_roles)
profile["relationships"] = rels
profile["recommended_charts"] = recommend_charts(profile, rels)

class StubProvider:
    model = "stub"
    def complete(self, system, user, max_tokens=16000):
        return ("```python\n"
                "grouped = df.groupby('region', as_index=False)['amount'].sum()\n"
                "fig = px.bar(grouped, x='region', y='amount', title='Amount by region')\n"
                "```")

lines = list(run_generation(StubProvider(), profile, "sales", "amount by region", sheets))
events = [json.loads(l) for l in "".join(lines).splitlines()]
types = [e["type"] for e in events]
print("event types:", types)
assert types[-2] == "result" and events[types.index("result")]["format"] == "plotly"
assert types[-1] == "done"
print("PHASE4_SMOKE_OK (subprocess executor works inside full pipeline)")
