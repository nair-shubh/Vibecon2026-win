"""Per-call Retell latency log (REQ-106), grouped by model. Usage: python tests/retell_latency.py"""
import asyncio
import statistics
import sys

sys.path.insert(0, "/app/backend")
from core import db  # noqa: E402


async def main():
    rows = await db.call_latency.find({}, {"_id": 0}).sort("at", 1).to_list(500)
    if not rows:
        print("No real calls logged yet.")
        return
    by_model = {}
    for r in rows:
        print(f"{r['at'][:19]}  {r['model']:<17} call={r['call_id']}  e2e p50={r['e2e_p50']} p90={r['e2e_p90']} ms  "
              f"llm p50={r['llm_p50']} ms  duration={round((r.get('duration_ms') or 0) / 1000)}s")
        if r["e2e_p50"] is not None:
            by_model.setdefault(r["model"], []).append(r["e2e_p50"])
    print()
    for model, vals in by_model.items():
        print(f"{model}: calls={len(vals)} median e2e p50={statistics.median(vals)} ms")
    if len(by_model) == 2 and all(len(v) >= 2 for v in by_model.values()):
        best = min(by_model, key=lambda m: statistics.median(by_model[m]))
        print(f"FASTER: {best}  -> set RETELL_MODEL={best} and restart the backend")
    else:
        print("Need at least 2 calls per model to pick the faster one.")


asyncio.run(main())
