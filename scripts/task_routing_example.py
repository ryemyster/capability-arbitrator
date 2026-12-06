"""
Purpose: Shows how an existing Python harness can observe or apply task routing.
Why it exists: Integration should be runnable before connecting a paid model.
How it works: Wraps a small arithmetic host and records paired, verified runs.
"""

import argparse
import json
import operator
import re
from pathlib import Path
from time import perf_counter

from capability_arbitrator import (
    Capability,
    Outcome,
    Task,
    Usage,
    arbitrate,
    compare_pairs,
    record_run,
)

CAPABILITIES = (
    Capability(
        capability_id="python_math",
        kind="deterministic",
        satisfies={"arithmetic"},
        description="Bounded local arithmetic helper",
    ),
)


def existing_agent(task: Task) -> str:
    """A no-model stand-in; replace with your existing harness and usage capture."""
    return calculate(task)


def calculate(task: Task) -> str:
    """A small host tool for the example's two-number arithmetic task family."""
    match = re.fullmatch(
        r"(\d+) (plus|multiplied by|divided by) (\d+)", task.description
    )
    if match is None:
        raise ValueError(
            "Example host expects two nonnegative integers and a supported operator"
        )
    left, operation, right = match.groups()
    operations = {
        "plus": operator.add,
        "multiplied by": operator.mul,
        "divided by": operator.truediv,
    }
    return format(operations[operation](int(left), int(right)), "g")


def run_task(task: Task, expected: str, mode: str, path: Path | None = None) -> dict:
    """The host owns execution, verification, approvals, and outcome recording."""
    start = perf_counter()
    decision = None if mode == "baseline" else arbitrate(task, CAPABILITIES, mode=mode)
    route = decision.route if decision else "existing_agent"
    if task.risk != "low" or task.externally_consequential:
        route = "human_review"
    if route == "human_review":
        # A real host queues approval here and resumes only after a human accepts.
        outcome = Outcome(
            executed_route="human_review",
            completed=False,
            latency_ms=(perf_counter() - start) * 1000,
            worker_calls=(Usage.no_model(),),
            retries=0,
            other_cost_usd=0,
            other_cost_reference="Local process; no external service charges. Compute and labor excluded.",
        )
    else:
        workers = {"python_math": calculate}
        worker = workers.get(decision.capability_id) if decision else None
        executed_route = decision.capability_id if worker else "existing_agent"
        result = worker(task) if worker else existing_agent(task)
        passed = result == expected
        outcome = Outcome(
            executed_route=executed_route,
            completed=passed,
            quality_score=float(passed),
            verification="passed" if passed else "failed",
            retries=0,
            latency_ms=(perf_counter() - start) * 1000,
            worker_calls=(Usage.no_model(),),
            verification_calls=(Usage.no_model(),),
            other_cost_usd=0,
            other_cost_reference="Local process; no external service charges. Compute and labor excluded.",
        )
    cohort = {"baseline": "baseline", "shadow": "shadow", "active": "candidate"}[mode]
    return record_run(
        task.task_id, outcome, cohort=cohort, decision=decision, path=path
    )


def evaluate(path: Path | None = None) -> dict:
    """Measure this local no-model host; this is not an LLM savings benchmark."""
    cases = [
        ("2500 multiplied by 4", "10000"),
        ("12 plus 7", "19"),
        ("81 divided by 9", "9"),
    ]
    records = []
    for index, (prompt, expected) in enumerate(cases):
        task = Task(
            task_id=f"arithmetic-{index}",
            description=prompt,
            requirements={"arithmetic"},
            risk="low",
        )
        # Alternate execution order to reduce a simple warm-cache bias.
        modes = ("baseline", "active") if index % 2 == 0 else ("active", "baseline")
        records.extend(run_task(task, expected, mode, path) for mode in modes)
    return {
        "benchmark": "local_no_model_contract_smoke",
        "records": records,
        "comparison": compare_pairs(records),
    }


def write_eval_traces(result: dict, path: Path) -> None:
    """Export actual host runs for the existing agents-cli local metric grader."""
    cases = []
    for row in result["records"]:
        content = {"role": "model", "parts": [{"text": json.dumps(row)}]}
        cases.append(
            {
                "eval_case_id": f"{row['task_id']}-{row['cohort']}",
                "prompt": {"role": "user", "parts": [{"text": row["task_id"]}]},
                "responses": [{"response": content}],
                "agent_data": {
                    "agents": {
                        "host": {"agent_id": "host", "agent_type": "LocalPythonHost"}
                    },
                    "turns": [
                        {
                            "turn_index": 0,
                            "events": [{"author": "host", "content": content}],
                        }
                    ],
                },
            }
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"eval_cases": cases}, indent=2), encoding="utf-8")


def main() -> None:
    """Print a recommendation/run or a small paired evaluation as JSON."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mode", choices=["baseline", "shadow", "active"], default="shadow"
    )
    parser.add_argument("--risk", choices=["low", "high", "unknown"], default="low")
    parser.add_argument("--evaluate", action="store_true")
    parser.add_argument("--report", type=Path, help="Write the complete JSON result")
    parser.add_argument(
        "--eval-traces",
        type=Path,
        help="Export --evaluate runs for agents-cli eval grade",
    )
    parser.add_argument(
        "--telemetry", type=Path, help="Optional append-only JSONL destination"
    )
    args = parser.parse_args()
    if args.eval_traces and not args.evaluate:
        parser.error("--eval-traces requires --evaluate")
    task = Task(
        task_id="issue-42-calculate",
        description="2500 multiplied by 4",
        requirements={"arithmetic"},
        risk=args.risk,
    )
    output = (
        evaluate(args.telemetry)
        if args.evaluate
        else run_task(task, "10000", args.mode, args.telemetry)
    )
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(output, indent=2), encoding="utf-8")
    if args.eval_traces:
        write_eval_traces(output, args.eval_traces)
    print(json.dumps(output["comparison"] if args.evaluate else output, indent=2))


if __name__ == "__main__":
    main()
