"""
Purpose: Checks SDK retry and verifier billing coverage.
Why it exists: Completion and downstream charges must be recorded together.
How it works: Uses real runner calls and labeled transport fixtures.
"""

import json

import httpx
import pytest

from capability_arbitrator.adapters.config import EndpointConfig
from capability_arbitrator.adapters.openai import OpenAICompatible
from capability_arbitrator.examples.fixture import OfflineEndpoint, _fixture_message
from capability_arbitrator.examples.repository_search import build_harness
from capability_arbitrator.examples.search_tool import RepositorySearch
from capability_arbitrator.integrations.agents import Verification

from .helpers import reply
from .test_agents_harness import search as search
from .test_agents_harness import task


@pytest.mark.asyncio
async def test_verifier_model_call_is_counted_separately(
    search: RepositorySearch,
) -> None:
    with OfflineEndpoint() as endpoint:
        gateway = OpenAICompatible(
            EndpointConfig(
                base_url=endpoint.base_url,
                api_key="test",
                provider_cost_field="usage.cost",
            ),
            transport=httpx.MockTransport(
                lambda request: httpx.Response(200, json=reply("verified"))
            ),
        )
        try:
            harness = build_harness(gateway, search, "fixture-worker")

            def verify(work: object, output: str) -> Verification:
                result = gateway.complete(
                    model="verifier", messages=[{"role": "user", "content": "Verify"}]
                )
                return Verification(passed=result.text == "verified")

            harness.verify = verify
            result = await harness.run(task())
            assert len(result.record["outcome"]["worker_calls"]) == 2
            assert len(result.record["outcome"]["verification_calls"]) == 1
            assert result.record["totals"]["cost_usd"] == pytest.approx(0.022)
        finally:
            await gateway.aclose()


@pytest.mark.asyncio
async def test_undeclared_verifier_usage_stays_unknown(
    search: RepositorySearch,
) -> None:
    with OfflineEndpoint() as endpoint:
        gateway = OpenAICompatible(
            EndpointConfig(base_url=endpoint.base_url, api_key="test")
        )
        try:
            harness = build_harness(gateway, search, "fixture-worker")
            harness.verification_is_deterministic = False
            result = await harness.run(task(), mode="active")
            assert result.record["outcome"]["verification"] == "passed"
            assert result.record["totals"]["cost_usd"] is None
        finally:
            await gateway.aclose()


@pytest.mark.asyncio
async def test_malformed_verification_retains_billed_worker_attempts(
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
            harness.verify = lambda work, output: True
            result = await harness.run(task())
            assert result.record["outcome"]["verification"] == "failed"
            assert result.record["totals"]["cost_usd"] == 0.002
            assert result.error_type == "ValidationError"
        finally:
            await gateway.aclose()


@pytest.mark.asyncio
async def test_sdk_retry_is_metered_even_when_failed_attempt_has_no_usage(
    search: RepositorySearch,
) -> None:
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        requests.append(payload)
        if len(requests) == 1:
            return httpx.Response(500, json={"error": {"message": "Fixture failure"}})
        return httpx.Response(
            200,
            json={
                "id": f"fixture-{len(requests)}",
                "object": "chat.completion",
                "created": 0,
                "model": payload["model"],
                "choices": [
                    {
                        "index": 0,
                        "message": _fixture_message(payload),
                        "finish_reason": "stop",
                    }
                ],
                "usage": {
                    "prompt_tokens": 20,
                    "completion_tokens": 10,
                    "total_tokens": 30,
                    "cost": 0.01,
                },
            },
        )

    gateway = OpenAICompatible(
        EndpointConfig(
            base_url="https://fixture.example/v1",
            api_key="test",
            max_retries=1,
            retry_delay_seconds=0,
            provider_cost_field="usage.cost",
        ),
        async_transport=httpx.MockTransport(handler),
    )
    try:
        harness = build_harness(gateway, search, "fixture-worker")
        result = await harness.run(task())
        assert result.record["outcome"]["completed"] is True, (
            result.error_type,
            result.record["outcome"]["worker_calls"],
        )
        assert result.record["outcome"]["retries"] == 1
        assert len(result.record["outcome"]["worker_calls"]) == 3
        assert result.record["totals"]["cost_usd"] is None
    finally:
        await gateway.aclose()
