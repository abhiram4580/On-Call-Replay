# Phase 1 — Incident Simulator

> Companion plan: [IMPLEMENTATION_PLAN.md](./IMPLEMENTATION_PLAN.md)

---

## Learning Goal

Understand how to model a real on-call incident as **deterministic, replayable
data** so that every agent run, every evaluation, and every demo produces
identical observations for the same incident.

By the end of this phase you will be able to:

- explain why the simulator is a pure data layer with no randomness,
- load an incident from a JSON file and retrieve individual observations by
  stable ID,
- keep the **answer key** (root cause + reasoning) separated from the evidence
  the agents are allowed to see,
- walk an interviewer through the checkout-outage scenario and point out the
  correlation-vs-causation trap.

### Prerequisites

| Skill | Level needed |
|---|---|
| Python 3.11+ | Read / write dataclasses, Pydantic models, `pytest` |
| JSON | Comfortable hand-editing a ~100-line file |
| On-call concepts | Know what deployments, metrics, logs, and traces are |

### Deliverable

A Python package `oncall_replay.simulator` that loads incident JSON, exposes
observations through a typed lookup, and hides the answer key behind a
separate accessor.  A pytest suite proves the contract.

### What a visitor or developer can observe

```
$ pytest tests/test_simulator.py -v
tests/test_simulator.py::test_load_incident PASSED                       [ 25%]
tests/test_simulator.py::test_observation_by_id PASSED                   [ 50%]
tests/test_simulator.py::test_answer_key_separated PASSED                [ 75%]
tests/test_simulator.py::test_unknown_observation_id PASSED              [100%]

4 passed in 0.36s
```

✅ *Actually run — Python 3.13.14, pytest 9.2.0, 2026-11-28*

---

## Walkthrough: the checkout-outage incident

### Timeline the interviewer will see

| Clock   | Observation ID | What happened |
|---------|----------------|---------------|
| 10:02   | `E1`           | Checkout **v2** begins serving ~50 % of traffic (canary deployment). |
| 10:05   | `E2`           | **Both** v1 and v2 show an 18 % checkout failure rate. |
| 10:05   | `E3`           | Sampled failed traces show requests waiting **5 s** on payment-provider-A. Provider-B and database timings are normal. |

### What reads the data

```
incident = IncidentStore.load("incidents/checkout_outage.json")
```

`IncidentStore.load` deserialises the file into an `Incident` Pydantic model.
The JSON has two top-level sections:

```jsonc
{
  "id": "checkout_outage",
  "title": "Checkout failure spike",
  "observations": [          // ← agents can see these
    { "id": "E1", ... },
    { "id": "E2", ... },
    { "id": "E3", ... }
  ],
  "answer_key": {            // ← hidden from agents
    "root_cause": "...",
    "reasoning": "..."
  }
}
```

### How data flows

```
checkout_outage.json
        │
        ▼
  IncidentStore.load()          ← parses & validates
        │
        ├──► incident.observations   ← list[Observation]
        │        │
        │        └──► incident.get_observation("E2")  → Observation
        │
        └──► incident.answer_key     ← AnswerKey (separate accessor)
```

The `Observation` model carries:

| Field | Type | Purpose |
|---|---|---|
| `id` | `str` | Stable reference agents cite (`E1`, `E2`, …) |
| `timestamp` | `str` | When the event occurred (clock time like `"10:02"`) |
| `source` | `str` | Which tool would surface it (`get_deployments`, `get_metrics`, …) |
| `summary` | `str` | Human-readable description |
| `data` | `dict` | Structured payload (versions, rates, latencies) |

The `AnswerKey` model carries:

| Field | Type | Purpose |
|---|---|---|
| `root_cause` | `str` | Ground-truth label |
| `reasoning` | `str` | Explains which observations confirm it and which are misleading |

### Who makes each decision

At this phase, **no agent runs yet**. The only decision-maker is the incident
author (you) who writes the JSON file and decides:

1. which observations to include,
2. what structured data each observation carries,
3. what the root cause is and why the evidence supports it.

### Output

After loading:

```python
obs = incident.get_observation("E2")
print(obs.summary)
# → "Both checkout-v1 and checkout-v2 show an 18% failure rate."
print(obs.data)
# → {"v1_failure_rate": 0.18, "v2_failure_rate": 0.18}
```

*(verified — matches actual output)*

---

## Design Decisions

| Decision | Why it fits here | Alternative | Trade-off | When I would change it |
|---|---|---|---|---|
| **Incidents are static JSON files** | Deterministic replays; easy to version-control; no database needed yet. | Generate incidents with random parameters. | Loses reproducibility; harder to write targeted evaluation cases. | When I have >20 incidents and want combinatorial coverage — measure whether eval variance decreases with generated cases. |
| **Observations have stable string IDs** (`E1`, `E2`…) | Agents cite them; evaluations assert on them; humans read them. | Auto-increment integers. | Integers are fragile if you reorder; strings are greppable. | Never — string IDs cost nothing and prevent a class of bugs. |
| **Answer key lives in the same file** | One file = one self-contained test case; easy to review. | Separate `answers/` directory. | Risk of accidentally exposing answers to agents. | If the agent-loading code grows complex enough that the access boundary is hard to audit — split the file and add a filesystem test. |
| **Pydantic models for validation** | Catches malformed JSON on load, not at query time. I already know Pydantic from FastAPI. | Plain dicts. | Dicts fail silently on typos. | Only if I move to a language without Pydantic (unlikely for this project). |
| **`source` field on each observation** | Maps observations to the tool that would surface them (Phase 2). One observation can appear through one tool. | Derive the mapping in Phase 2. | Derivation couples the simulator to tool implementation details. | If a single observation can appear through multiple tools — change `source` to `sources: list[str]`. |

---

## Interview Questions

### Q1: "Why are incident observations deterministic instead of randomly generated?"

| Aspect | Detail |
|---|---|
| **What the interviewer is testing** | Whether you understand the value of reproducibility in evaluation and debugging. |
| **Short answer** | Deterministic observations let me replay the exact same incident across agent versions, model swaps, and prompt changes so I can compare results on a fixed baseline. If I generated random incidents, I could not tell whether a score change came from my code or from a different scenario. |
| **Common trap** | Claiming randomness gives "better coverage." In practice, uncontrolled randomness makes regressions invisible because you cannot diff two runs. |
| **Follow-up** | "How would you add variety without losing reproducibility?" → Maintain a curated library of incident JSON files, each deterministic. Use a seeded random selector if you want to shuffle evaluation order, but never randomise the incident content itself. |

### Q2: "The deployment happened at 10:02 and failures started at 10:05. How confident are you that the deployment caused the outage?"

| Aspect | Detail |
|---|---|
| **What the interviewer is testing** | Whether you can distinguish correlation from causation — the core interview trap in this incident. |
| **Short answer** | The timing is suspicious, but both v1 and v2 have the same 18 % failure rate. If the new deployment were the cause, we would expect v2's rate to be higher than v1's. The equal rates suggest a shared dependency. The traces point to payment-provider-A, which both versions call. So the deployment is a coincidence — but I should verify by checking whether v1 traffic that *doesn't* hit provider A is healthy. |
| **Common trap** | Jumping to "the deploy broke checkout" because temporal correlation is the strongest available heuristic. The interviewer wants you to show you check the evidence that *doesn't* fit before committing. |
| **Follow-up** | "What additional observation would make the deployment the most likely cause?" → If v2's failure rate were significantly higher *and* the trace data showed a code path unique to v2 (e.g., a new serialisation bug), I would shift toward the deployment explanation. |

### Q3: "The traces show requests waiting 5 seconds on payment-provider-A. Does that prove provider A is the root cause?"

| Aspect | Detail |
|---|---|
| **What the interviewer is testing** | Whether you understand the difference between observing a symptom (high latency on outbound calls) and identifying a cause (what failed *inside* the provider or network path). |
| **Short answer** | It proves that the failing requests share a dependency on provider A and that the wait is abnormal. It does not prove what went wrong inside provider A — could be their service, a network partition, a DNS issue, or even our connection pool exhausting. The observation narrows the investigation; it is not the conclusion. |
| **Common trap** | Declaring "provider A is down" without acknowledging that the trace shows *our* side of the call. We see latency, not the provider's internal state. |
| **Follow-up** | "How would you get stronger evidence?" → Check provider A's public status page, correlate with other services that call provider A, or compare error codes (timeout vs. 5xx vs. connection refused) to narrow the failure mode. |

---

## Demo and Exercise

### 30-second demo

```bash
# Load the incident and print every observation summary
python -c "
from oncall_replay.simulator import IncidentStore
inc = IncidentStore.load('incidents/checkout_outage.json')
for obs in inc.observations:
    print(f'{obs.id} [{obs.timestamp}] {obs.summary}')
"
```

Expected output *(not yet run)*:

```
E1 [10:02] Checkout v2 begins serving ~50% of traffic.
E2 [10:05] Both checkout-v1 and checkout-v2 show an 18% failure rate.
E3 [10:05] Sampled failed traces show requests waiting 5 s on payment-provider-A. Provider-B and database timings are normal.
```

### Hands-on exercise

1. Open `incidents/checkout_outage.json`.
2. Add a fourth observation `E4` at 10:06: *"Provider A's public status page
   reports degraded payment processing."*
3. Set its `source` to `"external_status"`.
4. Run `pytest tests/test_simulator.py` — it should still pass because the
   tests do not hard-code the number of observations.
5. Verify the new observation loads: `incident.get_observation("E4")`.
6. **Reflect:** does E4 change your confidence that provider A is the root
   cause?  What would an evaluator need to update if E4 were part of the
   official test case?
