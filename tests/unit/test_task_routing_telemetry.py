"""
Purpose: Checks full-call accounting, unknown costs, and paired comparisons.
Why it exists: Token reductions cannot stand in for verified end-to-end savings.
How it works: Uses labeled synthetic prices and temporary telemetry destinations.
"""

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import Mock

import pytest
from pydantic import ValidationError

from capability_arbitrator import (
    Capability,
    HumanOverride,
    Outcome,
    ScoutResult,
    Task,
    Usage,
    arbitrate,
    compare_pairs,
    record_run,
)


def priced(cost: float, tokens: int = 10) -> Usage:
    return Usage(
        input_tokens=tokens,
        output_tokens=2,
        cost_usd=cost,
        token_source="measured",
        cost_source="configured",
        model="test-fixture",
        pricing_reference="synthetic-test-prices",
    )


def decision() -> object:
    work = Task(
        task_id="paired-1",
        description="Bounded task",
        requirements={"reason"},
        risk="low",
    )
    caps = [
        Capability(
            capability_id=name, kind="llm", satisfies={"reason"}, description=name
        )
        for name in ("worker-a", "worker-b")
    ]
    scout = Mock(
        return_value=ScoutResult(
            capability_id="worker-a",
            confidence=0.95,
            rationale="Fit",
            calls=(priced(0.2), priced(0.3)),
            retries=1,
        )
    )
    return arbitrate(work, caps, mode="active", scout=scout)


def outcome(**updates: object) -> Outcome:
    return Outcome(
        **{
            "executed_route": "worker-a",
            "completed": True,
            "verification": "passed",
            "quality_score": 1,
            "latency_ms": 1000,
            "retries": 1,
            "worker_calls": (priced(0.4), priced(0.5)),
            "verification_calls": (priced(0.1),),
            "other_cost_usd": 0,
            "other_cost_reference": "Synthetic test fixture: no other charges",
            **updates,
        }
    )


def test_totals_include_scout_worker_retry_and_verifier_calls(tmp_path: Path) -> None:
    row = record_run(
        "paired-1",
        outcome(),
        cohort="candidate",
        decision=decision(),
        path=tmp_path / "runs.jsonl",
    )
    assert row["totals"]["cost_usd"] == pytest.approx(1.5)
    assert row["totals"]["input_tokens"] == 50
    assert row["totals"]["output_tokens"] == 10
    assert json.loads((tmp_path / "runs.jsonl").read_text()) == row
    assert "description" not in row["decision"]


def test_missing_worker_usage_keeps_total_unknown_even_when_scout_is_priced() -> None:
    row = record_run(
        "paired-1",
        outcome(worker_calls=(Usage(),)),
        cohort="candidate",
        decision=decision(),
    )
    assert row["totals"]["input_tokens"] is None
    assert row["totals"]["output_tokens"] is None
    assert row["totals"]["model_cost_usd"] is None
    assert row["totals"]["cost_usd"] is None


def test_measured_tokens_without_pricing_do_not_become_cost_savings() -> None:
    unknown_price = Usage(input_tokens=3, output_tokens=1, token_source="measured")
    row = record_run(
        "baseline", outcome(worker_calls=(unknown_price,)), cohort="baseline"
    )
    assert row["totals"]["input_tokens"] == 13
    assert row["totals"]["cost_usd"] is None


def test_actual_zero_model_usage_is_zero() -> None:
    row = record_run(
        "baseline",
        outcome(
            worker_calls=(Usage.no_model(),), verification_calls=(Usage.no_model(),)
        ),
        cohort="baseline",
    )
    assert all(value == 0 for value in row["totals"].values())


def test_total_charges_include_other_tools_and_preserve_unknowns() -> None:
    row = record_run(
        "paired-1",
        outcome(other_cost_usd=0.25),
        cohort="candidate",
        decision=decision(),
    )
    assert row["totals"]["cost_usd"] == pytest.approx(1.75)
    unknown = record_run(
        "baseline",
        outcome(other_cost_usd=None, other_cost_reference=None),
        cohort="baseline",
    )
    assert unknown["totals"]["model_cost_usd"] == pytest.approx(1)
    assert unknown["totals"]["cost_usd"] is None


def test_pair_comparison_can_show_higher_cost_despite_fewer_worker_tokens() -> None:
    baseline = record_run(
        "paired-1", outcome(worker_calls=(priced(0.2, 100),)), cohort="baseline"
    )
    candidate = record_run(
        "paired-1", outcome(), cohort="candidate", decision=decision()
    )
    compared = compare_pairs([baseline, candidate])
    assert compared["paired_tasks"] == 1
    assert compared["cost_delta_usd"] == pytest.approx(1.2)
    assert compared["baseline"]["completed"] == compared["candidate"]["completed"] == 1


def test_unknown_pair_cost_is_not_silently_dropped() -> None:
    baseline = record_run(
        "paired-1", outcome(worker_calls=(Usage(),)), cohort="baseline"
    )
    candidate = record_run(
        "paired-1",
        outcome(completed=False, verification="failed", quality_score=0),
        cohort="candidate",
        decision=decision(),
    )
    compared = compare_pairs([baseline, candidate])
    assert compared["cost_delta_usd"] is None
    assert compared["baseline"]["priced_tasks"] == 0
    assert compared["candidate"]["completed"] == 0
    assert compared["candidate"]["verification_passed"] == 0


def test_comparison_does_not_count_shadow_as_alternative_execution() -> None:
    baseline = record_run("paired-1", outcome(), cohort="baseline")
    assert compare_pairs([baseline])["paired_tasks"] == 0
    assert compare_pairs([])["cost_delta_usd"] is None
    with pytest.raises(ValueError, match="unique task IDs"):
        compare_pairs([baseline, baseline])


def test_record_correlates_task_cohort_and_end_to_end_latency() -> None:
    route = decision()
    for kwargs in (
        {"task_id": "wrong", "cohort": "candidate"},
        {"task_id": "paired-1", "cohort": "baseline"},
        {"task_id": "paired-1", "cohort": "shadow"},
    ):
        with pytest.raises(ValueError):
            record_run(outcome=outcome(), decision=route, **kwargs)
    with pytest.raises(ValueError, match="routing time"):
        record_run(
            "paired-1", outcome(latency_ms=0), cohort="candidate", decision=route
        )


def test_human_override_is_recorded_with_actual_route_and_reason() -> None:
    override = HumanOverride(
        action="reroute",
        from_route="worker-a",
        to_route="existing_agent",
        reason="Operator chose baseline",
        actor="reviewer-42",
    )
    row = record_run(
        "paired-1",
        outcome(executed_route="existing_agent", human_overrides=(override,)),
        cohort="candidate",
        decision=decision(),
    )
    assert row["outcome"]["human_overrides"][0]["reason"] == "Operator chose baseline"
    assert row["outcome"]["executed_route"] == "existing_agent"


def test_parallel_local_writes_remain_complete_json_lines(tmp_path: Path) -> None:
    path = tmp_path / "runs.jsonl"

    def write(index: int) -> None:
        record_run(f"run-{index}", outcome(), cohort="baseline", path=path)

    with ThreadPoolExecutor(max_workers=4) as executor:
        list(executor.map(write, range(12)))
    assert {json.loads(line)["task_id"] for line in path.read_text().splitlines()} == {
        f"run-{index}" for index in range(12)
    }


@pytest.mark.parametrize(
    "fields",
    [
        {"input_tokens": -1},
        {"cost_usd": float("nan")},
        {"cost_usd": 0},
        {"input_tokens": 4},
        {"cost_source": "configured", "cost_usd": 1},
        {"cost_source": "no_model", "cost_usd": 0},
    ],
)
def test_invalid_usage_cannot_masquerade_as_known_cost(fields: dict) -> None:
    with pytest.raises(ValidationError):
        Usage(**fields)


def test_verification_usage_is_required_when_a_check_runs() -> None:
    with pytest.raises(ValidationError, match="verifier usage"):
        outcome(verification_calls=())
