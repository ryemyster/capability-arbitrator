"""
File: test_agent_quality.py
Purpose: Integrates agent quality checks into the pytest suite.
Why it exists: Enforces static code quality limits automatically during local test runs to prevent regressions.
How it works: Uses the existing quality checker on the demo and task library and asserts no errors.
"""

import os
from itertools import chain

from scripts.agent_quality_check import check_file


def test_app_code_quality() -> None:
    """Ensure the demo and public task library meet the same code standards."""
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    app_dir = os.path.join(base_dir, "app")
    library_dir = os.path.join(base_dir, "src", "capability_arbitrator")

    all_errors = {}
    for root, _, files in chain(os.walk(app_dir), os.walk(library_dir)):
        if "__pycache__" in root or ".adk" in root:
            continue
        for file in files:
            if file.endswith(".py"):
                filepath = os.path.join(root, file)
                rel_path = os.path.relpath(filepath, base_dir)
                errors = check_file(filepath)
                if errors:
                    all_errors[rel_path] = errors

    assert not all_errors, "Code quality checks failed:\n" + "\n".join(
        f"❌ {path}:\n" + "\n".join(f"  - {e}" for e in errs)
        for path, errs in all_errors.items()
    )


def test_git_branch_safety() -> None:
    """Verifies that the current branch is not main/master, and that develop is an ancestor of the current branch."""
    from scripts.git_guard import main as run_git_guard
    try:
        run_git_guard()
    except SystemExit as e:
        assert e.code == 0, "Git branch safety verification failed."
