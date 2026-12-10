"""
Purpose: Checks the lightweight API/CLI contract without demo imports.
Why it exists: A core user should not need a cloud stack just to make a decision.
How it works: Exercises JSON routing and verifies imports in a fresh interpreter.
"""

import json
import subprocess
import sys
from pathlib import Path

from capability_arbitrator.cli import main


def test_core_import_does_not_import_model_sdk_or_demo() -> None:
    code = "import capability_arbitrator; import sys; assert not any(m in sys.modules for m in ('app', 'google.adk', 'openai', 'agents'))"
    subprocess.run([sys.executable, "-I", "-c", code], check=True)


def test_cli_routes_json_in_shadow_without_model_setup(
    tmp_path: Path, capsys: object
) -> None:
    task = tmp_path / "task.json"
    caps = tmp_path / "capabilities.json"
    task.write_text(
        json.dumps(
            {
                "task_id": "first-task",
                "description": "Lint changed files",
                "requirements": ["lint"],
                "risk": "low",
            }
        )
    )
    caps.write_text(
        json.dumps(
            [
                {
                    "capability_id": "linter",
                    "kind": "deterministic",
                    "satisfies": ["lint"],
                    "description": "Existing linter",
                }
            ]
        )
    )
    main(["route", str(task), str(caps)])
    decision = json.loads(capsys.readouterr().out)
    assert decision["route"] == "existing_agent"
    assert decision["recommended_capability"] == "linter"
