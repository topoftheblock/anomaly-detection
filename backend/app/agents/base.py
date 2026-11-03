from __future__ import annotations

from dataclasses import dataclass, field

from app import models
from app.llm import Usage


@dataclass
class Trace:
    """Accumulates the agent swarm's execution trace for a single document."""

    events: list[models.PipelineEvent] = field(default_factory=list)

    def log(self, agent_name: str, step: str, message: str, payload: dict | None = None) -> None:
        self.events.append(
            models.PipelineEvent(
                agent_name=agent_name,
                step=step,
                message=message,
                payload=payload or {},
            )
        )


@dataclass
class AgentContext:
    trace: Trace = field(default_factory=Trace)
    usage: Usage = field(default_factory=Usage)
