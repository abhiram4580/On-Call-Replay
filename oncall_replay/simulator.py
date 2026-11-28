from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import BaseModel


class Observation(BaseModel):
    id: str
    timestamp: str
    source: str  # which tool surfaces this (get_deployments, get_metrics, …)
    summary: str
    data: dict[str, Any]


class AnswerKey(BaseModel):
    root_cause: str
    reasoning: str


class Incident(BaseModel):
    id: str
    title: str
    observations: list[Observation]
    answer_key: AnswerKey

    def get_observation(self, obs_id: str) -> Observation:
        for obs in self.observations:
            if obs.id == obs_id:
                return obs
        raise KeyError(f"Observation '{obs_id}' not found")


class IncidentStore:
    @staticmethod
    def load(path: str | Path) -> Incident:
        raw = Path(path).read_text(encoding="utf-8")
        return Incident.model_validate_json(raw)
