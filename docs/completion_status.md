# Assignment completion status

This status reflects checks run against the mock implementation in this repository.

## Verified locally

- `python -m pytest -q -rs`: 38 passed, 1 skipped. The skipped test requires PostgreSQL (`STORAGE=server`).
- `python -m scripts.run_cases`: regenerated `docs/test_results.md` from the eight assignment scenarios.
- `python -m app.run day`: completed the 10 mock calls, assigned available slots to waiting-list customers, and printed the final technician schedule.
- Live browser demo: ran the real backend from the page; 10 visits, 6 human reviews, 1 urgent case, and 4 waiting-list assignments appeared in the UI.
- Browser failure handling: removed the hard-coded “verified run” fallback so a server/API failure is reported as a failure instead of looking like a successful run.
- `python -m scripts.db_demo`: regenerated `docs/db_demo.md` and `docs/sample_mongo_document.json` using the in-memory SQLite and mongomock stores.
- The project includes the existing `docs/demo.mp4` and `docs/demo_script.md`.

## Still requires external access or a live service

- The successful and failed LangSmith traces have not been created. They require a LangSmith account and API key; the README has the steps.
- The PostgreSQL-specific integration test and live MongoDB/PostgreSQL demo were not run because database services were not configured in this environment.
- The optional live-model path was not tested with a model provider or API key.

## Interpretation

The text simulation and offline test suite are runnable without external accounts or database servers. Treat the database, live-model, and LangSmith items above as pending until run in an environment with those services configured.
