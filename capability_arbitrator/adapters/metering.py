"""
Purpose: Translates compatible API responses into honest per-attempt usage.
Why it exists: Provider totals, configured prices, and unknown costs must stay distinct.
How it works: Reads raw counters and optional USD fields without logging message bodies.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from decimal import Decimal
from math import isfinite
from typing import Any

from capability_arbitrator.adapters.config import EndpointConfig
from capability_arbitrator.models import Usage


@dataclass
class CallLog:
    """One task stage's calls; a fresh context isolates concurrent host runs."""

    calls: list[Usage] = field(default_factory=list)
    retries: int = 0
    parent: "CallLog | None" = None


_active_log: ContextVar[CallLog | None] = ContextVar(
    "compatible_api_calls", default=None
)


@contextmanager
def capture_calls() -> Iterator[CallLog]:
    """Capture worker or verifier attempts across SDK task boundaries."""
    log = CallLog(parent=_active_log.get())
    token = _active_log.set(log)
    try:
        yield log
    finally:
        _active_log.reset(token)


def add_call(usage: Usage) -> None:
    """Record once at the HTTP boundary, including failed attempts."""
    log = _active_log.get()
    while log is not None:
        log.calls.append(usage)
        log = log.parent


def add_retry() -> None:
    """Count additional attempts, not normal tool-loop model calls."""
    log = _active_log.get()
    while log is not None:
        log.retries += 1
        log = log.parent


def _counter(value: Any) -> int | None:
    """Do not coerce booleans, negative values, or absent usage into zero."""
    return value if type(value) is int and value >= 0 else None


def _amount(value: Any) -> float | None:
    """Cost fields may be numeric strings; invalid amounts stay unknown."""
    try:
        result = float(value) if not isinstance(value, bool) else -1
        return result if isfinite(result) and result >= 0 else None
    except (ValueError, TypeError, OverflowError):
        return None


def _path(payload: dict[str, Any], path: str) -> Any:
    """Support explicit paths such as usage.cost without guessing their currency."""
    value: Any = payload
    for part in path.split("."):
        value = value.get(part) if isinstance(value, dict) else None
    return value


def _configured_cost(
    config: EndpointConfig, model: str | None, raw: dict[str, Any]
) -> tuple[float | None, str | None]:
    """Only calculate a text price when the exact model and all counters agree."""
    rates = config.rates.get(model or "")
    incoming, outgoing = (
        _counter(raw.get("prompt_tokens")),
        _counter(raw.get("completion_tokens")),
    )
    details = _details(raw, "prompt_tokens_details")
    cached = _counter(details.get("cached_tokens"))
    output_details = _details(raw, "completion_tokens_details")
    unsupported = (
        "audio_tokens",
        "accepted_prediction_tokens",
        "rejected_prediction_tokens",
    )
    if not rates or None in (incoming, outgoing, cached) or cached > incoming:
        return None, None
    if any(details.get(k, 0) or output_details.get(k, 0) for k in unsupported):
        return None, None
    if cached and rates.cached_input_per_million is None:
        return None, None
    total = (
        (incoming - cached) * Decimal(str(rates.input_per_million))
        + cached * Decimal(str(rates.cached_input_per_million or 0))
        + outgoing * Decimal(str(rates.output_per_million))
    ) / Decimal(1_000_000)
    return float(total), rates.reference


def _details(raw: dict[str, Any], name: str) -> dict[str, Any]:
    """An invalid detail object must not turn a request into a logging failure."""
    value = raw.get(name)
    return value if isinstance(value, dict) else {}


def _price(
    config: EndpointConfig,
    payload: dict[str, Any],
    headers: dict[str, str],
    model: str | None,
    raw: dict[str, Any],
) -> tuple[float | None, str, str | None]:
    """Only explicitly configured response fields are interpreted as provider USD."""
    reported = (
        _path(payload, config.provider_cost_field)
        if config.provider_cost_field
        else None
    )
    header = (
        config.provider_cost_header.lower() if config.provider_cost_header else None
    )
    if reported is None and header:
        reported = headers.get(header)
    if reported is not None and model:
        amount = _amount(reported)
        if amount is not None:
            return (
                amount,
                "provider",
                f"{config.base_url}: {config.provider_cost_field or header} (USD)",
            )
        return None, "unknown", None
    reported_model = payload.get("model")
    reported_model = reported_model if isinstance(reported_model, str) else None
    amount, reference = _configured_cost(config, reported_model, raw)
    return amount, "configured" if amount is not None else "unknown", reference


def read_usage(
    config: EndpointConfig,
    payload: dict[str, Any],
    headers: dict[str, str],
    requested_model: str | None,
    status: int | None,
    latency_ms: float,
) -> Usage:
    """Provider USD totals take priority; never double-count cached/reasoning subsets."""
    raw = payload.get("usage") or {}
    raw = raw if isinstance(raw, dict) else {}
    model = payload.get("model") or requested_model
    model = model if isinstance(model, str) and model.strip() else None
    incoming, outgoing = (
        _counter(raw.get("prompt_tokens")),
        _counter(raw.get("completion_tokens")),
    )
    measured = incoming is not None and outgoing is not None
    amount, source, reference = _price(config, payload, headers, model, raw)
    details, output_details = (
        _details(raw, "prompt_tokens_details"),
        _details(raw, "completion_tokens_details"),
    )
    request_id = payload.get("id") or headers.get("x-request-id")
    return Usage(
        input_tokens=incoming if measured else None,
        output_tokens=outgoing if measured else None,
        token_source="measured" if measured else "unknown",
        cost_usd=amount,
        cost_source=source,
        model=model,
        requested_model=requested_model
        if isinstance(requested_model, str) and requested_model.strip()
        else None,
        reported_model=payload.get("model")
        if isinstance(payload.get("model"), str) and payload["model"].strip()
        else None,
        pricing_reference=reference,
        cached_input_tokens=_counter(details.get("cached_tokens"))
        if isinstance(details, dict)
        else None,
        reasoning_output_tokens=_counter(output_details.get("reasoning_tokens"))
        if isinstance(output_details, dict)
        else None,
        request_id=request_id
        if isinstance(request_id, str) and request_id.strip()
        else None,
        http_status=status,
        latency_ms=latency_ms,
    )
