"""
File: test_git_guard.py
Purpose: Verifies the branch-safety rules enforced by scripts/git_guard.py.
Why it exists: The guard backs the pre-push hook; its rules must hold without
    making the suite depend on whichever branch a contributor has checked out.
How it works: Builds a throwaway git repository per test, checks out the branch
    under test, and asserts the guard's exit code.
"""

import subprocess
from pathlib import Path

import pytest

from scripts.git_guard import main as run_git_guard


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A repository with a develop branch, isolated from user/system git config."""
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    for role in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{role}_NAME", "Guard Test")
        monkeypatch.setenv(f"GIT_{role}_EMAIL", "guard-test@example.invalid")
    _git(tmp_path, "init", "-q", "-b", "develop")
    _git(tmp_path, "commit", "-q", "--allow-empty", "-m", "develop root")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _guard_exit_code() -> int:
    with pytest.raises(SystemExit) as exit_info:
        run_git_guard()
    return exit_info.value.code


@pytest.mark.parametrize("protected", ["main", "master"])
def test_guard_rejects_protected_branches(repo: Path, protected: str) -> None:
    _git(repo, "switch", "-q", "-c", protected)
    assert _guard_exit_code() == 1


def test_guard_accepts_branch_cut_from_develop(repo: Path) -> None:
    _git(repo, "switch", "-q", "-c", "feature/example")
    _git(repo, "commit", "-q", "--allow-empty", "-m", "feature work")
    assert _guard_exit_code() == 0


def test_guard_rejects_branch_not_cut_from_develop(repo: Path) -> None:
    _git(repo, "switch", "-q", "--orphan", "feature/unrelated")
    _git(repo, "commit", "-q", "--allow-empty", "-m", "unrelated root")
    assert _guard_exit_code() == 1
