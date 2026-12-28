"""Command line entry point.  python -m app.run day | call --visit 1"""
import argparse
import json

from app.channel import ConsoleCall, ScriptedCall
from app.config import ROOT
from app.db import Store
from app.graph import run_call, run_day


def scripted_channels() -> dict:
    data = json.loads((ROOT / "data" / "scenarios.json").read_text(encoding="utf-8"))
    return {s["visit_id"]: s for s in data["cases"] + data["others"]}


def print_schedule(db) -> None:
    print(f"\n{'TECHNICIAN':<10} {'SLOT':<6} {'CUSTOMER':<14} {'STATUS':<21} REASON")
    for r in db.schedule():
        print(f"{r['technician']:<10} {r['slot']:<6} {r['customer']:<14} {r['status']:<21} {r['reason']}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Repair-visit voice agent (text simulation, no real calls)")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("day", help="call all 10 mock customers and build tomorrow's schedule")
    call = sub.add_parser("call", help="you play one customer")
    call.add_argument("--visit", type=int, default=1, choices=range(1, 11))
    args = parser.parse_args()

    db = Store()
    db.reset()   # every demo starts from the same mock data

    if args.command == "call":
        out = run_call(db, args.visit, ConsoleCall())
        print("\nExtracted:", json.dumps(out.get("details"), ensure_ascii=False, indent=2))
        print("Decision:", json.dumps(out["decision"], indent=2))
        return

    scripts = scripted_channels()
    result = run_day(db, lambda v: ScriptedCall(scripts[v]["keys"], scripts[v]["replies"]))
    for r in result["results"]:
        flag = "URGENT" if r["urgent"] else "HUMAN " if r["needs_human"] else "auto  "
        print(f"visit {r['visit_id']:>2} {r['customer']:<13} {r['outcome']:<12} {flag} {r['reason']}")
    for w in result["waiting"]:
        print(f"waiting  {w['customer']:<13} {w['reason']}")
    print_schedule(db)
    print(f"\nCases for a human: {len(db.cases_for_human())}")


if __name__ == "__main__":
    main()
