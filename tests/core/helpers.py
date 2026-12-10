"""
Purpose: Supplies labeled synthetic API data to adoption checks.
Why it exists: Shared fixtures keep compatibility and billing tests consistent.
How it works: Builds explicit endpoint settings and non-billable fixture replies.
"""

from capability_arbitrator.adapters.config import EndpointConfig


def config(**updates: object) -> EndpointConfig:
    return EndpointConfig(
        **{
            "base_url": "https://compatible.example/v1",
            "api_key": "private-test-key",
            "provider_cost_field": "usage.cost",
            "retry_delay_seconds": 0,
            **updates,
        }
    )


def reply(text: str = "done", **updates: object) -> dict:
    return {
        "id": "test-call",
        "object": "chat.completion",
        "created": 0,
        "model": "worker-a",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": text},
                "finish_reason": "stop",
            }
        ],
        "usage": {
            "prompt_tokens": 100,
            "completion_tokens": 20,
            "cost": 0.02,
            "prompt_tokens_details": {"cached_tokens": 10},
            "completion_tokens_details": {"reasoning_tokens": 5},
        },
        **updates,
    }
