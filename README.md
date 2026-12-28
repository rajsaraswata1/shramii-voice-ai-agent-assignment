# Repair-visit voice agent (text simulation)

Confirms tomorrow's 10 repair visits, collects details from customers who confirm or reschedule,
and builds the schedule for 3 technicians, filling freed slots from a 4-person waiting list.
All data is made up. **No real calls are made.**

## Quick start (no keys, no database servers)

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt                        # Python 3.11+ (built and tested on 3.13)
python -m app.run day                                  # all 10 calls and the final schedule
python -m app.run call --visit 1                       # you play the customer
python -m pytest -q                                    # tests
python -m scripts.run_cases                            # regenerates docs/test_results.md
```

## Browser demo

Start the app server (not VS Code's static Live Server) and open its local URL:

```bash
python -m app.web
# http://127.0.0.1:5500
```

The page calls the same mock LangGraph workflow used by `python -m app.run day`. The browser reports
an error if the backend is unavailable; it does not substitute canned results.

## With PostgreSQL and MongoDB

```bash
docker compose up -d
export STORAGE=server                 # PowerShell: $env:STORAGE="server"
python -m app.run day
python -m scripts.db_demo             # schedule SQL, sample Mongo document, human-handoff query
python -m pytest -q                   # uses the separate *_test databases
```

`app.run`, `run_cases`, `db_demo` and `trace_demo` **drop and reload** the tables and collections in the
configured database. Point them only at a throwaway database.

The compose file creates `voice_agent_test` only on a fresh volume.

## Agent flow

![flow](docs/flow.png)

| File | What it does |
|---|---|
| `app/graph.py` | LangGraph: call graph and day graph |
| `app/agents/calling.py` | IVR menu, redial, wrong key, spoken requests |
| `app/agents/detail.py` | Three questions, FAQ answers, structured JSON |
| `app/agents/decision.py` | Keep / move / release, waiting list |
| `app/llm.py` | LangChain prompts and structured output, plus mock mode |
| `app/rules.py` | English / Hindi / Hinglish keyword rules |
| `app/rag.py` | Retriever over `data/faq.md` |
| `app/db.py` | All SQL and MongoDB access |

**Shared state** (`CallState`): visit, outcome, replies, details, unanswered questions, decision, transcript.
**Conditional routing:** only confirm/reschedule reach the detail agent; only `needs_human` cases reach the handoff node.
**Human handoff:** the node marks the case; the work queue is `decisions` with `needs_human: true`.
The graph does not pause for a person, so one hard case never blocks the other calls.

## Decision rules (first match wins)

| Situation | Slot | Human? |
|---|---|---|
| Customer already do-not-call | keep, not dialled | yes |
| Burning smell, smoke, sparks, shock, gas leak | keep | **urgent** |
| "Do not call me again" | keep (release if they also cancel) | yes (no if cancelled) |
| Cancel | release | no |
| No answer (2 dials) or wrong key (3 tries) | keep | yes |
| Will not be home | release | yes |
| Model failed | confirm: keep, reschedule: release | yes |
| Confirm, asks for another free / full slot | move / keep | no / yes |
| Confirm, vague time or missing details | keep | yes |
| Reschedule, clear free slot | move | no |
| Reschedule, vague or full slot | release | yes |

An unanswered FAQ question also sends the case to a human.

These are **policy choices** the assignment leaves open. In particular: silence never cancels a visit;
a reschedule request frees the old slot; "reschedule" means another slot *tomorrow*; waiting-list
customers are marked `pending_confirmation` and are not treated as confirmed.

**Why case 5 differs in a full-day run:** in `docs/test_results.md` each case starts fresh, so the 9-11
slot is full. In `python -m app.run day`, an earlier customer (not home) has already freed a 9-11 place,
so the same request succeeds.

## Which database, and why

| Data | Store | Reason |
|---|---|---|
| Customers, technicians, visits, waiting list | PostgreSQL | Fixed fields, linked by foreign keys |
| Final schedule | PostgreSQL | Needs a hard uniqueness rule and atomic updates |
| Call responses | PostgreSQL | One small fixed row per attempt, easy to count and join |
| Transcripts | MongoDB | Variable number of turns, read as one document per call |
| Extracted JSON | MongoDB | Its shape will change as prompts change; no migration needed |
| Decision logs | MongoDB | Append-only records with a few optional fields, filtered by flags |

PostgreSQL could hold the MongoDB data in `JSONB`; the split follows the assignment and keeps
changeable logs away from the transactional tables.

**No double booking:** `schedule` has `PRIMARY KEY (visit_date, technician_id, slot)`. Even if two
processes both see a slot as free, the database accepts only one write; the other gets an error and
tries the next technician. A move is one `UPDATE`, so a failed move keeps the old booking.
`tests/test_system.py` checks this with two connections.

The two databases are not updated in one transaction. A crash in the middle of a call could leave a
schedule change without its log. Production would need an outbox (see the integration design).

## RAG

`data/faq.md` holds the FAQ and price list. The retriever keeps an entry only if it covers at least
75% of the question's meaningful words. So "How much will the repair cost?" matches nothing, because
a visit or service price is not a repair price. The agent says it does not know and hands off.
It is keyword retrieval, not embeddings: easy to explain, but it misses rewordings and most
non-Latin-script questions (those also go to a human).

## Mock mode and a real model

`LLM_MODEL=mock` (default) uses **no AI model**: slots come from rules and the problem and landmark
are the customer's raw reply. To use a model:

```bash
pip install langchain-openai
export LLM_MODEL=openai:gpt-4o-mini  OPENAI_API_KEY=...
```

Extraction is then `prompt | model.with_structured_output(CustomerDetails)`. The safety, do-not-call,
cancel and not-home rules still run on every reply. **The live path has only been tested with a stub,
never with a real model.** Check the eight cases again after switching.

## LangSmith traces (still to be created)

No traces exist yet: LangSmith could not be reached from the build environment and no key was available.

1. Sign up at https://smith.langchain.com and create an API key under Settings.
2. Put these in `.env` (never commit it):
   ```
   LANGSMITH_TRACING=true
   LANGSMITH_API_KEY=your-key
   LANGSMITH_PROJECT=repair-voice-agent
   ```
   Outside the US region, also set `LANGSMITH_ENDPOINT` to your region's API URL.
3. `python -m scripts.trace_demo success`
4. `python -m scripts.trace_demo failure` (a deliberate model timeout, so the run shows as an error)
5. Open each `call-visit-9` run, click **Share**, and paste the public links here. Anyone with a link
   can read the trace, so share only mock data.

- Successful trace: _add link_
- Failed trace: _add link_

## Deliverables

| Item | Where |
|---|---|
| Flow diagram | `docs/flow.png` (source `docs/flow.dot`) |
| Integration design, one page | `docs/integration_design.pdf` |
| Schema and SQL query | `sql/schema.sql`, `sql/queries.sql` |
| Mongo document and query | `docs/sample_mongo_document.json`, `sql/mongo_queries.js`, `docs/db_demo.md` |
| 8 test case results | `docs/test_results.md` |
| 10 JSONL examples | `data/examples.jsonl` |
| Demo outline and video | `docs/demo_script.md`, `docs/demo.mp4` (silent, captioned) |

## Completion and verification status

See [`docs/completion_status.md`](docs/completion_status.md) for the exact local checks and the items that still need external services. The mock test suite was run locally: 38 passed, and 1 PostgreSQL-only test was skipped. `docs/test_results.md` and the database demo files were regenerated from the current code.

## Known limitations

- Text simulation only: no speech recognition or telephony.
- Keyword rules miss some phrasings and can over-flag (any "spark" counts as urgent).
  Negation such as "no smoke" is still flagged, on purpose.
- The time parser reads digits ("4 baje"), not number words ("chaar baje"); those go to a human.
- Technician skills, travel time and location are ignored.
- Waiting-list customers are not called; a person or a later run must confirm them.
- No dashboard for resolving human cases.
