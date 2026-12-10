"""
Purpose: Verifies a real host can retain its flow or apply a safe recommendation.
Why it exists: A decision contract needs an executable integration example.
How it works: Runs the local no-model host in baseline, shadow, active, and gated modes.
"""

from capability_arbitrator import Task
from scripts.task_routing_example import evaluate, run_task


def test_original_adk_package_entry_point_is_preserved() -> None:
    from app import app as exported_app
    from app.agent import app as demo_app

    assert exported_app is demo_app


def test_host_shadow_and_active_complete_the_same_bounded_task() -> None:
    task = Task(
        task_id="host",
        description="2500 multiplied by 4",
        requirements={"arithmetic"},
        risk="low",
    )
    shadow = run_task(task, "10000", "shadow")
    active = run_task(task, "10000", "active")
    assert shadow["outcome"]["executed_route"] == "existing_agent"
    assert active["outcome"]["executed_route"] == "python_math"
    assert shadow["outcome"]["completed"] and active["outcome"]["completed"]


def test_host_gates_risky_work_without_executing_a_worker() -> None:
    task = Task(
        task_id="risk",
        description="2500 multiplied by 4",
        requirements={"arithmetic"},
        risk="high",
    )
    row = run_task(task, "10000", "active")
    assert row["outcome"]["executed_route"] == "human_review"
    assert row["outcome"]["completed"] is False
    assert row["outcome"]["verification"] == "not_run"


def test_local_paired_eval_reports_complete_quality_and_zero_model_cost() -> None:
    result = evaluate()
    comparison = result["comparison"]
    assert comparison["paired_tasks"] == 3
    assert (
        comparison["baseline"]["completed"] == comparison["candidate"]["completed"] == 3
    )
    assert (
        comparison["baseline"]["verification_passed"]
        == comparison["candidate"]["verification_passed"]
        == 3
    )
    assert comparison["cost_delta_usd"] == 0
