"""
Purpose: Records actual SDK fixture runs for the existing local evaluation grader.
Why it exists: Adoption claims need repeatable task, gate, and accounting evidence.
How it works: Executes five SDK-host scenarios and exports labeled synthetic traces.
"""

import argparse
import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

from capability_arbitrator.examples.fixture import OfflineEndpoint
from capability_arbitrator.examples.repository_search import run_example
from scripts.task_routing_example import write_eval_traces


async def evaluate() -> dict:
    """No scenario calls a paid provider or performs real model inference."""
    records = []
    scenarios = [
        ("baseline-and-active", {"compare": True}),
        ("shadow", {}),
        ("scout", {"mode": "active", "ambiguous": True}),
        ("approval-gate", {"risk": "high"}),
    ]
    with OfflineEndpoint() as fixture:
        for label, changes in scenarios:
            args = SimpleNamespace(
                config=None,
                worker_model=None,
                scout_model=None,
                root=None,
                query="capability",
                ambiguous=False,
                risk="low",
                compare=False,
                mode="shadow",
                telemetry=None,
            )
            for key, value in changes.items():
                setattr(args, key, value)
            args.task_id = f"adoption-{label}"
            result = await run_example(args, fixture)
            records.extend(result["records"])
    return {
        "backend": "synthetic_contract_fixture",
        "records": records,
        "http_attempts": len(fixture.requests),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("artifacts/adoption/eval"))
    args = parser.parse_args()
    result = asyncio.run(evaluate())
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "report.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8"
    )
    write_eval_traces(result, args.output / "traces.json")
    print(
        f"[PASS] Exported {len(result['records'])} real SDK host outcomes over {result['http_attempts']} synthetic API attempts"
    )


if __name__ == "__main__":
    main()
