"""
Purpose: Adds task arbitration around a real OpenAI Agents SDK runner.
Why it exists: Hosts need working execution, verification, approval, and usage wiring.
How it works: Retains the existing agent in shadow, dispatches registered workers,
and records separate worker/verifier calls after the normal SDK tool loop.
"""

import asyncio
from collections.abc import Callable, Mapping, Sequence
from time import perf_counter
from typing import Any

from agents import Agent, RunConfig, Runner
from pydantic import Field

from capability_arbitrator import (
    Capability,
    Decision,
    HumanOverride,
    Outcome,
    Task,
    Usage,
    arbitrate,
    record_run,
)
from capability_arbitrator.adapters.metering import CallLog, capture_calls
from capability_arbitrator.integrations.agents_model import MeteredChatModel
from capability_arbitrator.models import Mode, Name, Record
from capability_arbitrator.router import Scout


class Verification(Record):
    """Host acceptance check, independent of whether the model ended its turn."""

    passed: bool = Field(strict=True)
    quality_score: float | None = Field(default=None, ge=0, le=1)


class Approval(Record):
    """The host authenticates this decision for a specific pending task route."""

    decision_id: Name
    approved: bool = Field(strict=True)
    route: Name
    actor: Name
    reason: Name


class TaskRun(Record):
    """Return output to the caller, keeping raw output out of the ledger."""

    output: str | None
    record: dict[str, Any]
    error_type: str | None = None


Worker = Agent[Any] | Callable[[Task], str]
Verifier = Callable[[Task, str], Verification]
Approver = Callable[[Task, Decision], Approval | None]


async def _stage(call: Any) -> tuple[Any, str | None, CallLog]:
    """Keep billed attempts even if worker output or verification fails."""
    with capture_calls() as log:
        try:
            return await call(), None, log
        except Exception as error:
            return None, type(error).__name__, log


class AgentsHarness:
    """Wrap an existing SDK Agent; task labels and permissions remain host-owned."""

    def __init__(
        self,
        existing_agent: Agent[Any],
        capabilities: Sequence[Capability],
        workers: Mapping[str, Worker],
        verify: Verifier,
        *,
        scout: Scout | None = None,
        approve: Approver | None = None,
        max_turns: int = 6,
        other_cost_usd: float | None = None,
        other_cost_reference: str | None = None,
        verification_is_deterministic: bool = False,
        run_source: str = "agents_sdk",
    ) -> None:
        _check_registration(existing_agent, capabilities, workers, max_turns)
        self.existing_agent = existing_agent
        self.capabilities = tuple(capabilities)
        self.workers = dict(workers)
        self.verify = verify
        self.scout = scout
        self.approve = approve
        self.max_turns = max_turns
        Outcome(
            executed_route="not_started",
            latency_ms=0,
            other_cost_usd=other_cost_usd,
            other_cost_reference=other_cost_reference,
        )
        self.other_cost_usd, self.other_cost_reference = (
            other_cost_usd,
            other_cost_reference,
        )
        self.verification_is_deterministic, self.run_source = (
            verification_is_deterministic,
            run_source,
        )

    async def run(
        self,
        task: Task,
        *,
        mode: Mode = "shadow",
        baseline: bool = False,
        path: str | None = None,
    ) -> TaskRun:
        """Measure routing through verification, then append a final outcome."""
        start = perf_counter()
        if mode not in {"shadow", "active"}:
            raise ValueError("Choose shadow or active mode")
        decision = await self._decide(task, mode, baseline)
        error_type = None
        try:
            route, overrides = await self._route(task, decision)
        except Exception as error:
            route, overrides, error_type = "human_review", (), type(error).__name__
        output, worker_error, worker_log = (
            await _stage(lambda: self._execute(task, route))
            if route != "human_review"
            else (None, None, CallLog())
        )
        verification, verify_error, verifier_log = (
            await _stage(lambda: self._verify(task, output))
            if output is not None
            else (None, None, CallLog())
        )
        if verify_error:
            verification = Verification(passed=False)
        outcome = self._outcome(
            route, overrides, verification, worker_log, verifier_log, start
        )
        outcome = outcome.model_copy(
            update={"error_type": error_type or worker_error or verify_error}
        )
        cohort = (
            "baseline" if baseline else ("shadow" if mode == "shadow" else "candidate")
        )
        record = record_run(
            task.task_id, outcome, cohort=cohort, decision=decision, path=path
        )
        return TaskRun(
            output=output,
            record=record,
            error_type=error_type or worker_error or verify_error,
        )

    async def _decide(self, task: Task, mode: Mode, baseline: bool) -> Decision | None:
        """Baseline skips routing, while _route still applies the host risk gate."""
        if baseline:
            return None
        return await asyncio.to_thread(
            arbitrate, task, self.capabilities, mode=mode, scout=self.scout
        )

    async def _verify(self, task: Task, output: str) -> Verification:
        """A malformed verifier result must still retain worker billing evidence."""
        result = await asyncio.to_thread(self.verify, task, output)
        return Verification.model_validate(result)

    def _outcome(
        self,
        route: str,
        overrides: tuple[HumanOverride, ...],
        verification: Verification | None,
        worker_log: CallLog,
        verifier_log: CallLog,
        start: float,
    ) -> Outcome:
        """Only a declared code-only stage can be assigned zero model usage."""
        uses_model = route == "existing_agent" or any(
            c.capability_id == route and c.kind == "llm" for c in self.capabilities
        )
        worker_calls = tuple(worker_log.calls) or (
            Usage() if uses_model else Usage.no_model(),
        )
        verifier_calls = tuple(verifier_log.calls) or (
            (Usage.no_model() if self.verification_is_deterministic else Usage(),)
            if verification
            else ()
        )
        return Outcome(
            run_source=self.run_source,
            executed_route=route,
            completed=verification.passed if verification else False,
            verification=("passed" if verification.passed else "failed")
            if verification
            else "not_run",
            quality_score=verification.quality_score if verification else None,
            latency_ms=(perf_counter() - start) * 1000,
            retries=worker_log.retries,
            worker_calls=worker_calls,
            verification_calls=verifier_calls,
            verification_retries=verifier_log.retries,
            human_overrides=overrides,
            other_cost_usd=self.other_cost_usd,
            other_cost_reference=self.other_cost_reference,
        )

    async def _route(
        self, task: Task, decision: Decision | None
    ) -> tuple[str, tuple[HumanOverride, ...]]:
        """Hold review gates until the host approves a specific current route."""
        if decision is None:
            return (
                "existing_agent"
                if task.risk == "low" and not task.externally_consequential
                else "human_review"
            ), ()
        if decision.route != "human_review":
            return (
                decision.capability_id
                if decision.route == "capability"
                and decision.capability_id in self.workers
                else "existing_agent"
            ), ()
        approval = (
            await asyncio.to_thread(self.approve, task, decision)
            if self.approve
            else None
        )
        if approval is None:
            return "human_review", ()
        if approval.decision_id != decision.decision_id:
            raise ValueError("Approval must match this pending decision")
        allowed = {
            c.capability_id
            for c in self.capabilities
            if c.available and task.requirements <= c.satisfies
        }
        if approval.approved and approval.route not in allowed | {"existing_agent"}:
            raise ValueError("Approval route must satisfy the task and be available")
        route = approval.route if approval.approved else "human_review"
        override = HumanOverride(
            action="approve" if approval.approved else "deny",
            from_route="human_review",
            to_route=route,
            actor=approval.actor,
            reason=approval.reason,
        )
        return route, (override,)

    async def _execute(self, task: Task, route: str) -> str:
        """Use the SDK's real runner; deterministic workers stay ordinary code."""
        worker = (
            self.existing_agent if route == "existing_agent" else self.workers[route]
        )
        if isinstance(worker, Agent):
            result = await Runner.run(
                worker,
                input=task.description,
                max_turns=self.max_turns,
                run_config=RunConfig(tracing_disabled=True),
            )
            if result.interruptions:
                raise RuntimeError(
                    "SDK tool approval is pending; host must resume it through the SDK"
                )
            return str(result.final_output)
        output = await asyncio.to_thread(worker, task)
        if not isinstance(output, str):
            raise TypeError("A deterministic worker must return text")
        return output


def _check_registration(
    existing: Agent[Any],
    capabilities: Sequence[Capability],
    workers: Mapping[str, Worker],
    max_turns: int,
) -> None:
    """Reject unmetered model defaults and undeclared workers before any requests."""
    if not 1 <= max_turns <= 20:
        raise ValueError("max_turns must be between 1 and 20")
    for agent in (existing, *(w for w in workers.values() if isinstance(w, Agent))):
        if not isinstance(agent.model, MeteredChatModel):
            raise ValueError("Use MeteredChatModel on every registered SDK Agent")
        if agent.handoffs or getattr(agent.model_settings, "retry", None):
            raise ValueError(
                "Use function tools and EndpointConfig retries; handoffs and Runner-managed retries are not supported"
            )
    if any(c.available and c.capability_id not in workers for c in capabilities):
        raise ValueError("Register a worker for every available capability")
