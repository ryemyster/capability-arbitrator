"""
Purpose: Verifies a real SDK tool loop, task dispatch, and approval behavior.
Why it exists: The adoption path must work beyond a hand-written arithmetic loop.
How it works: Uses the real runner against a clearly labeled loopback API fixture.
"""

import asyncio
import json
from pathlib import Path

import pytest

from capability_arbitrator import Task
from capability_arbitrator.adapters.config import EndpointConfig
from capability_arbitrator.adapters.openai import OpenAICompatible
from capability_arbitrator.examples.fixture import OfflineEndpoint
from capability_arbitrator.examples.repository_search import build_harness
from capability_arbitrator.examples.search_tool import RepositorySearch
from capability_arbitrator.integrations.agents import Approval, Verification


@pytest.fixture
def search(tmp_path: Path) -> RepositorySearch:
    (tmp_path / "README.md").write_text("A capability decision.\nMore evidence.\n")
    (tmp_path / ".env").write_text("capability secret must never be read")
    (tmp_path / "ignored.txt").write_text("capability outside the allowed file types")
    return RepositorySearch(tmp_path, "capability")


def task(task_id: str = "task", **updates: object) -> Task:
    return Task(
        **{
            "task_id": task_id,
            "description": "Find capability in the configured repository; return JSON",
            "requirements": {"repository_search"},
            "risk": "low",
            **updates,
        }
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "mode,baseline,expected,calls",
    [
        ("shadow", False, "existing_agent", 2),
        ("active", False, "local_search", 0),
        ("shadow", True, "existing_agent", 2),
    ],
)
async def test_real_runner_dispatches_tool_and_verifies_results(
    search: RepositorySearch, mode: str, baseline: bool, expected: str, calls: int
) -> None:
    with OfflineEndpoint() as endpoint:
        gateway = OpenAICompatible(
            EndpointConfig(
                base_url=endpoint.base_url,
                api_key="test",
                provider_cost_field="usage.cost",
            )
        )
        try:
            harness = build_harness(gateway, search, "fixture-worker", "fixture-scout")
            result = await harness.run(task(), mode=mode, baseline=baseline)
            row = result.record
            assert row["outcome"]["executed_route"] == expected
            assert row["outcome"]["completed"] is True
            assert row["outcome"]["verification"] == "passed"
            assert json.loads(result.output)["matches"] == search.search()["matches"]
            assert len(endpoint.requests) == calls
            assert row["totals"]["model_cost_usd"] == pytest.approx(0.001 * calls)
            if calls:
                assert (
                    endpoint.requests[0]["tools"][0]["function"]["name"]
                    == "search_repository"
                )
                assert any(
                    m["role"] == "tool" for m in endpoint.requests[1]["messages"]
                )
        finally:
            await gateway.aclose()


@pytest.mark.asyncio
async def test_scout_and_downstream_sdk_calls_are_both_in_total(
    search: RepositorySearch,
) -> None:
    with OfflineEndpoint() as endpoint:
        gateway = OpenAICompatible(
            EndpointConfig(
                base_url=endpoint.base_url,
                api_key="test",
                provider_cost_field="usage.cost",
            )
        )
        try:
            harness = build_harness(gateway, search, "fixture-worker", "fixture-scout")
            result = await harness.run(
                task(requirements={"repository_search", "interpretation"}),
                mode="active",
            )
            row = result.record
            assert len(endpoint.requests) == 3
            assert len(row["decision"]["scout_calls"]) == 1
            assert len(row["outcome"]["worker_calls"]) == 2
            assert row["totals"]["cost_usd"] == pytest.approx(0.003)
            assert row["totals"]["input_tokens"] == 300
        finally:
            await gateway.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("risk", ["unknown", "high"])
async def test_risk_gate_holds_before_scout_or_worker(
    search: RepositorySearch, risk: str
) -> None:
    with OfflineEndpoint() as endpoint:
        gateway = OpenAICompatible(
            EndpointConfig(base_url=endpoint.base_url, api_key="test")
        )
        try:
            harness = build_harness(gateway, search, "fixture-worker", "fixture-scout")
            result = await harness.run(task(risk=risk), mode="active")
            assert result.record["outcome"]["executed_route"] == "human_review"
            assert result.output is None and endpoint.requests == []
        finally:
            await gateway.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("approved", [True, False])
async def test_authenticated_host_approval_is_bound_to_decision(
    search: RepositorySearch, approved: bool
) -> None:
    with OfflineEndpoint() as endpoint:
        gateway = OpenAICompatible(
            EndpointConfig(base_url=endpoint.base_url, api_key="test")
        )
        try:
            harness = build_harness(gateway, search, "fixture-worker")
            harness.approve = lambda work, decision: Approval(
                decision_id=decision.decision_id,
                approved=approved,
                route="local_search",
                actor="host-authenticated-reviewer",
                reason="Reviewed this task",
            )
            result = await harness.run(task(risk="high"), mode="active")
            assert result.record["outcome"]["completed"] is approved
            assert result.record["outcome"]["human_overrides"][0]["action"] == (
                "approve" if approved else "deny"
            )
            assert endpoint.requests == []
        finally:
            await gateway.aclose()


@pytest.mark.asyncio
async def test_stale_approval_fails_closed_and_records_failure(
    search: RepositorySearch,
) -> None:
    with OfflineEndpoint() as endpoint:
        gateway = OpenAICompatible(
            EndpointConfig(base_url=endpoint.base_url, api_key="test")
        )
        try:
            harness = build_harness(gateway, search, "fixture-worker")
            harness.approve = lambda work, decision: Approval(
                decision_id="stale-decision",
                approved=True,
                route="local_search",
                actor="reviewer",
                reason="Wrong decision",
            )
            result = await harness.run(task(risk="high"), mode="active")
            assert result.record["outcome"]["executed_route"] == "human_review"
            assert result.error_type == "ValueError" and endpoint.requests == []
        finally:
            await gateway.aclose()


@pytest.mark.asyncio
async def test_concurrent_tasks_keep_usage_separate(search: RepositorySearch) -> None:
    with OfflineEndpoint() as endpoint:
        gateway = OpenAICompatible(
            EndpointConfig(
                base_url=endpoint.base_url,
                api_key="test",
                provider_cost_field="usage.cost",
            )
        )
        try:
            harness = build_harness(gateway, search, "fixture-worker")
            runs = await asyncio.gather(
                *(harness.run(task(f"task-{i}")) for i in range(3))
            )
            assert len(endpoint.requests) == 6
            assert all(len(run.record["outcome"]["worker_calls"]) == 2 for run in runs)
            assert all(run.record["totals"]["cost_usd"] == 0.002 for run in runs)
        finally:
            await gateway.aclose()


@pytest.mark.asyncio
async def test_verification_failure_is_visible_alongside_real_cost(
    search: RepositorySearch,
) -> None:
    with OfflineEndpoint() as endpoint:
        gateway = OpenAICompatible(
            EndpointConfig(
                base_url=endpoint.base_url,
                api_key="test",
                provider_cost_field="usage.cost",
            )
        )
        try:
            harness = build_harness(gateway, search, "fixture-worker")
            harness.verify = lambda work, output: Verification(
                passed=False, quality_score=0
            )
            result = await harness.run(task())
            assert result.record["outcome"]["verification"] == "failed"
            assert result.record["outcome"]["completed"] is False
            assert result.record["totals"]["cost_usd"] == 0.002
        finally:
            await gateway.aclose()


def test_search_excludes_secret_hidden_and_unregistered_file_types(
    search: RepositorySearch,
) -> None:
    hits = search.search()["matches"]
    assert len(hits) == 1 and hits[0]["path"] == "README.md"
