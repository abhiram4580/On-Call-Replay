# Phase 1 — Incident Simulator: Implementation Plan

> Companion explainer: [README.md](./README.md)

---

## Scope

Build the data layer that every later phase depends on: a Python package that
loads a deterministic incident from JSON and exposes observations through typed
models with stable IDs.

### Assumptions

- Python 3.11+ with `pip` or `uv` available.
- Pydantic v2 for model validation.
- pytest for testing.
- No database, no network, no LLM calls.

### Directory tree

```
On_call_replay/
├── docs/
│   └── phases/
│       └── 01-incident-simulator/
│           ├── README.md                  (new ← this phase)
│           └── IMPLEMENTATION_PLAN.md     (new ← this phase)
├── incidents/
│   └── checkout_outage.json               (new)
├── oncall_replay/
│   ├── __init__.py                        (new)
│   └── simulator.py                       (new)
├── tests/
│   ├── __init__.py                        (new)
│   └── test_simulator.py                  (new)
├── pyproject.toml                         (new)
└── README.md                              (new — project root)
```

All files are **new**; nothing exists yet.

---

## Steps

### Step 1 — Create the project skeleton

**What:** `pyproject.toml` with project metadata and dependencies
(`pydantic>=2`, `pytest`). A root `README.md` with a one-paragraph project
description.  Empty `__init__.py` files.

**Why here:** Every subsequent step imports from `oncall_replay` or runs
`pytest`. Setting up the package first avoids import errors.

**How to check:**

```bash
pip install -e ".[dev]"   # or: uv pip install -e ".[dev]"
python -c "import oncall_replay; print('ok')"
```

Expected: `ok` — the package is importable.

---

### Step 2 — Define the Pydantic models

**What:** In `oncall_replay/simulator.py`, create:

| Model | Fields |
|---|---|
| `Observation` | `id: str`, `timestamp: str`, `source: str`, `summary: str`, `data: dict` |
| `AnswerKey` | `root_cause: str`, `reasoning: str` |
| `Incident` | `id: str`, `title: str`, `observations: list[Observation]`, `answer_key: AnswerKey` |

Add a helper method `Incident.get_observation(obs_id: str) -> Observation` that
raises `KeyError` for unknown IDs.

**Why here:** Models before data, so the JSON file is validated the first time
we load it.

**How to check:**

```python
python -c "
from oncall_replay.simulator import Observation
o = Observation(id='X', timestamp='10:00', source='test', summary='hi', data={})
print(o.id)
"
```

Expected: `X`

---

### Step 3 — Write the incident JSON

**What:** `incidents/checkout_outage.json` encoding the three observations
(E1, E2, E3) and the answer key.

**Full content:**

```json
{
  "id": "checkout_outage",
  "title": "Checkout failure spike",
  "observations": [
    {
      "id": "E1",
      "timestamp": "10:02",
      "source": "get_deployments",
      "summary": "Checkout v2 begins serving ~50% of traffic.",
      "data": {
        "service": "checkout",
        "new_version": "v2",
        "old_version": "v1",
        "traffic_split": { "v1": 0.50, "v2": 0.50 }
      }
    },
    {
      "id": "E2",
      "timestamp": "10:05",
      "source": "get_metrics",
      "summary": "Both checkout-v1 and checkout-v2 show an 18% failure rate.",
      "data": {
        "v1_failure_rate": 0.18,
        "v2_failure_rate": 0.18
      }
    },
    {
      "id": "E3",
      "timestamp": "10:05",
      "source": "get_traces",
      "summary": "Sampled failed traces show requests waiting 5 s on payment-provider-A. Provider-B and database timings are normal.",
      "data": {
        "slow_dependency": "payment-provider-A",
        "latency_seconds": 5.0,
        "normal_dependencies": ["payment-provider-B", "database"]
      }
    }
  ],
  "answer_key": {
    "root_cause": "Payment provider A degraded",
    "reasoning": "Equal failure rates across v1 and v2 rule out a version-specific bug introduced by the v2 deployment. All sampled failures trace to 5-second waits on payment-provider-A. Provider-B and database timings are normal, isolating the dependency. The v2 deployment at 10:02 is a coincidence — it is the kind of correlation that distracts an on-call responder."
  }
}
```

**Why here:** The models exist; now we need a concrete file to load.

**How to check:**

```bash
python -c "
import json, pathlib
data = json.loads(pathlib.Path('incidents/checkout_outage.json').read_text())
assert 'observations' in data and 'answer_key' in data
print(f'{len(data[\"observations\"])} observations loaded')
"
```

Expected: `3 observations loaded`

---

### Step 4 — Implement `IncidentStore.load`

**What:** A class in `oncall_replay/simulator.py`:

```python
class IncidentStore:
    @staticmethod
    def load(path: str | Path) -> Incident:
        raw = Path(path).read_text()
        return Incident.model_validate_json(raw)
```

**Why here:** Models + data exist; this glues them together.

**How to check:**

```bash
python -c "
from oncall_replay.simulator import IncidentStore
inc = IncidentStore.load('incidents/checkout_outage.json')
print(inc.title, '—', len(inc.observations), 'observations')
"
```

Expected: `Checkout failure spike — 3 observations`

---

### Step 5 — Write the test suite

**What:** `tests/test_simulator.py` with four tests:

| Test | Asserts |
|---|---|
| `test_load_incident` | Loads the JSON, incident has 3 observations, title matches. |
| `test_observation_by_id` | `get_observation("E2")` returns the observation with the correct summary and data keys. |
| `test_answer_key_separated` | `incident.answer_key.root_cause` is a non-empty string. No observation's `data` or `summary` contains the root-cause string. |
| `test_unknown_observation_id` | `get_observation("DOES_NOT_EXIST")` raises `KeyError`. |

**Failure / edge case:** `test_unknown_observation_id` guards against agents
silently receiving `None` for a bad ID — they must get an explicit error.

**Why here:** Everything is wired; tests prove the contract.

**How to check:**

```bash
pytest tests/test_simulator.py -v
```

Actual result ✅:

```
tests/test_simulator.py::test_load_incident PASSED                       [ 25%]
tests/test_simulator.py::test_observation_by_id PASSED                   [ 50%]
tests/test_simulator.py::test_answer_key_separated PASSED                [ 75%]
tests/test_simulator.py::test_unknown_observation_id PASSED              [100%]

4 passed in 0.36s
```

*Run on Python 3.13.14, pytest 9.2.0, 2026-11-28*

---

## Full Example: Input → Output

**Input:** the JSON file from Step 3.

**Operation:**

```python
from oncall_replay.simulator import IncidentStore

incident = IncidentStore.load("incidents/checkout_outage.json")

# Normal: retrieve an observation
e3 = incident.get_observation("E3")
print(e3.summary)
# → "Sampled failed traces show requests waiting 5 s on payment-provider-A. …"

# Normal: read answer key
print(incident.answer_key.root_cause)
# → "Payment provider A degraded"

# Failure: bad ID
incident.get_observation("E99")
# → raises KeyError("Observation 'E99' not found")
```

---

## Test Cases Summary

| Category | Input | Expected result |
|---|---|---|
| **Normal — load** | `checkout_outage.json` | `Incident` with 3 observations, correct title |
| **Normal — lookup** | `get_observation("E2")` | `Observation` with `v1_failure_rate` and `v2_failure_rate` in `data` |
| **Normal — answer key** | `incident.answer_key` | Non-empty `root_cause` and `reasoning`; not visible in observations |
| **Failure — bad ID** | `get_observation("DOES_NOT_EXIST")` | `KeyError` raised |

---

## Done-when checklist

- [x] `pyproject.toml` exists, package installs with `pip install -e ".[dev]"`.
- [x] `incidents/checkout_outage.json` is valid and contains E1, E2, E3 + answer key.
- [x] `IncidentStore.load()` returns a validated `Incident`.
- [x] `Incident.get_observation()` retrieves by ID; raises `KeyError` for unknown IDs.
- [x] `pytest tests/test_simulator.py -v` — 4 tests pass.
- [x] README.md and this plan are updated with actual test output.

### Approval status

**✅ Phase 1 complete — approved and implemented 2026-11-28.**

---

## Future improvements (out of scope)

These are **not** part of this phase. Noted here so we do not forget them:

- Multiple incident files, with a registry / catalog.
- Schema versioning for the JSON format.
- A CLI command to validate an incident file.
- Richer `data` payloads to support Phase 2 tool implementations.
