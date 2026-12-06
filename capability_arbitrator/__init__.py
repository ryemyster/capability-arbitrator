"""
Purpose: Exposes the small task-routing interface for existing agent harnesses.
Why it exists: Hosts can adopt arbitration without running the Kaggle ADK graph.
How it works: Exports validated contracts, a router, and outcome-recording helpers.
"""

from capability_arbitrator.models import (
    Capability,
    Decision,
    HumanOverride,
    Outcome,
    ScoutFailure,
    ScoutResult,
    Task,
    Usage,
)
from capability_arbitrator.router import arbitrate
from capability_arbitrator.telemetry import compare_pairs, record_run

__all__ = [
    "Capability",
    "Decision",
    "HumanOverride",
    "Outcome",
    "ScoutFailure",
    "ScoutResult",
    "Task",
    "Usage",
    "arbitrate",
    "compare_pairs",
    "record_run",
]
