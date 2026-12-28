# Three-minute demo

| Time | Show | Say |
|---|---|---|
| 0:00-0:20 | README title, `docs/flow.png` | 10 visits, 3 technicians, 4 waiting. Three agents in LangGraph. All mock, no real calls. |
| 0:20-0:55 | `python -m app.run day` | Each line: outcome, who handles it, one-line reason. |
| 0:55-1:25 | `python -m app.run call --visit 5`; press 1, type "There is a burning smell" | Safety message, urgent handoff. |
| 1:25-1:50 | `call --visit 6`; press 1, ask "How much will the repair cost?" | It does not guess a price. |
| 1:50-2:15 | `call --visit 8`; press 1, type "Do not call me again" | Call ends at once; the flag is saved. |
| 2:15-2:45 | `STORAGE=server python -m scripts.db_demo` | Schedule by technician, one Mongo document, human queue. |
| 2:45-3:00 | `sql/schema.sql` primary key, `pytest -q` | The database itself blocks double booking. |

After you create the traces, show them in place of the pytest run and mention one success, one failure.

# Questions to prepare for the 20-minute review

- **Why is the decision agent not an LLM?** Scheduling must be predictable and testable. The model only reads free text.
- **What happens if the model is wrong?** Safety and do-not-call rules run separately; vague or missing data goes to a human.
- **Why two graphs?** One handles a call; the other loops over visits and then fills the waiting list once.
- **Why not LangGraph `interrupt()`?** It pauses a run for a person and needs a checkpointer. A queue suits batch calling better.
- **Why does the node parameter say `db`, not `store`?** LangGraph injects its own memory object into a parameter named `store`.
- **Is this really RAG?** Retrieve, then answer only from what was retrieved. In mock mode the retrieved entry is returned as is.
- **What would you change for production?** Embeddings, outbox, webhooks, technician skills, real telephony and consent handling.
