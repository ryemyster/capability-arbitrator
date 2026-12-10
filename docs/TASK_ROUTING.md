# Task Routing for an Existing Agent Harness

## Why this boundary

The Kaggle prototype made a useful hypothesis executable: route work to the
capability it needs, keep deterministic work in code where appropriate, and make
route decisions observable. An existing harness should be able to test that
hypothesis without adopting another conversation runner, server, or tool stack.

The integration unit is one bounded task or issue sub-task. The host describes
its requirements, supplies the capabilities actually available, and asks
`arbitrate()` for a decision. Execution and verification stay in the host.

## Repository review and evidence

This review started from clean local commit `47d085e`. Remote GitHub state was
not independently checked; the required GitHub MCP tools were unavailable in
this session. The existing checkout's telemetry fixes were retained on
`feature/task-routing-shadow`, with local `develop` as an ancestor.

| Observed in the starting repository | What it establishes | Integration limit |
| :--- | :--- | :--- |
| [`agent.py`](../app/agent.py) wires security screen → Scout → confidence gate → router → worker → compliance/KPI/watchdog. | A concrete conditional ADK workflow with approval interruptions. | Classification and execution share one graph; CLI/FastAPI run the workflow rather than returning a standalone recommendation. |
| [`scout_utils.py`](../app/app_utils/scout_utils.py) normally calls the configured model. A database-danger heuristic bypasses that call. | Capability-tag classification and a narrow deterministic safety rule. | Math and DevOps have deterministic workers, but most such prompts still incur Scout usage. |
| [`config_loader.py`](../app/app_utils/config_loader.py) reads capability tags/descriptions and discovers skills. | The prototype can vary capability branches. | It does not describe task requirements, execution availability, or a trusted risk policy. Discovered workflow skills are not automatically a vetted runtime tool registry. |
| Graph startup constructs configured skill instructions and MCP toolset objects; one branch then executes. | Branch-specific execution contexts and tools. | It does not prove that all instructions are loaded only after routing, or measure savings from that behavior. |
| [`math_utils.py`](../app/app_utils/math_utils.py) and [`devops_utils.py`](../app/app_utils/devops_utils.py) perform calculations or subprocess checks. | Covered work can execute without an LLM worker. | DevOps command detection is heuristic; its subprocess call has no explicit target `cwd` or timeout. It is not a general host sandbox. |
| PII regexes, a database-danger heuristic, and confidence gates request approval. | Covered detection and graph interruption/resume mechanics. | These rules do not establish coverage of all risky or externally consequential actions. |
| [`telemetry.py`](../app/app_utils/telemetry.py) records usage and compares against `prompt_tokens + 13000`. | The experiment exposes token provenance and makes a baseline hypothesis inspectable. | Missing node usage is estimated, pricing is illustrative, and per-attempt fields are not a complete Scout/worker/retry/verifier billing ledger. |
| [`tests/conftest.py`](../tests/conftest.py) mocks GenAI and authentication by default; the original 141 tests passed locally. | Code and covered graph mechanics work under those mocks. | This is not a measurement of live classification quality, end-to-end completion quality, or actual savings. |

No live cost saving, routing accuracy percentage, cloud deployment state, or
production readiness is inferred from that evidence. The experiment and its
existing evaluations remain available.

## What was added

[`src/capability_arbitrator/`](../src/capability_arbitrator/) is a callable Python interface.
The core uses Pydantic, already used by the repository. Optional SDK dependencies
and supported harness wiring are described in [Install and Connect](ADOPTION.md).
Its own package namespace lets it live beside a host's `app` package. Importing
the library does not configure ADK models or MCP tools. The demo and its
`from app import app` entry point are unchanged. Packaging and the existing AST
quality checks include the new library.

A function fits the existing Python stack and keeps the first integration easy
to inspect. A new API service would add deployment and authentication work before
the routing hypothesis has representative evidence. Reusing the whole demo graph
would couple the caller to its runner, tools, credentials, and estimated metrics.

## Setup and first call

Use Python 3.11–3.13. The core has no agent CLI or cloud requirement:

```bash
python -m pip install .
python scripts/task_routing_example.py
```

No credentials are needed for the library or local example. For another Python
project, install this checkout as an editable package with that project's
environment manager. The core now requires only Pydantic. Optional extras supply
compatible API support, the real SDK integration, or the original ADK demo;
see [Install and Connect](ADOPTION.md).
The public module is `capability_arbitrator`; hosts do not need to import the
repository's generic `app` package. The wheel retains demo source, but its
dependencies are installed only with the `demo` extra.

```python
from capability_arbitrator import Capability, Task, arbitrate

work = Task(
    task_id="issue-42-checks",
    description="Lint the changed Python files",
    requirements={"python_lint"},
    risk="low",  # supplied by trusted host policy
)
available = [Capability(
    capability_id="repo_linter",
    kind="deterministic",
    satisfies={"python_lint"},
    description="Host-owned bounded lint command",
)]
decision = arbitrate(work, available)
assert decision.route == "existing_agent"
assert decision.recommended_capability == "repo_linter"
```

Requirements are exact labels agreed with the host, not keywords extracted from
the description. Register only workers that satisfy the labels in the relevant
workspace. For example, a lint-and-explain task needs both requirements; a linter
that only checks syntax is not a complete match. Mark unavailable workers with
`available=False` and capability-specific approval needs with
`requires_approval=True`.

Use bounded tools for linting, formatting, tests, math, and search when the host
has them. A scoped LLM is an alternative capability when the complete task needs
reasoning. No provider names or model preference order are encoded in routing.

## Routing policy and modes

1. High risk, omitted/unknown risk, or `externally_consequential=True` returns
   `human_review` before consulting Scout.
2. Keep only available capabilities that satisfy **every** requirement. Duplicate
   capability IDs produce a safe fallback rather than an arbitrary selection.
3. Prefer complete deterministic matches over complete LLM matches.
4. Select a unique match without Scout, whether it is deterministic or an LLM.
5. For multiple preferred matches, optionally ask the host's Scout. It sees only
   eligible choices. Require a valid choice and confidence of at least `0.85` by
   default. That threshold is a policy setting, not a calibrated quality claim.
6. No match, no Scout, invalid output, low confidence, or Scout failure retains
   `existing_agent`. The host's existing safety policy still applies.
7. A selected capability marked `requires_approval` returns `human_review`.

| Decision field | Meaning |
| :--- | :--- |
| `recommended_capability` | What the router recommends, if it found a confident match. |
| `route` | Host instruction: `existing_agent`, `capability`, or `human_review`. |
| `capability_id` | Executable selection only for an active, approved-by-policy route. Null in shadow and review cases. |
| `source`, `rationale`, `eligible_capabilities`, `requirements`, `policy_version` | Evidence about the rule or Scout decision. |
| `task_risk`, `externally_consequential` | The trusted host policy labels used for the decision. |
| `scout_capability_id`, `scout_rationale` | Scout's original suggestion and explanation, retained even when a low-confidence or ineligible suggestion falls back. |
| `confidence` | Scout's reported score, or `1` for a unique metadata match. The latter does not mean certain task success. |
| `scout_calls`, `scout_retries`, `latency_ms` | Router measurements and host-reported Scout billing evidence. |

`mode="shadow"` is the default. It recommends a worker while retaining the existing
low-risk execution flow. `mode="active"` returns the selected capability for the
host to dispatch. Neither mode executes anything. Both return review gates for
risky work; shadow mode must not become a way around existing approvals.

## Host execution and approval

[`scripts/task_routing_example.py`](../scripts/task_routing_example.py) is a complete
runnable host adapter with baseline, shadow, active, verification, telemetry, and
paired evaluation paths:

```bash
uv run python scripts/task_routing_example.py --mode shadow
uv run python scripts/task_routing_example.py --mode active
uv run python scripts/task_routing_example.py --mode active --risk high
```

Replace its `existing_agent()` stand-in with the harness's existing task runner.
Replace its worker registry with pre-registered tools or scoped LLM callbacks.
Respect `decision.route` when dispatching; do not execute
`recommended_capability` in shadow mode.

On `human_review`, queue the task in the host's approval system and hold execution.
The host must authenticate an approval for the specific task and execution plan,
then record it as a `HumanOverride`. Recording an override does not itself approve
or execute work. The demo's ADK approval node remains available separately; the
task library does not add a second durable approval service.

Recheck availability before dispatch. If a worker disappears before any work
starts, retaining the existing host flow is safe under its normal policy. After
execution has started, let the host's retry/idempotency policy decide what to do;
blindly starting another worker could repeat side effects. Record actual routes,
failures, retries, and overrides even when they differ from the recommendation.

## Optional Scout adapter

The provided OpenAI-compatible adapter now implements this callback with explicit
endpoint/model settings, HTTP timeouts, metered requests, and bounded retries.
The complete SDK integration supplies worker dispatch, verification, approval
hooks, and reporting; see [Install and Connect](ADOPTION.md).

A custom callback still uses this signature:

```python
def scout(task: Task, eligible: tuple[Capability, ...]) -> ScoutResult:
    ...  # use the host's existing model client, structured output, and usage hook
```

Return a `ScoutResult` with `capability_id`, `confidence` in `[0, 1]`, `rationale`,
one `Usage` row for every model call, and the number of additional attempts in
`retries`. A Scout cannot label its calls as `no_model`. The adapter must set a
request deadline in its existing SDK. This synchronous library does not create
threads, cancel a hung callback, retry it, or change its model.

If response parsing fails after a billable call, raise
`ScoutFailure(calls=known_calls, retries=retry_count)` to preserve its evidence.
For a generic exception or malformed callback return, the fallback records an
unknown Scout call and unknown retries, rather than claiming it was free. An
omitted Scout makes no calls. Invalid host schemas or invalid mode/threshold
settings raise validation errors so configuration problems remain visible; handle
those in the host without bypassing its risk checks.

## Outcome telemetry and cost scope

Call `record_run()` after execution and verification. Start the host timer before
`arbitrate()` and stop it after verification, including tool/model attempts and
approval waits in the chosen run boundary. A pending or failed task should still
get an outcome, with unknown billing where appropriate.

```python
from capability_arbitrator import Outcome, Usage, record_run

# This example represents a completed deterministic check with no external charge.
outcome = Outcome(
    executed_route="existing_agent", completed=True,
    verification="passed", quality_score=1.0,
    latency_ms=100, retries=0,
    worker_calls=(Usage.no_model(),),
    verification_calls=(Usage.no_model(),),
    other_cost_usd=0,
    other_cost_reference="Local check; no external charges; compute/labor excluded",
)
row = record_run(work.task_id, outcome, cohort="shadow", decision=decision,
                 path="artifacts/task-routing/shadow.jsonl")
```

Use `Usage.no_model()` only for a stage known to make no model calls. Otherwise
report measured token counts; missing counts stay null. Each priced model call
needs `cost_source="provider"` or `"configured"`, `model`, `cost_usd`, and a
`pricing_reference` naming the billing evidence or dated price configuration.
Configured prices remain calculated evidence rather than invoice reconciliation.
Include caching, reasoning tokens, batch rates, retries, and other billed usage
in the supplied cost. The library does not guess prices from model names.

The ledger includes:

- Decision ID, task ID, policy version, timestamp, mode, rationale, and actual route.
- Separate Scout, worker, and verification call lists, including retries.
- Completion, optional quality score, verification result, and end-to-end latency.
- Scout retry count, worker retry count, and operator overrides with actor/reason.
- `model_cost_usd`: sum of every reported model call across all stages.
- `other_cost_usd`: host-reported tool, compute, or other charges, with a reference
  explaining what was included or excluded.
- `cost_usd`: total reported charges, null if either model or other costs are
  unknown. Token totals are independently null if any call's token counts are missing.

No task descriptions or raw worker outputs are saved by the recorder. Free-text
rationales and references still need the host's privacy policy. JSONL writes use
local operating-system file locks and surface I/O errors to
the caller. Decide how the host handles an unavailable telemetry destination;
never repeat completed work just to retry logging.

The JSONL writer appends; it does not replace earlier checkpoints. If the host
records pending and resumed phases, keep those for audit and pass one final
outcome per task/cohort into `compare_pairs()`. The helper rejects duplicate pairs
rather than silently picking a favorable phase.

This ledger is intentionally separate from `telemetry_db.json`, its illustrative
savings calculation, dashboard, and ambient improvement hooks. It adds no default
logging destination, automatic model calls, background process, or repository
write workflow.

## When to expand beyond observation

Start with a representative shadow sample from one real harness. Review agreement
and disagreement with operators before enabling a small allowlist of low-risk
deterministic tasks. Use the paired evaluation method and evidence criteria in
[Task Routing Evaluation](TASK_ROUTING_EVALUATION.md). Live cost and quality remain
unproven until that experiment captures complete usage and verified outcomes.
