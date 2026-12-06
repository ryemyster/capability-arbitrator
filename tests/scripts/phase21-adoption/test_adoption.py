# Created: 2026-12-05T10:41:53-07:00
"""
Purpose: Runs every adoption increment's focused acceptance checks.
Why it exists: Packaging, adapters, real SDK execution, and accounting need one entry point.
How it works: Runs isolated core tests, AST checks, and fresh-wheel installation checks.
"""

import subprocess
from pathlib import Path


def main() -> int:
    root = Path(__file__).resolve().parents[3]
    commands = [
        [
            "uv",
            "run",
            "--no-sync",
            "pytest",
            "--confcutdir=tests/core",
            "tests/core",
            "-q",
            "--disable-warnings",
        ],
        ["uv", "run", "--no-sync", "python", "scripts/agent_quality_check.py"],
        ["uv", "run", "--no-sync", "python", "scripts/check_adoption.py"],
    ]
    for command in commands:
        result = subprocess.run(command, cwd=root, check=False)
        print(
            f"[{'PASS' if result.returncode == 0 else 'FAIL'}] {' '.join(command[3:])}",
            flush=True,
        )
        if result.returncode:
            return result.returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
