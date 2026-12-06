"""
Purpose: Meters compatible HTTP requests for both direct calls and agent SDK loops.
Why it exists: SDK summaries can hide missing usage or collapse failed retries.
How it works: Buffers non-streaming responses and records metadata for each attempt.
"""

import json
from time import perf_counter
from typing import Any

import httpx

from capability_arbitrator.adapters.config import EndpointConfig
from capability_arbitrator.adapters.metering import add_call, read_usage
from capability_arbitrator.models import Usage


def _record(
    config: EndpointConfig,
    request: httpx.Request,
    response: httpx.Response | None,
    start: float,
) -> None:
    """Read usage privately; request text and credentials never enter the ledger."""
    try:
        requested = json.loads(request.content).get("model")
    except (ValueError, AttributeError):
        requested = None
    try:
        payload: Any = response.json() if response is not None else {}
    except (ValueError, httpx.ResponseNotRead):
        payload = {}
    payload = payload if isinstance(payload, dict) else {}
    headers = dict(response.headers) if response is not None else {}
    status = response.status_code if response is not None else None
    latency = (perf_counter() - start) * 1000
    try:
        usage = read_usage(config, payload, headers, requested, status, latency)
    except (ValueError, TypeError, AttributeError):
        usage = Usage(http_status=status, latency_ms=latency)
    add_call(usage)


class MeteredTransport(httpx.BaseTransport):
    """Wrap a real or test transport without changing the API contract."""

    def __init__(self, config: EndpointConfig, inner: httpx.BaseTransport) -> None:
        self.config, self.inner = config, inner

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        start, response = perf_counter(), None
        try:
            response = self.inner.handle_request(request)
            response.read()
            return response
        finally:
            _record(self.config, request, response, start)

    def close(self) -> None:
        self.inner.close()


class MeteredAsyncTransport(httpx.AsyncBaseTransport):
    """Keep async worker attempts in the same task-local capture context."""

    def __init__(self, config: EndpointConfig, inner: httpx.AsyncBaseTransport) -> None:
        self.config, self.inner = config, inner

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        start, response = perf_counter(), None
        try:
            response = await self.inner.handle_async_request(request)
            await response.aread()
            return response
        finally:
            _record(self.config, request, response, start)

    async def aclose(self) -> None:
        await self.inner.aclose()
