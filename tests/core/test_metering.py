"""
Purpose: Supplies labeled synthetic API data to adoption checks.
Why it exists: Shared fixtures keep compatibility and billing tests consistent.
How it works: Builds explicit endpoint settings and non-billable fixture replies.
"""

import httpx
import pytest
from pydantic import ValidationError

from capability_arbitrator.adapters.metering import capture_calls, read_usage
from capability_arbitrator.adapters.openai import OpenAICompatible

from .helpers import config, reply


def test_cached_and_reasoning_details_are_subsets_and_prices_are_explicit() -> None:
    rates = {
        "worker-a": {
            "reference": "synthetic-price-fixture-2026",
            "input_per_million": 2,
            "output_per_million": 4,
            "cached_input_per_million": 0.5,
        }
    }
    usage = read_usage(
        config(provider_cost_field=None, rates=rates), reply(), {}, "alias", 200, 2
    )
    assert usage.cost_source == "configured"
    assert usage.cost_usd == pytest.approx((90 * 2 + 10 * 0.5 + 20 * 4) / 1e6)
    assert usage.input_tokens == 100 and usage.output_tokens == 20
    assert usage.reasoning_output_tokens == 5
    mismatch = read_usage(
        config(provider_cost_field=None, rates=rates),
        reply(model="unknown-backend"),
        {},
        "worker-a",
        200,
        1,
    )
    assert mismatch.cost_usd is None


@pytest.mark.parametrize(
    "raw",
    [
        None,
        {},
        {"prompt_tokens": 10},
        {"prompt_tokens": True, "completion_tokens": 1},
        "invalid",
    ],
)
def test_missing_or_invalid_usage_never_becomes_free(raw: object) -> None:
    usage = read_usage(config(), reply(usage=raw), {}, "worker-a", 200, 1)
    assert usage.input_tokens is None and usage.output_tokens is None
    assert usage.cost_usd is None


def test_requested_alias_without_reported_model_is_not_used_to_guess_price() -> None:
    payload = reply()
    payload.pop("model")
    rates = {
        "worker-a": {
            "reference": "synthetic",
            "input_per_million": 2,
            "output_per_million": 4,
            "cached_input_per_million": 0.5,
        }
    }
    usage = read_usage(
        config(provider_cost_field=None, rates=rates), payload, {}, "worker-a", 200, 1
    )
    assert usage.requested_model == "worker-a" and usage.reported_model is None
    assert usage.cost_usd is None


def test_provider_cost_is_opt_in_can_come_from_headers_and_needs_no_token_guess() -> (
    None
):
    assert (
        read_usage(config(provider_cost_field=None), reply(), {}, None, 200, 1).cost_usd
        is None
    )
    usage = read_usage(
        config(provider_cost_field=None, provider_cost_header="X-Proxy-Cost"),
        reply(usage=None),
        {"x-proxy-cost": "0.003"},
        "worker-a",
        200,
        1,
    )
    assert usage.cost_usd == 0.003 and usage.input_tokens is None
    assert usage.cost_source == "provider"


def test_invalid_provider_cost_does_not_silently_fall_back_to_estimates() -> None:
    payload = reply()
    payload["usage"]["cost"] = -1
    assert read_usage(config(), payload, {}, "worker-a", 200, 1).cost_usd is None


def test_nested_captures_include_each_attempt_once_in_each_stage() -> None:
    gateway = OpenAICompatible(
        config(),
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json=reply())
        ),
    )
    with capture_calls() as outer:
        result = gateway.complete(model="worker-a", messages=[])
    gateway.close()
    assert tuple(outer.calls) == result.calls
    assert len(outer.calls) == 1


@pytest.mark.parametrize(
    "settings",
    [
        {"base_url": "https://user:password@example.com/v1"},
        {"base_url": "https://example.com/v1?key=secret"},
        {"base_url": "file:///tmp/data"},
        {"api_key": ""},
        {"timeout_seconds": 0},
        {"max_retries": 4},
    ],
)
def test_invalid_configuration_is_rejected_without_secret_values(
    settings: dict,
) -> None:
    with pytest.raises(ValidationError) as error:
        config(**settings)
    assert "private-test-key" not in str(error.value)
