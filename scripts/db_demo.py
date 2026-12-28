"""Run one full day, then show the required SQL query, a MongoDB document and the handoff query.

STORAGE=server python -m scripts.db_demo      (writes docs/db_demo.md and docs/sample_mongo_document.json)
"""
from bson import json_util

from app.channel import ScriptedCall
from app.config import ROOT
from app.db import Store
from app.graph import run_day
from app.run import scripted_channels


def main():
    db = Store()
    db.reset()
    scripts = scripted_channels()
    run_day(db, lambda v: ScriptedCall(scripts[v]["keys"], scripts[v]["replies"]))

    query = (ROOT / "sql" / "queries.sql").read_text()
    rows = db.run(query) if db.mode == "server" else db.schedule()
    table = ["| technician | slot | customer | status |", "|---|---|---|---|"]
    table += [f"| {r['technician']} | {r['slot']} | {r['customer']} | {r['status']} |" for r in rows]

    sample = db.mongo.extractions.find_one({"visit_id": 9})
    sample_json = json_util.dumps(sample, indent=2, ensure_ascii=False)
    (ROOT / "docs" / "sample_mongo_document.json").write_text(sample_json + "\n", encoding="utf-8")

    cases = db.cases_for_human()
    out = [f"# Database demo (STORAGE={db.mode})", "", "## SQL: tomorrow's schedule by technician", "",
           "```sql", query.strip(), "```", "", *table, "",
           "## MongoDB: one saved document (`extractions`)", "", "```json", sample_json, "```", "",
           "## MongoDB: cases sent to a human", "", "```js",
           "db.decisions.find({ needs_human: true }, { _id: 0 }).sort({ urgent: -1, visit_id: 1 })", "```", "",
           "| visit | customer | urgent | reason |", "|---|---|---|---|"]
    out += [f"| {c['visit_id']} | {c['customer']} | {c['urgent']} | {c['reason']} |" for c in cases]
    (ROOT / "docs" / "db_demo.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
