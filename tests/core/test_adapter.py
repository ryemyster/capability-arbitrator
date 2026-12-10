"""
Purpose: Exercises compatible clients, retries, and usage without a paid provider.
Why it exists: Adapter correctness must not depend on live model output or billing.
How it works: Sends actual SDK requests through a controlled HTTP transport.
"""

import json

import httpx
import pytest

from capability_arbitrator import Capability, Task, arbitrate
from capability_arbitrator.adapters.openai import CompletionFailure, OpenAICompatible

from .helpers import config, reply


def test_endpoint_auth_model_limits_and_secret_redaction() -> None:
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=reply())

    gateway = OpenAICompatible(
        config(timeout_seconds=7, max_output_tokens=33),
        transport=httpx.MockTransport(handler),
    )
    try:
        result = gateway.complete(
            model="worker-a", messages=[{"role": "user", "content": "bounded work"}]
        )
        assert result.text == "done"
        assert seen[0].url == "https://compatible.example/v1/chat/completions"
        assert seen[0].headers["authorization"] == "Bearer private-test-key"
        assert seen[0].extensions["timeout"]["read"] == 7
        assert json.loads(seen[0].content)["max_completion_tokens"] == 33
        assert result.calls[0].cost_usd == 0.02
        assert result.calls[0].cached_input_tokens == 10
        assert result.calls[0].reasoning_output_tokens == 5
        assert "private-test-key" not in repr(
            gateway.config
        ) + gateway.config.model_dump_json() + repr(result.calls)
    finally:
        gateway.close()


def test_retry_attempts_include_error_response_usage_once() -> None:
    statuses = [429, 500, 200]
    gateway = OpenAICompatible(
        config(max_retries=2),
        transport=httpx.MockTransport(
            lambda request: httpx.Response(statuses.pop(0), json=reply())
        ),
    )
    try:
        result = gateway.complete(model="worker-a", messages=[])
        assert result.retries == 2
        assert [u.http_status for u in result.calls] == [429, 500, 200]
        assert sum(u.cost_usd for u in result.calls) == pytest.approx(0.06)
    finally:
        gateway.close()


def test_timeout_is_unknown_billing_and_retry_limit_is_respected() -> None:
    attempts = []

    def timeout(request: httpx.Request) -> httpx.Response:
        attempts.append(request)
        raise httpx.ReadTimeout("private provider diagnostic", request=request)

    gateway = OpenAICompatible(
        config(max_retries=1), transport=httpx.MockTransport(timeout)
    )
    with pytest.raises(CompletionFailure) as failure:
        gateway.complete(model="worker-a", messages=[])
    gateway.close()
    assert len(attempts) == len(failure.value.calls) == 2
    assert failure.value.retries == 1
    assert all(call.cost_usd is None for call in failure.value.calls)
    assert "private provider diagnostic" not in str(failure.value)


@pytest.mark.parametrize("status", [400, 401, 403])
def test_client_errors_are_not_retried(status: int) -> None:
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(status, json={"error": {"message": "bad request"}})

    gateway = OpenAICompatible(
        config(max_retries=3), transport=httpx.MockTransport(handler)
    )
    with pytest.raises(CompletionFailure) as failure:
        gateway.complete(model="worker-a", messages=[])
    gateway.close()
    assert len(seen) == 1
    assert failure.value.retries == 0
    assert failure.value.calls[0].cost_usd is None


@pytest.mark.parametrize(
    "text",
    [
        "bad JSON",
        '{"capability_id":"missing","confidence":.9}',
        '{"capability_id":"one","confidence":0.1,"rationale":"Uncertain"}',
    ],
)
def test_bad_scout_choices_retain_billing_and_fall_back(text: str) -> None:
    gateway = OpenAICompatible(
        config(),
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json=reply(text))
        ),
    )
    task = Task(
        task_id="task",
        description="Explain the result",
        requirements={"reasoning"},
        risk="low",
    )
    caps = [
        Capability(
            capability_id=name, kind="llm", satisfies={"reasoning"}, description=name
        )
        for name in ("one", "two")
    ]
    decision = arbitrate(task, caps, mode="active", scout=gateway.scout("scout-model"))
    gateway.close()
    assert decision.route == "existing_agent"
    assert decision.scout_calls[0].cost_usd == 0.02


def test_scout_uses_explicit_eligible_schema_and_keeps_its_usage() -> None:
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(
            200,
            json=reply('{"capability_id":"two","confidence":0.99,"rationale":"Fits"}'),
        )

    gateway = OpenAICompatible(config(), transport=httpx.MockTransport(handler))
    caps = [
        Capability(
            capability_id=name, kind="llm", satisfies={"reasoning"}, description=name
        )
        for name in ("one", "two")
    ]
    task = Task(
        task_id="task",
        description="Explain a bounded result",
        requirements={"reasoning"},
        risk="low",
    )
    decision = arbitrate(task, caps, mode="active", scout=gateway.scout("scout-model"))
    gateway.close()
    assert decision.capability_id == "two"
    assert seen[0]["model"] == "scout-model"
    assert seen[0]["response_format"]["json_schema"]["schema"]["properties"][
        "capability_id"
    ]["enum"] == ["one", "two"]
    assert decision.scout_calls[0].input_tokens == 100


def test_unknown_risk_and_unique_deterministic_match_never_contact_api() -> None:
    def unexpected(request: httpx.Request) -> httpx.Response:
        raise AssertionError("No network request expected")

    gateway = OpenAICompatible(config(), transport=httpx.MockTransport(unexpected))
    cap = Capability(
        capability_id="check",
        kind="deterministic",
        satisfies={"lint"},
        description="lint",
    )
    for risk, expected in [
        ("unknown", "human_review"),
        ("high", "human_review"),
        ("low", "capability"),
    ]:
        task = Task(
            task_id="task", description="Lint", requirements={"lint"}, risk=risk
        )
        assert (
            arbitrate(task, [cap], mode="active", scout=gateway.scout("scout")).route
            == expected
        )
    gateway.close()
