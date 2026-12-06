"""
Purpose: Records complete host executions and compares paired evaluation runs.
Why it exists: A routing decision alone cannot establish quality or cost savings.
How it works: Sums reported calls, preserves unknowns, and optionally appends JSONL.
"""

import json
from datetime import UTC, datetime
from pathlib import Path
from statistics import mean
from typing import Any, Literal

from capability_arbitrator.file_lock import lock_file
from capability_arbitrator.models import Decision, Outcome, Usage


def _total(calls: tuple[Usage, ...], field: str) -> int | float | None:
    """An incomplete stage makes the entire measurement unknown."""
    values = [getattr(call, field) for call in calls]
    return None if any(v is None for v in values) else sum(values)


def record_run(
    task_id: str,
    outcome: Outcome,
    *,
    cohort: Literal["baseline", "shadow", "candidate"],
    decision: Decision | None = None,
    path: str | Path | None = None,
) -> dict[str, Any]:
    """Record all attempts and verification calls; never estimate missing costs.

    Start the host's latency timer before arbitrate(), and stop it after checking
    the result. Call once per completed attempt at a task; use a fresh task ID for
    each paired repetition. Model costs must include every billed token category.
    """
    if cohort not in {"baseline", "shadow", "candidate"}:
        raise ValueError("Unknown evaluation cohort")
    if cohort == "baseline" and decision is not None:
        raise ValueError("Baseline must run without arbitration")
    if cohort != "baseline":
        expected_mode = "shadow" if cohort == "shadow" else "active"
        if (
            decision is None
            or decision.task_id != task_id
            or decision.mode != expected_mode
        ):
            raise ValueError("Decision must match the task and cohort")
        if outcome.latency_ms < decision.latency_ms:
            raise ValueError("End-to-end latency must include routing time")
    calls = (
        (decision.scout_calls if decision else ())
        + outcome.worker_calls
        + outcome.verification_calls
    )
    record = {
        "schema_version": 1,
        "recorded_at": datetime.now(UTC).isoformat(),
        "task_id": task_id,
        "cohort": cohort,
        "decision": decision.model_dump(mode="json") if decision else None,
        "outcome": outcome.model_dump(mode="json"),
        "totals": _usage_totals(calls, outcome),
    }
    if path is not None:
        _append_record(Path(path), record)
    return record


def _usage_totals(calls: tuple[Usage, ...], outcome: Outcome) -> dict[str, Any]:
    """Model cost is distinct from total reported charges, including host tools."""
    model_cost = _total(calls, "cost_usd")
    other_cost = outcome.other_cost_usd
    return {
        "input_tokens": _total(calls, "input_tokens"),
        "output_tokens": _total(calls, "output_tokens"),
        "model_cost_usd": model_cost,
        "other_cost_usd": other_cost,
        "cost_usd": model_cost + other_cost
        if model_cost is not None and other_cost is not None
        else None,
    }


def _append_record(path: Path, record: dict[str, Any]) -> None:
    """Keep concurrent local writers from mixing JSON lines; surface I/O errors."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as stream, lock_file(stream):
        stream.write(json.dumps(record, allow_nan=False) + "\n")
        stream.flush()


def compare_pairs(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Compare baseline/candidate pairs only, without dropping unknown-cost pairs.

    Shadow runs measure observation overhead, not alternative execution quality.
    Duplicate task/cohort records are rejected rather than silently cherry-picked.
    """
    indexed: dict[tuple[str, str], dict[str, Any]] = {}
    for row in records:
        key = (row["task_id"], row["cohort"])
        if key in indexed:
            raise ValueError("Use unique task IDs for paired repetitions")
        indexed[key] = row
    pairs = [
        (row, indexed[(task_id, "candidate")])
        for (task_id, cohort), row in indexed.items()
        if cohort == "baseline" and (task_id, "candidate") in indexed
    ]
    if any(
        b["outcome"].get("run_source", "host") != c["outcome"].get("run_source", "host")
        for b, c in pairs
    ):
        raise ValueError("Paired runs must use the same runtime or fixture source")
    known_costs = all(
        b["totals"]["cost_usd"] is not None and c["totals"]["cost_usd"] is not None
        for b, c in pairs
    )
    return {
        "paired_tasks": len(pairs),
        "unpaired_records": len(records) - 2 * len(pairs),
        "baseline": _cohort_summary([b for b, _ in pairs]),
        "candidate": _cohort_summary([c for _, c in pairs]),
        "cost_delta_usd": sum(
            c["totals"]["cost_usd"] - b["totals"]["cost_usd"] for b, c in pairs
        )
        if pairs and known_costs
        else None,
        "latency_delta_ms_mean": mean(
            c["outcome"]["latency_ms"] - b["outcome"]["latency_ms"] for b, c in pairs
        )
        if pairs
        else None,
    }


def _cohort_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Keep completion, verification, and pricing coverage visible together."""
    scores = [
        r["outcome"]["quality_score"]
        for r in rows
        if r["outcome"]["quality_score"] is not None
    ]
    return {
        "tasks": len(rows),
        "completed": sum(r["outcome"]["completed"] is True for r in rows),
        "completion_unknown": sum(r["outcome"]["completed"] is None for r in rows),
        "verification_passed": sum(
            r["outcome"]["verification"] == "passed" for r in rows
        ),
        "verification_not_run": sum(
            r["outcome"]["verification"] == "not_run" for r in rows
        ),
        "priced_tasks": sum(r["totals"]["cost_usd"] is not None for r in rows),
        "quality_scored_tasks": len(scores),
        "quality_score_mean": mean(scores) if scores else None,
        "latency_ms_mean": mean(r["outcome"]["latency_ms"] for r in rows)
        if rows
        else None,
        **{
            field: _sum_rows(rows, field)
            for field in (
                "input_tokens",
                "output_tokens",
                "model_cost_usd",
                "other_cost_usd",
                "cost_usd",
            )
        },
    }


def _sum_rows(rows: list[dict[str, Any]], field: str) -> int | float | None:
    """Do not report a partial cohort as if every task had known usage."""
    values = [r["totals"][field] for r in rows]
    return sum(values) if values and all(v is not None for v in values) else None
