# Capability Arbitrator 
[Created By: Ryan K McDonald](https://ryanmcdonald.ai)

## Route Bounded Work to the Capability That Fits

[![Status: Evaluation-Ready Prototype](https://img.shields.io/badge/Status-Evaluation--Ready%20Prototype-blue.svg)](#)
[![Stack: ADK 2.0 + MCP](https://img.shields.io/badge/Stack-ADK%202.0%20%2B%20MCP-blue.svg)](#)
[![Telemetry: Estimated + Measured](https://img.shields.io/badge/Telemetry-Estimated%20%2B%20Measured-orange.svg)](#)

This began as a Kaggle experiment around a hypothesis: some agent work belongs in deterministic code or tools, some needs a scoped LLM, and uncertain or risky work may need human review. The ADK prototype made that hypothesis concrete through conditional routing, approval checkpoints, and token telemetry.

The repository now also offers a small Python interface for observing task-routing decisions inside an existing agent harness. The experiment demonstrates routing mechanics; it does not establish production routing quality or real cost savings.

## Install and Try It

From a checkout containing these changes, use Python 3.11–3.13:

```bash
python -m pip install .            # core: Pydantic only
python -m pip install ".[agents]"  # optional real SDK integration
arbitrator agents-demo --offline --compare
```

The last command uses the actual Agents SDK and function-tool loop against an
explicit synthetic local API. It needs no account, and its fixture prices are not
real savings. Configure your own compatible endpoint and model for a live run.
[Install and Connect](docs/ADOPTION.md) covers provider settings, real harness
wiring, usage capture, approval hooks, and fresh-wheel installation checks.

## Our Approach

| Entry point | What it does | When to use it |
| :--- | :--- | :--- |
| **Task-routing library** — `from capability_arbitrator import arbitrate` | Matches explicit task requirements to host capabilities. Unique deterministic matches skip Scout. Ambiguous matches may ask a host-provided Scout. Defaults to shadow mode. | Integrating bounded tasks or issue sub-tasks into an existing harness. |
| **Kaggle ADK demonstration** — playground, `arbitrator run`, or FastAPI | Runs the original security screen, Scout, approval gates, execution branches, and dashboard telemetry. Most safe prompts still call Scout before deterministic execution. | Exploring the original experiment and graph behavior. |

The library returns a decision; the host retains execution, tools, credentials, verification, and approval handling. No model vendor is selected by the library. See [Task Routing Integration](docs/TASK_ROUTING.md) for the repository review, contracts, and a host example.

## What Makes It Different
Capability Arbitrator is not simply another multi-agent framework.

It combines:
* capability-based routing
* deterministic execution
* governance checkpoints
* telemetry provenance
* runtime outcome validation
* controlled optimization through offline learning loops

into a single execution architecture.

These are experimental mechanisms to test, rather than evidence that a route is already better. The new integration starts by observing recommendations alongside the existing workflow.

## Outcome Signals

The project tracks a mix of measured runtime values, deterministic checks and baseline estimates. The telemetry code labels token and cost comparisons as estimates when ADK or Gemini does not expose exact downstream token usage.

| Signal | Current Evidence | Confidence |
| :--- | :--- | :--- |
| **Capability routing** | The task API matches requirements before optional Scout use. The demo Scout emits a tag and confidence before graph execution. | Implemented |
| **Deterministic offload** | Demo Math and DevOps workers use Python/subprocess helpers. The task API can bypass Scout for a unique complete deterministic match. | Covered mechanics verified |
| **PII handling** | The demo's regex screen routes matching prompts to HITL before Scout. The task library relies on host privacy and risk policy. | Scoped detection and escalation |
| **Token/cost savings** | Demo telemetry uses a monolithic estimate. Task-routing records all reported Scout, worker, retry, verification, and other charges; incomplete totals remain unknown. | No real harness savings established |
| **Routing quality** | Offline BDD tests check graph mechanics. The task host smoke verifies three paired arithmetic tasks; representative live routing quality remains unmeasured. | Covered mechanics verified |
| **Self-healing security** | STRIDE Self-Healing CLI can audit, patch, verify and open a PR when explicitly enabled. | Experimental / opt-in |

See [docs/OUTCOMES.md](docs/OUTCOMES.md) for the full KPI definitions, evidence boundaries and dashboard metric map.

---

## Core Value Proposition

* **Capability-Scoped Execution:** Route each request to the smallest suitable execution branch.
* **Decision Visibility:** Record the Scout tag, confidence, token source and run source for each execution.
* **Deterministic Routing:** The task API bypasses Scout for a unique complete deterministic match. In the original graph, math and DevOps workers are deterministic, but most prompts still incur Scout usage.
* **Prototype Guardrails:** Built-in regex PII detection, confidence-based human-in-the-loop (HITL) escalation, runtime output compliance checks and KPI auditing.

---

## Core Architecture

For an existing harness, the new boundary is:

```text
Bounded task + available capabilities -> rules -> optional Scout -> decision
  -> host approval / existing flow / selected worker -> verify -> record outcome
```

Shadow mode retains the existing flow for low-risk work. High, unknown, or externally consequential risk returns `human_review` in both modes. The host must honor that gate. The routing library does not invoke workers or authenticate approvals.

The preserved ADK demonstration follows this lifecycle:

```text
Security Screen -> Scout -> Scout Supervisor -> Router -> Execution Node
  -> Compliance Judge -> Product KPI Auditor -> Telemetry Watchdog
```

This is the central idea: **Scout decides, gates govern, nodes execute, telemetry proves or challenges the decision.**


## Product Documentation Suite

Explore our guides to understand, develop, and deploy the Capability Arbitrator:

| Document | Purpose | Key Highlights |
| :--- | :--- | :--- |
| [System Architecture](docs/ARCHITECTURE.md) | Architecture map and system boundaries | Runtime graph, improvement surfaces, deployment boundaries |
| [Install and Connect](docs/ADOPTION.md) | External adoption path | Lightweight install, compatible API adapter, real SDK integration, and clean-install proof |
| [Task Routing Integration](docs/TASK_ROUTING.md) | Review and Python host integration | Requirements, capability registry, shadow mode, fallback, approval and telemetry contracts |
| [Task Routing Evaluation](docs/TASK_ROUTING_EVALUATION.md) | Baseline and evidence | Reproducible local comparison, limits, and criteria for a controlled active trial |
| [Core Runtime Graph](docs/CORE_RUNTIME_GRAPH.md) | Detailed live graph behavior | Security screen, Scout, router, compliance judge, KPI auditor, watchdog |
| [Improvement Surfaces](docs/IMPROVEMENT_SURFACES.md) | STRIDE/Flywheel operating model | Command mode, ambient mode, enablement flags, current limitations |
| [Developer Portal](docs/DEVELOPMENT.md) | Local setup, skills development, and MCP configuration | Filesystem MCP servers, AST quality checker, git hooks |
| [Verification and Testing](docs/TESTING.md) | Quality assurance and evaluation scorecards | BDD Gherkin specs, manual QA script checklists, LLM-as-a-Judge |
| [Security & Privacy](docs/SECURITY.md) | GDPR PII filtration and STRIDE audits | Regex filtration screen, HITL escalation, threat modeling reports |
| [Deployment Guide](docs/DEPLOYMENT.md) | Manual ADK deployment | Agent Runtime, GitHub validation, production deploy gates |
| [Rubric & Compliance](docs/RUBRIC.md) | Kaggle Capstone alignment and validations | Clickable file/line citations mapping requirements to the codebase |

---

## Opt-In Self-Healing Security

When explicitly enabled, the system can audit its own codebase for vulnerabilities using the STRIDE threat model, generate a targeted security patch, run the test suite to verify it, and open a pull request — all from a single command. See [`docs/STRATEGY.md`](docs/STRATEGY.md) for the full escalating-autonomy design and safety gates.

```bash
uv run arbitrator stride-heal app/agent.py --mode audit_only   # print STRIDE report
uv run arbitrator stride-heal app/agent.py --mode apply_patch  # write + verify locally
```

Both improvement features (STRIDE Self-Healing and Quality Flywheel) support a three-layer runtime surface control:

| Layer | Toggle | Behavior when disabled |
| :--- | :--- | :--- |
| **Master** | `enabled: false` in YAML | Complete no-op — no LLM calls, no file writes |
| **Arbitrator** | `arbitrator.enabled: false` | CLI returns a clear "disabled" message |
| **Ambient** *(experimental)* | `ambient.enabled: false` | Background observer stays silent |

The **[EXPERIMENTAL] ambient supervisor** is a telemetry hook that observes saved runs when enabled. In the current implementation it logs Flywheel and STRIDE signals; patching and PR creation remain CLI-controlled. Enable per-feature via `config/quality_flywheel.yaml` or `config/stride_self_healing.yaml`. See [`docs/IMPROVEMENT_SURFACES.md`](docs/IMPROVEMENT_SURFACES.md) for design details.

---

## Integrate Into an Existing Harness

Install the core with `python -m pip install .`, then run the earlier arithmetic contract example:

```bash
uv run python scripts/task_routing_example.py
uv run python scripts/task_routing_example.py --mode active
uv run python scripts/task_routing_example.py --mode active --risk high
```

The first command recommends `python_math` while the existing host executes. The
second applies that route. The third stops at `human_review`. This local host uses
the same Python math helper in both baseline and candidate paths; it makes no LLM
calls. Replace its `existing_agent` stand-in with your harness and capture real
usage before drawing cost or quality conclusions.

```python
from capability_arbitrator import Capability, Task, arbitrate

task = Task(task_id="issue-42-lint", description="Lint the changed Python files",
            requirements={"python_lint"}, risk="low")
capabilities = [Capability(capability_id="repo_linter", kind="deterministic",
                           satisfies={"python_lint"}, description="Host-owned lint check")]
decision = arbitrate(task, capabilities)  # shadow is the default
assert decision.route == "existing_agent"
assert decision.recommended_capability == "repo_linter"
```

The host supplies trusted requirements and risk labels. Register precise bounded
tools for linting, formatting, tests, arithmetic, or search when available.
[The integration guide](docs/TASK_ROUTING.md) covers recording the actual outcome.

## Run the ADK Demonstration

### 1. Install CLI
Install the project dependencies using the package manager:
```bash
agents-cli install
uv sync --locked --extra demo
```

### 2. Launch The ADK Playground
Start the ADK development UI:
```bash
agents-cli playground
```
Open `http://127.0.0.1:8080/dev-ui`.

### 3. Launch The Standalone Telemetry Dashboard
Run the custom telemetry dashboard:
```bash
uv run arbitrator dashboard
```
Open `http://127.0.0.1:8000/`.

### 4. Launch The Unified FastAPI Service
Run the combined ADK API, Pub/Sub endpoint and telemetry dashboard:
```bash
uv run uvicorn app.fast_api_app:app --host 127.0.0.1 --port 8000
```

| URL | What It Serves |
| :--- | :--- |
| `http://127.0.0.1:8000/` | ADK web UI root |
| `http://127.0.0.1:8000/dashboard` | Custom telemetry dashboard |
| `http://127.0.0.1:8000/api/run` | Streaming dashboard execution endpoint |
| `http://127.0.0.1:8000/api/metrics` | Local telemetry history |

### 5. View The Dashboard In The Cloud
The unified FastAPI service (including `/dashboard`) can be deployed to Cloud Run. Once deployed, the dashboard lives at `/dashboard` on the service URL printed by the deploy command:
```text
https://<service-url>/dashboard
```
Retrieve the URL anytime with `uv run python scripts/deploy_agent.py status --target cloud_run`. See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md#finding-the-deployed-dashboard-url) for the full Cloud Run workflow.

---

## Bring It Into Your Own Workflow

Start with a task your agent already performs, such as linting changed files or
running a test suite. Describe what the task requires, register an existing worker,
and call `arbitrate()` before execution. The interface returns a decision that your
current harness can inspect and act on, while the harness keeps control of its
tools, model clients, verification, and approvals.

Shadow mode gives you a practical first step: low-risk work follows the existing
execution path while you collect recommendations and actual outcomes. Review where
the router agrees or disagrees with your expectations, then compare completion
quality, total cost, and latency before trying an active route. The host must
continue to hold risky or externally consequential work for human approval.

The provided SDK integration handles dispatch, usage capture, verification, and
reporting. Your host supplies its task requirements, available workers, acceptance
criteria, and authenticated approval hook. The
[installed search example](capability_arbitrator/examples/repository_search.py)
and [adoption guide](docs/ADOPTION.md) show the full connection, with fresh-wheel
checks that run outside the source import path. Start with one task family and
use results from your own workload to decide where arbitration is worth expanding.
