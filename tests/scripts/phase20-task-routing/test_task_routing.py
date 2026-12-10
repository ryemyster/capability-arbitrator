# Created: 2026-12-05T09:32:34-07:00
"""
Purpose: Runs the focused task-routing and host integration regression checks.
Why it exists: Gives Phase 20 one repeatable terminal verification entry point.
How it works: Invokes the repository's pytest checks and prints PASS or FAIL.
"""

import subprocess
from pathlib import Path


def main() -> int:
    """Use the existing offline test harness rather than a new ADK runner loop."""
    root = Path(__file__).resolve().parents[3]
    result = subprocess.run(
        [
            "uv",
            "run",
            "pytest",
            "-q",
            "tests/unit/test_task_routing.py",
            "tests/unit/test_task_routing_telemetry.py",
            "tests/unit/test_agent_quality.py",
            "tests/integration/test_task_routing_host.py",
        ],
        cwd=root,
        check=False,
    )
    print(
        "[PASS] Task-routing contracts and host integration"
        if result.returncode == 0
        else "[FAIL] Task-routing contracts or host integration"
    )
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
