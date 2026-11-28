# On-Call Replay

## What is this?

On-Call Replay is a **live demo you share with interviewers**. They click a link, trigger a simulated outage, and watch AI agents investigate it — just like a real on-call engineer would.

## The problem it solves

When you interview for backend or ML engineering roles, you need a project that shows real skills — not just a TODO app. But most portfolio projects are either:

- too simple to talk about ("I called an API and displayed the result"), or
- too complex to let someone *try* in 90 seconds.

On-Call Replay sits in the sweet spot: an interviewer can **break something, watch the investigation, approve a fix, and see the result** — all from a single web page. Meanwhile, you can explain the architecture, point out design trade-offs, and walk through a failure case.

## What happens when someone uses it

```
Interviewer clicks "Break checkout"
        │
        ▼
  A simulated outage starts
  (checkout failures spike)
        │
        ▼
  An Investigator agent inspects evidence
  (deployments, metrics, logs, traces)
        │
        ▼
  A Reviewer agent challenges the diagnosis
  ("Are you sure it's not the new deploy?")
        │
        ▼
  The interviewer sees the diagnosis + cited evidence
        │
        ▼
  They approve or reject a simulated fix
        │
        ▼
  The actual root cause is revealed
```

The whole run uses **six tool calls total** — a hard budget that forces the agents to be selective, not exhaustive. That constraint is the interesting engineering part.

## What you can talk about in an interview

| Topic | What you demonstrate |
|---|---|
| **System design** | How to model incidents as replayable data, separate the answer key from evidence, and enforce a shared tool-call budget across two agents. |
| **AI engineering** | LangGraph agent loop, tool-calling with structured outputs, evidence tracking, and a reviewer that tests a competing hypothesis. |
| **Backend** | FastAPI endpoints that wrap the same functions the agents call, PostgreSQL persistence for human-in-the-loop approval, idempotent fix execution. |
| **Evaluation** | Comparing one-agent vs. two-agent runs on identical cases: correct diagnoses, unsupported conclusions, and calls used. |
| **Failure cases** | What happens when agents over-index on a coincidental deployment, or when the evidence is genuinely ambiguous. |

## How the project is built (phases)

Each phase adds one layer. You can explain any phase independently.

| Phase | What it adds |
|---|---|
| **01 — Incident Simulator** | Load a deterministic incident from JSON. Observations have stable IDs. The answer key stays hidden from agents. |
| **02 — Investigation Tools** | Four read-only functions (`get_deployments`, `get_metrics`, `search_logs`, `get_traces`) exposed as both Python functions and FastAPI endpoints. |
| **03 — Investigator Agent** | A LangGraph agent that picks which tools to call, tracks evidence, and returns a diagnosis or says "insufficient evidence." |
| **04 — Reviewer Agent** | A second agent that challenges the diagnosis within the shared six-call budget. Adds ambiguous incidents with multiple plausible causes. |
| **05 — Evaluation** | Compares one-agent vs. two-agent performance on unseen cases. Reports correct diagnoses, unsupported conclusions, and calls used. |
| **06 — Human Approval** | Pauses before applying a fix. Persists the run in PostgreSQL. Handles rejection, restart, and duplicate approval safely. |
| **07 — Public Demo** | Docker packaging, a one-page web interface, and a 90-second walkthrough script. |

## Tech stack

- **Python 3.11+** — the whole backend
- **FastAPI** — API layer
- **Pydantic v2** — data validation everywhere
- **LangGraph** — agent orchestration
- **PostgreSQL** — run persistence (Phase 6)
- **Docker** — packaging (Phase 7)

## Quick start (once built)

```bash
git clone <repo-url>
cd On_call_replay
pip install -e ".[dev]"
pytest                     # run all tests
uvicorn oncall_replay.api:app --reload   # start the API
```

---

> This project is being built phase by phase. See [docs/phases/](docs/phases/) for detailed design documents for each phase.
