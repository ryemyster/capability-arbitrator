"""
Purpose: Gives model attempts one bounded, observable retry policy.
Why it exists: Hidden SDK retries would make the usage ledger incomplete.
How it works: Retries only connection, timeout, rate-limit, and server failures.
"""

import asyncio
import time
from collections.abc import Awaitable, Callable
from typing import TypeVar

from openai import APIConnectionError, APIStatusError

from capability_arbitrator.adapters.config import EndpointConfig
from capability_arbitrator.adapters.metering import add_retry

T = TypeVar("T")


def retryable(error: Exception) -> bool:
    """Never retry malformed replies, authentication, or unsupported parameters."""
    return isinstance(error, APIConnectionError) or (
        isinstance(error, APIStatusError)
        and (error.status_code == 429 or error.status_code >= 500)
    )


def run_with_retries(config: EndpointConfig, call: Callable[[], T]) -> T:
    """Each HTTP attempt is independently captured by the metered transport."""
    for attempt in range(config.max_retries + 1):
        try:
            return call()
        except Exception as error:
            if not retryable(error) or attempt == config.max_retries:
                raise
            add_retry()
            time.sleep(config.retry_delay_seconds * 2**attempt)
    raise AssertionError("Unreachable retry state")


async def run_with_retries_async(
    config: EndpointConfig, call: Callable[[], Awaitable[T]]
) -> T:
    """Retry the model call, never replay the whole agent or its tool actions."""
    for attempt in range(config.max_retries + 1):
        try:
            return await call()
        except Exception as error:
            if not retryable(error) or attempt == config.max_retries:
                raise
            add_retry()
            await asyncio.sleep(config.retry_delay_seconds * 2**attempt)
    raise AssertionError("Unreachable retry state")
