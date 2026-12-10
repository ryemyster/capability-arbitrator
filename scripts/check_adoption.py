"""
Purpose: Proves the built wheel works in fresh core-only and harness environments.
Why it exists: Editable checkout imports can hide missing packaging or dependencies.
How it works: Installs the wheel, runs from an empty directory, and tests real SDK HTTP.
"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]


def run(
    command: list[str], cwd: Path, env: dict[str, str], *, expected: int = 0
) -> str:
    """Fail with a command label rather than dumping an environment or secrets."""
    result = subprocess.run(
        command, cwd=cwd, env=env, text=True, capture_output=True, timeout=240
    )
    if result.returncode != expected:
        raise RuntimeError(
            f"Command failed ({result.returncode}): {command[0:3]}\n{result.stderr[-2500:]}"
        )
    return result.stdout


def environment(
    base: Path, name: str, wheel: Path, extras: str, env: dict[str, str]
) -> tuple[Path, Path]:
    """Use a non-editable wheel and an isolated interpreter, not repository imports."""
    target = base / name
    run(["uv", "venv", "--python", sys.executable, str(target)], base, env)
    binary = target / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    run(
        ["uv", "pip", "install", "--python", str(binary), f"{wheel}{extras}"], base, env
    )
    cli = target / ("Scripts/arbitrator.exe" if os.name == "nt" else "bin/arbitrator")
    return binary, cli


def core_check(base: Path, wheel: Path, env: dict[str, str]) -> dict[str, Any]:
    """A minimal install can import and route without Google or provider SDKs."""
    python, cli = environment(base, "core", wheel, "", env)
    code = (
        "import json, sys, importlib.metadata as m; import capability_arbitrator as c; "
        "names=sorted(d.metadata['Name'].lower() for d in m.distributions()); "
        "assert not any(n.startswith('google-') or n in ('openai','openai-agents','mcp') for n in names); "
        "assert not any(n in sys.modules for n in ('app','openai','agents','google.adk')); "
        "assert str(c.__file__).startswith(sys.prefix); "
        "print(json.dumps({'packages':names,'installed_from_wheel':True}))"
    )
    metadata = json.loads(run([str(python), "-I", "-c", code], base, env))
    assert "route" in run([str(cli), "--help"], base, env)
    task, caps = base / "task.json", base / "caps.json"
    task.write_text(
        json.dumps(
            {
                "task_id": "installed-task",
                "description": "Lint",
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
    row = json.loads(run([str(cli), "route", str(task), str(caps)], base, env))
    assert (
        row["route"] == "existing_agent" and row["recommended_capability"] == "linter"
    )
    print("[PASS] Core wheel imports and CLI work without cloud or model SDKs")
    return metadata


def agents_check(base: Path, wheel: Path, env: dict[str, str]) -> dict[str, Any]:
    """The optional install performs a real SDK/tool loop over a synthetic API."""
    python, cli = environment(base, "agents", wheel, "[agents]", env)
    code = "import importlib.metadata as m; names={d.metadata['Name'].lower() for d in m.distributions()}; assert 'google-adk' not in names; print(m.version('openai-agents'))"
    version = run([str(python), "-I", "-c", code], base, env).strip()
    report = json.loads(
        run([str(cli), "agents-demo", "--offline", "--compare"], base, env)
    )
    assert report["backend"] == "synthetic_contract_fixture"
    assert (
        report["comparison"]["baseline"]["completed"]
        == report["comparison"]["candidate"]["completed"]
        == 1
    )
    assert all(json.loads(output)["matches"] for output in report["outputs"])
    assert all(
        r["outcome"]["run_source"] == "synthetic_contract_fixture"
        for r in report["records"]
    )
    ambiguous = json.loads(
        run(
            [str(cli), "agents-demo", "--offline", "--ambiguous", "--mode", "active"],
            base,
            env,
        )
    )
    assert len(ambiguous["records"][0]["decision"]["scout_calls"]) == 1
    assert len(ambiguous["records"][0]["outcome"]["worker_calls"]) == 2
    held = json.loads(
        run([str(cli), "agents-demo", "--offline", "--risk", "high"], base, env)
    )
    assert held["records"][0]["outcome"]["executed_route"] == "human_review"
    print(
        "[PASS] Optional SDK wheel: tool execution, Scout, verification, telemetry, and approval gate"
    )
    return {
        "sdk_version": version,
        "comparison": report["comparison"],
        "fixture_only": True,
    }


def main() -> None:
    """Keep temporary environments inside this workspace and preserve only evidence."""
    destination = ROOT / "artifacts" / "adoption"
    destination.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env["UV_CACHE_DIR"] = str(ROOT / ".uv-cache")
    for name in ("PYTHONPATH", "PYTHONHOME", "OPENAI_API_KEY", "ARBITRATOR_API_KEY"):
        env.pop(name, None)
    run(["uv", "build", "--wheel"], ROOT, env)
    wheel = next((ROOT / "dist").glob("capability_arbitrator-*.whl"))
    with tempfile.TemporaryDirectory(prefix="clean-", dir=destination) as temporary:
        base = Path(temporary)
        evidence = {
            "core": core_check(base, wheel, env),
            "agents": agents_check(base, wheel, env),
        }
    (destination / "install-report.json").write_text(
        json.dumps(evidence, indent=2), encoding="utf-8"
    )
    print(
        "[PASS] Clean adoption evidence saved to artifacts/adoption/install-report.json"
    )


if __name__ == "__main__":
    main()
