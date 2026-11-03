"""Reasoner Agent (symbolic).

Hands the facts to the Z3 reasoner: domain axioms are instantiated for the
slots the document mentions, minimal unsatisfiable fact sets are enumerated,
and a minimum diagnosis groups them into one finding per suspect fact.
"""

from __future__ import annotations

import dataclasses
import threading
import time

from app.config import settings
from app.symbolic.facts import Fact
from app.symbolic.reasoner import Conflict, Reasoner

from .base import AgentContext

AGENT_NAME = "Reasoner Agent"

# Z3's default context is not thread-safe; the API's thread pool and the
# benchmark's parallel workers both reach this code concurrently. Solving is
# fast (milliseconds to ~2 s) next to the LLM calls, so serializing it is cheap.
_Z3_LOCK = threading.Lock()


def reason(ctx: AgentContext, facts: list[Fact]) -> list[Conflict]:
    with _Z3_LOCK:
        start = time.perf_counter()
        reasoner = Reasoner(facts, timeout_ms=settings.solver_timeout_ms)
        conflicts = reasoner.find_conflicts(max_conflicts=settings.max_conflicts)
        elapsed_ms = (time.perf_counter() - start) * 1000
        axiom_descriptions = [a.description for a in reasoner.axioms]
        n_facts = len(reasoner.facts)
        # Release every Z3 object while still holding the lock: Z3 refcounting
        # is not thread-safe either, so nothing Z3 may be freed on another thread.
        for c in conflicts:
            c.axioms = [dataclasses.replace(a, constraint=None) for a in c.axioms]
        del reasoner

    ctx.trace.log(
        AGENT_NAME,
        "axioms",
        f"Instantiated {len(axiom_descriptions)} domain axiom(s) over {n_facts} asserted fact(s).",
        {"axioms": axiom_descriptions},
    )
    ctx.trace.log(
        AGENT_NAME,
        "solve",
        (
            f"Found {len(conflicts)} inconsistency(ies) in {elapsed_ms:.0f} ms."
            if conflicts
            else f"All facts are jointly satisfiable ({elapsed_ms:.0f} ms): no inconsistency provable."
        ),
        {"conflicts": [{"kind": c.kind, "lines": c.lines} for c in conflicts]},
    )
    return conflicts
