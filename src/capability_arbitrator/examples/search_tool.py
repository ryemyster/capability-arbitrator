"""
Purpose: Searches a bounded set of local repository text files.
Why it exists: Both the agent and deterministic route need the same useful tool.
How it works: Matches literal text in allowed file types and verifies returned hits.
"""

import json
import os
from pathlib import Path
from typing import Any

from capability_arbitrator.integrations.agents import Verification

IGNORED = {"__pycache__", "node_modules", "artifacts", "dist", "build", "venv"}
EXTENSIONS = {".md", ".py", ".toml"}


class RepositorySearch:
    """The host selects the root and query; the model cannot change either."""

    def __init__(
        self, root: Path, query: str, *, limit: int = 20, max_files: int = 200
    ) -> None:
        self.root, self.query, self.limit, self.max_files = (
            root.resolve(),
            query,
            limit,
            max_files,
        )
        if (
            not self.root.is_dir()
            or not query.strip()
            or len(query) > 128
            or "\n" in query
            or "\r" in query
        ):
            raise ValueError(
                "Choose an existing repository root and a query of 1 to 128 characters"
            )

    def search(self) -> dict[str, Any]:
        """Never follow symlinks or read hidden directories, secrets, or huge files."""
        matches, scanned = [], 0
        for path in self._files():
            scanned += 1
            if scanned > self.max_files:
                break
            for number, line in enumerate(
                path.read_text(encoding="utf-8", errors="replace").splitlines(), 1
            ):
                if self.query in line:
                    start = max(0, line.find(self.query) - 80)
                    matches.append(
                        {
                            "path": path.relative_to(self.root).as_posix(),
                            "line": number,
                            "text": line[start : start + 512],
                            "offset": start,
                        }
                    )
                    if len(matches) == self.limit:
                        return {"matches": matches}
        return {"matches": matches}

    def _files(self) -> Any:
        for directory, dirs, names in os.walk(self.root, followlinks=False):
            dirs[:] = sorted(
                d for d in dirs if not d.startswith(".") and d not in IGNORED
            )
            for name in sorted(names):
                path = Path(directory) / name
                if (
                    name.startswith(".")
                    or path.suffix not in EXTENSIONS
                    or path.is_symlink()
                    or not path.resolve().is_relative_to(self.root)
                    or path.stat().st_size > 65536
                ):
                    continue
                yield path

    def verify(self, _task: Any, output: str) -> Verification:
        """Compare reported paths, lines, and text with a fresh search of the files."""
        try:
            result = json.loads(output)
            passed = result["matches"] == self.search()["matches"]
        except (ValueError, KeyError, TypeError):
            passed = False
        return Verification(passed=passed, quality_score=float(passed))
