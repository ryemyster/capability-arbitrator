"""
Purpose: Recommends a capability for one bounded task without executing it.
Why it exists: Existing harnesses should be able to adopt arbitration gradually.
How it works: Applies safety and requirement rules, then an optional host Scout.
"""

from collections.abc import Callable, Sequence
from functools import partial
from math import isfinite
from time import perf_counter

from capability_arbitrator.models import (
    Capability,
    Decision,
    Mode,
    ScoutFailure,
    ScoutResult,
    Task,
    Usage,
)

Scout = Callable[[Task, tuple[Capability, ...]], ScoutResult]


def _decision(
    task: Task,
    mode: Mode,
    start: float,
    eligible: tuple[Capability, ...],
    *,
    source: str,
    rationale: str,
    recommendation: Capability | None = None,
    confidence: float | None = None,
    calls: tuple[Usage, ...] = (),
    retries: int | None = 0,
    approval: bool = False,
    scout_capability_id: str | None = None,
    scout_rationale: str | None = None,
) -> Decision:
    """Turn a recommendation into a host instruction, keeping shadow inert."""
    approval = approval or bool(recommendation and recommendation.requires_approval)
    if approval and recommendation:
        rationale += " Selected capability requires human approval."
    route = "human_review" if approval else "existing_agent"
    selected = None
    if recommendation and not approval and mode == "active":
        route, selected = "capability", recommendation.capability_id
    return Decision(
        task_id=task.task_id,
        mode=mode,
        route=route,
        capability_id=selected,
        recommended_capability=recommendation.capability_id if recommendation else None,
        source=source,
        rationale=rationale,
        confidence=confidence,
        requirements=tuple(sorted(task.requirements)),
        task_risk=task.risk,
        externally_consequential=task.externally_consequential,
        eligible_capabilities=tuple(cap.capability_id for cap in eligible),
        scout_calls=calls,
        scout_capability_id=scout_capability_id,
        scout_rationale=scout_rationale,
        scout_retries=retries,
        latency_ms=(perf_counter() - start) * 1000,
    )


def _consult_scout(
    task: Task,
    eligible: tuple[Capability, ...],
    scout: Scout,
    mode: Mode,
    start: float,
    threshold: float,
) -> Decision:
    """Fail back to the existing harness on bad output, timeout, or SDK failure."""
    decide = partial(_decision, task, mode, start, eligible)
    try:
        result = scout(task, eligible)
        if not isinstance(result, ScoutResult):
            raise TypeError("Scout must return a ScoutResult")
    except Exception as error:
        # A timed-out call may still be billed. Unknown usage must survive fallback.
        return decide(
            source="fallback",
            rationale="Scout unavailable or invalid; retain existing agent flow.",
            calls=error.calls if isinstance(error, ScoutFailure) else (Usage(),),
            retries=error.retries if isinstance(error, ScoutFailure) else None,
        )
    selected = next(
        (c for c in eligible if c.capability_id == result.capability_id), None
    )
    evidence = {
        "calls": result.calls,
        "retries": result.retries,
        "confidence": result.confidence,
        "scout_capability_id": result.capability_id,
        "scout_rationale": result.rationale,
    }
    if selected is None or result.confidence < threshold:
        return decide(
            source="fallback",
            rationale="Scout chose an ineligible route or lacked confidence.",
            **evidence,
        )
    return decide(
        source="scout",
        rationale=result.rationale,
        recommendation=selected,
        **evidence,
    )


def arbitrate(
    task: Task,
    capabilities: Sequence[Capability],
    *,
    mode: Mode = "shadow",
    scout: Scout | None = None,
    confidence_threshold: float = 0.85,
) -> Decision:
    """Route a task using host requirements; this function never runs a worker.

    Scout adapters must enforce their own request timeout and include retry usage.
    Unknown risk requires human review before any Scout receives the task text.
    """
    start = perf_counter()
    if mode not in {"shadow", "active"}:
        raise ValueError("mode must be shadow or active")
    if not isfinite(confidence_threshold) or not 0 <= confidence_threshold <= 1:
        raise ValueError("confidence_threshold must be finite and between zero and one")
    if task.risk != "low" or task.externally_consequential:
        return _decision(
            task,
            mode,
            start,
            (),
            source="safety",
            approval=True,
            rationale="Host risk policy requires human approval before routing.",
        )
    identifiers = [cap.capability_id for cap in capabilities]
    if len(identifiers) != len(set(identifiers)):
        return _decision(
            task,
            mode,
            start,
            (),
            source="fallback",
            rationale="Duplicate capability IDs; retain existing agent flow.",
        )
    eligible = tuple(
        c for c in capabilities if c.available and task.requirements <= c.satisfies
    )
    deterministic = tuple(c for c in eligible if c.kind == "deterministic")
    eligible = deterministic or eligible
    return _route_eligible(task, eligible, mode, start, scout, confidence_threshold)


def _route_eligible(
    task: Task,
    eligible: tuple[Capability, ...],
    mode: Mode,
    start: float,
    scout: Scout | None,
    threshold: float,
) -> Decision:
    """A complete unique match needs no model; ambiguous matches may ask Scout."""
    decide = partial(_decision, task, mode, start, eligible)
    if not eligible:
        return decide(
            source="fallback",
            rationale="No available capability meets every task requirement.",
        )
    if len(eligible) == 1:
        return decide(
            source="rules",
            confidence=1,
            rationale="Unique available match for all requirements; prefer deterministic work.",
            recommendation=eligible[0],
        )
    if scout is None:
        return decide(
            source="fallback",
            rationale="Ambiguous capability match and no Scout; retain existing agent flow.",
        )
    return _consult_scout(task, eligible, scout, mode, start, threshold)
