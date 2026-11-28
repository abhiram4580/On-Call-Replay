from pathlib import Path

import pytest

from oncall_replay.simulator import IncidentStore

INCIDENT_PATH = Path(__file__).resolve().parent.parent / "incidents" / "checkout_outage.json"


@pytest.fixture
def incident():
    return IncidentStore.load(INCIDENT_PATH)


def test_load_incident(incident):
    assert incident.title == "Checkout failure spike"
    assert len(incident.observations) == 3


def test_observation_by_id(incident):
    e2 = incident.get_observation("E2")
    assert "18%" in e2.summary
    assert e2.data["v1_failure_rate"] == 0.18
    assert e2.data["v2_failure_rate"] == 0.18


def test_answer_key_separated(incident):
    assert incident.answer_key.root_cause
    assert incident.answer_key.reasoning

    # the root cause text should not leak into any observation
    rc = incident.answer_key.root_cause.lower()
    for obs in incident.observations:
        assert rc not in obs.summary.lower()


def test_unknown_observation_id(incident):
    with pytest.raises(KeyError, match="DOES_NOT_EXIST"):
        incident.get_observation("DOES_NOT_EXIST")
