# Phase 20: task-routing integration QA

## Why and when

Use these checks when changing task requirements, capability selection, host
dispatch, approval gates, or usage accounting. The example is a local arithmetic
host. It makes no model calls and needs no credentials.

## Setup

From the repository root, run `agents-cli install --locked`.

## Checks

- [ ] Run `uv run python scripts/task_routing_example.py`.
  Expect `mode: shadow`, `route: existing_agent`, recommendation `python_math`,
  and `outcome.executed_route: existing_agent`. Completion and verification pass.
- [ ] Run `uv run python scripts/task_routing_example.py --mode active`.
  Expect `route: capability`, `capability_id: python_math`, actual route
  `python_math`, successful completion, and zero model usage.
- [ ] Run `uv run python scripts/task_routing_example.py --mode active --risk high`.
  Expect `human_review`, `completed: false`, and `verification: not_run`.
  No worker runs. Repeat with `--risk unknown` and expect the same gate.
- [ ] Run `uv run python tests/scripts/phase20-task-routing/test_task_routing.py`.
  Expect pytest success followed by `[PASS] Task-routing contracts and host integration`.
- [ ] Run the evaluation commands in [TASK_ROUTING_EVALUATION.md](../../../docs/TASK_ROUTING_EVALUATION.md).
  Expect three baseline/candidate pairs, three verified completions in each
  cohort, zero total model tokens and dollars in both, and measured local latency.
  The agents-cli contract metric should score all six actual executions as 1.
- [ ] Inspect the generated report and confirm no task descriptions or raw
  worker outputs are stored. Scout rationale and operator reasons are free text;
  configure the real host to remove sensitive data before recording them.
- [ ] Before wiring a real harness, verify its approval queue, sandbox, Scout
  timeout, provider usage capture, and verification independently. Leave shadow
  mode enabled until the evidence criteria in the integration guide are met.

*Created: 2026-12-05T09:32:34-07:00*
