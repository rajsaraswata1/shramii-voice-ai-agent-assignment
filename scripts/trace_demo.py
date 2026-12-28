"""Make one successful and one failed LangSmith trace.

python -m scripts.trace_demo success
python -m scripts.trace_demo failure     # simulated model timeout in strict mode
"""
import os
import sys

from langchain_core.runnables import RunnableLambda
from langchain_core.tracers.langchain import wait_for_all_tracers

from app import llm
from app.channel import ScriptedCall
from app.db import Store
from app.graph import run_call
from app.run import scripted_channels


def main(kind: str):
    if os.getenv("LANGSMITH_TRACING") != "true" or not os.getenv("LANGSMITH_API_KEY"):
        print("WARNING: tracing is off. Set LANGSMITH_TRACING=true and LANGSMITH_API_KEY; no trace will be saved.")
    db = Store()
    db.reset()
    script = scripted_channels()[9]
    channel = ScriptedCall(script["keys"], script["replies"])
    if kind == "failure":
        def timeout(_):
            raise TimeoutError("simulated model timeout (deliberate, for the failed trace)")
        llm.extractor = lambda: RunnableLambda(timeout, name="broken_extractor")
    try:
        out = run_call(db, 9, channel, strict=(kind == "failure"))
        print("Run succeeded:", out["decision"]["reason"])
    except TimeoutError as exc:
        print("Run failed as intended:", exc)
    finally:
        wait_for_all_tracers()


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("success", "failure"):
        sys.exit(__doc__)
    main(sys.argv[1])
