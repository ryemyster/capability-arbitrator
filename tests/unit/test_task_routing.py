"""
Purpose: Checks task-routing rules and host safety contracts without a model.
Why it exists: Deterministic mechanics need reliable coverage separate from evals.
How it works: Supplies bounded tasks, capability catalogs, and stub Scout adapters.
"""

import subprocess
import sys
from unittest.mock import Mock

import pytest
from pydantic import ValidationError

from capability_arbitrator import (
    Capability,
    ScoutFailure,
    ScoutResult,
    Task,
    Usage,
    arbitrate,
)


def task(**updates: object) -> Task:
    return Task(
        **{
            "task_id": "issue-42",
            "description": "Run a bounded check",
            "requirements": {"lint"},
            "risk": "low",
            **updates,
        }
    )


def cap(
    name: str = "linter", kind: str = "deterministic", **updates: object
) -> Capability:
    return Capability(
        **{
            "capability_id": name,
            "kind": kind,
            "satisfies": {"lint"},
            "description": "Host check",
            **updates,
        }
    )


@pytest.mark.parametrize(
    "requirement", ["lint", "format", "tests", "arithmetic", "search"]
)
def test_unique_deterministic_match_skips_scout(requirement: str) -> None:
    scout = Mock(side_effect=AssertionError("Scout must not run"))
    work = task(requirements={requirement})
    tools = [
        cap(satisfies={requirement}),
        cap("reasoner", "llm", satisfies={requirement}),
    ]
    result = arbitrate(work, tools, mode="active", scout=scout)
    assert (result.route, result.capability_id, result.source) == (
        "capability",
        "linter",
        "rules",
    )
    assert result.scout_calls == ()
    scout.assert_not_called()


def test_shadow_observes_recommendation_but_retains_host_flow() -> None:
    result = arbitrate(task(), [cap()])
    assert (result.mode, result.route, result.capability_id) == (
        "shadow",
        "existing_agent",
        None,
    )
    assert result.recommended_capability == "linter"


@pytest.mark.parametrize(
    "updates",
    [{"risk": "high"}, {"risk": "unknown"}, {"externally_consequential": True}],
)
@pytest.mark.parametrize("mode", ["shadow", "active"])
def test_risk_gate_precedes_scout_and_worker_selection(
    updates: dict, mode: str
) -> None:
    scout = Mock()
    result = arbitrate(task(**updates), [cap(), cap("other")], mode=mode, scout=scout)
    assert result.route == "human_review"
    assert result.scout_calls == ()
    scout.assert_not_called()


def test_omitted_risk_is_unknown_and_requires_review() -> None:
    work = Task(task_id="unclassified", description="Do work", requirements={"lint"})
    assert arbitrate(work, [cap()]).route == "human_review"


def test_capability_can_require_approval_even_for_low_risk_task() -> None:
    result = arbitrate(task(), [cap(requires_approval=True)], mode="active")
    assert result.route == "human_review"
    assert result.capability_id is None


@pytest.mark.parametrize(
    "tools",
    [
        [],
        [cap(available=False)],
        [cap(satisfies={"tests"})],
        [cap(), cap()],
        [cap(), cap("other")],
    ],
)
def test_unavailable_missing_duplicate_or_ambiguous_catalog_falls_back(
    tools: list,
) -> None:
    result = arbitrate(task(), tools, mode="active")
    assert (result.route, result.source) == ("existing_agent", "fallback")


def test_requires_all_requirements_and_never_selects_partial_tool() -> None:
    tools = [cap(), cap("complete", "llm", satisfies={"lint", "explain"})]
    result = arbitrate(task(requirements={"lint", "explain"}), tools, mode="active")
    assert result.capability_id == "complete"
    assert result.scout_calls == ()


def test_scout_sees_only_available_complete_preferred_matches() -> None:
    first, second = cap("one"), cap("two")
    scout = Mock(
        return_value=ScoutResult(
            capability_id="two", confidence=0.9, rationale="Better fit"
        )
    )
    tools = [
        first,
        second,
        cap("offline", available=False),
        cap("partial", satisfies={"tests"}),
        cap("llm", "llm"),
    ]
    result = arbitrate(task(), tools, mode="active", scout=scout)
    assert (result.capability_id, result.source) == ("two", "scout")
    assert scout.call_args.args[1] == (first, second)
    assert result.scout_calls == (Usage(),)


@pytest.mark.parametrize(
    "selected,confidence", [("two", 0.3), ("not-registered", 0.99)]
)
def test_untrusted_scout_selection_falls_back_and_retains_usage(
    selected: str, confidence: float
) -> None:
    usage = Usage(input_tokens=20, output_tokens=5, token_source="measured")
    scout = Mock(
        return_value=ScoutResult(
            capability_id=selected,
            confidence=confidence,
            rationale="Suggestion",
            calls=(Usage(), usage),
            retries=1,
        )
    )
    result = arbitrate(task(), [cap("one"), cap("two")], scout=scout, mode="active")
    assert result.route == "existing_agent"
    assert result.scout_calls == (Usage(), usage)
    assert result.scout_retries == 1
    assert result.scout_capability_id == selected
    assert result.scout_rationale == "Suggestion"


@pytest.mark.parametrize("result", [None, {"capability_id": "one"}, "one"])
def test_malformed_scout_output_is_unknown_usage_not_free(result: object) -> None:
    decision = arbitrate(
        task(), [cap("one"), cap("two")], scout=Mock(return_value=result)
    )
    assert decision.route == "existing_agent"
    assert decision.scout_calls == (Usage(),)
    assert decision.scout_retries is None


def test_scout_exception_preserves_safe_fallback_without_leaking_error_text() -> None:
    decision = arbitrate(
        task(),
        [cap("one"), cap("two")],
        scout=Mock(side_effect=TimeoutError("private payload")),
    )
    assert decision.route == "existing_agent"
    assert "private payload" not in decision.model_dump_json()
    assert decision.scout_calls[0].cost_usd is None


def test_scout_adapter_can_preserve_usage_after_classification_failure() -> None:
    calls = (Usage(input_tokens=7, output_tokens=3, token_source="measured"), Usage())
    failed = ScoutFailure(calls=calls, retries=1)
    result = arbitrate(task(), [cap("one"), cap("two")], scout=Mock(side_effect=failed))
    assert result.route == "existing_agent"
    assert result.scout_calls == calls
    assert result.scout_retries == 1


def test_failure_with_unreported_attempts_cannot_claim_complete_usage() -> None:
    usage = Usage(input_tokens=7, output_tokens=3, token_source="measured")
    assert ScoutFailure(calls=(usage,), retries=1).calls == (usage, Usage())
    assert ScoutFailure(calls=(usage,)).calls == (usage, Usage())


def test_scout_cannot_claim_it_is_free_deterministic_work_or_omit_retries() -> None:
    for fields in ({"calls": (Usage.no_model(),)}, {"retries": 1}):
        with pytest.raises(ValidationError):
            ScoutResult(capability_id="one", confidence=0.9, rationale="Fit", **fields)


@pytest.mark.parametrize("threshold", [float("nan"), float("inf"), -1, 2])
def test_invalid_threshold_cannot_enable_routing(threshold: float) -> None:
    with pytest.raises(ValueError):
        arbitrate(task(), [cap()], confidence_threshold=threshold)


def test_task_api_does_not_import_adk_or_configure_tools() -> None:
    code = "from capability_arbitrator import arbitrate; import sys; assert 'app.agent' not in sys.modules; assert 'google.adk' not in sys.modules"
    subprocess.run([sys.executable, "-c", code], check=True)


@pytest.mark.parametrize(
    "updates",
    [
        {"requirements": set()},
        {"risk": "lo"},
        {"externally_consequential": "false"},
        {"extra": True},
    ],
)
def test_bad_host_task_metadata_is_rejected(updates: dict) -> None:
    with pytest.raises(ValidationError):
        task(**updates)
