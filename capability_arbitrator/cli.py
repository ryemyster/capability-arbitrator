"""
Purpose: Provides a lightweight CLI and preserves explicit demo commands.
Why it exists: A core install must work without importing ADK or cloud packages.
How it works: Validates task JSON, calls the router, or loads an optional example.
"""

import argparse
import json
import sys
from importlib import import_module, metadata
from pathlib import Path

from capability_arbitrator import Capability, Task, arbitrate

LEGACY_COMMANDS = {"run", "dashboard", "stride-heal", "flywheel"}


def require_extra(distribution: str, extra: str) -> None:
    """Give an actionable installation message without importing an absent SDK."""
    try:
        metadata.version(distribution)
    except metadata.PackageNotFoundError:
        raise SystemExit(
            f"Install capability-arbitrator[{extra}] to use this command"
        ) from None


def main(argv: list[str] | None = None) -> None:
    """Load heavy integrations only for the command that needs them."""
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in LEGACY_COMMANDS:
        require_extra("google-adk", "demo")
        import_module("app.cli").main(argv)
        return
    parser = argparse.ArgumentParser(
        description="Route bounded agent tasks; defaults to shadow mode."
    )
    sub = parser.add_subparsers(dest="command", required=True)
    route = sub.add_parser(
        "route", help="Recommend from task and capability JSON; never execute a worker."
    )
    route.add_argument("task", type=Path)
    route.add_argument("capabilities", type=Path)
    route.add_argument("--mode", choices=["shadow", "active"], default="shadow")
    demo = sub.add_parser(
        "agents-demo",
        help="Run the complete optional Agents SDK repository-search example.",
    )
    demo.add_argument("arguments", nargs=argparse.REMAINDER)
    sub.add_parser(
        "demo-help", help="Show the original ADK CLI commands (requires [demo])."
    )
    if argv and argv[0] == "agents-demo":
        require_extra("openai-agents", "agents")
        import_module("capability_arbitrator.examples.repository_search").main(argv[1:])
        return
    args = parser.parse_args(argv)
    if args.command == "demo-help":
        require_extra("google-adk", "demo")
        import_module("app.cli").main(["--help"])
        return
    try:
        task = Task.model_validate_json(args.task.read_text(encoding="utf-8"))
        caps = [
            Capability.model_validate(c)
            for c in json.loads(args.capabilities.read_text(encoding="utf-8"))
        ]
        print(arbitrate(task, caps, mode=args.mode).model_dump_json(indent=2))
    except (ValueError, OSError) as error:
        parser.error(str(error))
