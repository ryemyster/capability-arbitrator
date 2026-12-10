# System Architecture
### Capability Routing, Governance, Telemetry, and Opt-In Improvement Loops

The Capability Arbitrator began as a Kaggle experiment that made capability routing, approval gates, and telemetry concrete. It now has two entry points: the preserved ADK demonstration and a Python task-routing library for existing harnesses. Separate opt-in improvement surfaces can review demo telemetry or source files and suggest changes.

This document is the architecture map. Use the linked reference docs for deeper implementation details.

---

## Optional Adoption Components

The core depends only on Pydantic. The `openai` extra adds a configurable Chat
Completions client, metered transports, explicit price sources, and bounded
retries. The `agents` extra supplies the real Agents SDK runner integration with
function tools, verification, host approval hooks, and separate worker/verifier
capture. The `demo` extra retains the Kaggle ADK/GCP runtime. The core CLI loads
heavy components only for commands that request them.

The installed search example can use a configured endpoint or an explicit
synthetic loopback fixture. Fixture provenance is saved on every outcome. The
integration disables SDK trace export per run, keeps task records independent
from the dashboard, and leaves model settings in the ADK graph unchanged.
See [Install and Connect](ADOPTION.md) for the supported non-streaming scope.

## Architecture at a Glance

```mermaid
graph TD
    classDef runtime fill:#0f172a,stroke:#38bdf8,stroke-width:1px,color:#38bdf8;
    classDef ops fill:#172554,stroke:#3b82f6,stroke-width:1px,color:#93c5fd;
    classDef store fill:#1f2937,stroke:#94a3b8,stroke-width:1px,color:#e5e7eb;

    User[User, API, or Pub/Sub Prompt] --> Graph[Core Runtime Graph]:::runtime
    Graph --> Telemetry[Telemetry Store]:::store
    Telemetry --> Dashboard[Live Telemetry Dashboard]:::runtime
    Telemetry --> Ambient[Optional Ambient Observers]:::ops
    Operator[Operator, CI, Cron, or Scheduler] --> Commands[Optional Command Workflows]:::ops
    Commands --> Repo[Verified Local Change or PR]:::store
    Host[Existing Harness: Bounded Task and Capability Registry] --> TaskRouter[Task Routing Library]:::runtime
    TaskRouter --> Decision[Recommendation and Effective Route]:::runtime
    Decision --> HostExec[Host Approval, Execution, and Verification]
    HostExec --> TaskLedger[Separate Task JSONL Ledger]:::store
```

The ADK graph executes its branches. The task library returns a decision to the
host, which retains execution and safety controls. Task records are separate from
the demo's estimated dashboard metrics and do not trigger improvement hooks.

---

## Primary Boundaries

| Area | What It Is | Runs Automatically? | Can Write Files or Open PRs Today? | Details |
| :--- | :--- | :--- | :--- | :--- |
| Task routing | Stateless Python interface in [`src/capability_arbitrator/`](../src/capability_arbitrator/) | Only when called by the host; shadow by default | Optional local telemetry append only; no worker execution or PR creation | [Task Routing](TASK_ROUTING.md) |
| Core runtime graph | The ADK demonstration in [`app/agent.py`](../app/agent.py) | Yes, for every graph invocation | Coding/MCP branches expose filesystem tools; DevOps can run subprocesses | [Core Runtime Graph](CORE_RUNTIME_GRAPH.md) |
| STRIDE/Flywheel command surface | Explicit CLI commands run by an operator, CI job, cron job, or scheduler | No, command must be invoked | Yes, when enabled and mode allows it | [Improvement Surfaces](IMPROVEMENT_SURFACES.md) |
| STRIDE/Flywheel ambient surface | Experimental event-driven observer called after `save_run()` | Yes, but only while the app process is running and telemetry is saved | No, current implementation observes and logs only | [Improvement Surfaces](IMPROVEMENT_SURFACES.md) |
| Pub/Sub ingress | FastAPI endpoint that converts an event payload into a graph run | Yes, when an external service posts to `/pubsub` | No, it only starts the core graph | [Ambient Triggers](AMBIENT_TRIGGERS.md) |

In Google-style ambient-agent language, "ambient" means the system reacts to events in the background instead of waiting for a direct user prompt. In this repository, ambient means **event-driven observation inside the running app process**. It is not a separate continuously running daemon.

---

## Document Map

| Read This | For This Question |
| :--- | :--- |
| [Core Runtime Graph](CORE_RUNTIME_GRAPH.md) | How does a user request move through security screening, Scout classification, routing, compliance checks, KPI audit, and the watchdog? |
| [Task Routing](TASK_ROUTING.md) | How can an existing harness ask for a task recommendation without adopting the ADK graph? |
| [Task Routing Evaluation](TASK_ROUTING_EVALUATION.md) | What did the local baseline comparison establish, and what remains unmeasured? |
| [Improvement Surfaces](IMPROVEMENT_SURFACES.md) | How do STRIDE Self-Healing and Quality Flywheel work in command mode versus ambient mode? |
| [Ambient Triggers](AMBIENT_TRIGGERS.md) | How does `/pubsub` receive an external event and start a normal graph run? |
| [Outcomes](OUTCOMES.md) | What metrics are currently tracked, and which claims are measured, estimated, or experimental? |
| [Security](SECURITY.md) | How do PII detection, HITL escalation, STRIDE analysis, and self-healing safety gates work? |
| [Deployment](DEPLOYMENT.md) | How should the system be validated locally and deployed manually through ADK tooling? |

---

## Core Runtime Summary

This section describes the Kaggle demonstration. Its configured skill instructions
and MCP toolset objects are constructed at startup; execution then follows one
branch. It does not route through the task library automatically.

```mermaid
graph TD
    Start([Prompt]) --> Security[Security Screen]
    Security -->|safe| Scout[Scout Classifier]
    Security -->|PII detected| Approval[HITL Approval]
    Scout --> Supervisor[Confidence Gate]
    Supervisor -->|continue| Router[Router]
    Supervisor -->|low confidence| Approval
    Router --> Capability[Selected Capability Node]
    Capability --> Compliance[Compliance Judge]
    Approval --> Compliance
    Compliance --> KPI[Product KPI Auditor]
    KPI --> Watchdog[Telemetry Watchdog]
    Watchdog --> Return([Response])
```

The graph constructs available nodes and toolsets at startup. For each request, only the selected routed branch executes. See [Core Runtime Graph](CORE_RUNTIME_GRAPH.md) for the full graph and component inventory.

---

## Improvement Surface Summary

STRIDE Self-Healing and Quality Flywheel each have two usage surfaces:

| Surface | How It Starts | What It Does Today |
| :--- | :--- | :--- |
| Command mode | `uv run arbitrator stride-heal <file>` or `uv run arbitrator flywheel` | Can audit, write, verify, and open PRs when explicitly enabled. |
| Ambient mode | `save_run()` calls the ambient observer after telemetry is persisted | Observes and logs signals only. It does not patch, write few-shots, validate changes, or open PRs today. |

Plain-English rule: **use command mode when you want repository changes; use ambient mode when you want the running app to notice and log signals after normal agent runs.**

See [Improvement Surfaces](IMPROVEMENT_SURFACES.md) for the enablement flags, command diagrams, ambient observer diagram, and current limitations.

---

## Runtime Surfaces

| Surface | Command | URL / Effect |
| :--- | :--- | :--- |
| Task-routing function | `from capability_arbitrator import arbitrate` | No server, credential setup, or model calls unless the host supplies a Scout and rules cannot choose. |
| Local host example | `uv run python scripts/task_routing_example.py` | Shadow recommendation and verified arithmetic through the existing host stand-in. |
| ADK playground | `agents-cli playground` | `http://127.0.0.1:8080/dev-ui` |
| Standalone dashboard | `uv run arbitrator dashboard` | `http://127.0.0.1:8000/` |
| Unified FastAPI service | `uv run uvicorn app.fast_api_app:app --host 127.0.0.1 --port 8000` | `/`, `/dashboard`, `/api/run`, `/api/metrics`, `/pubsub` |
| STRIDE command mode | `uv run arbitrator stride-heal <file>` | Offline audit/patch/verify/PR path when enabled. |
| Flywheel command mode | `uv run arbitrator flywheel` | Offline telemetry improvement path when enabled. |

In the unified FastAPI service, `/` is the ADK web UI root and `/dashboard` is the custom telemetry dashboard. In the standalone dashboard app, `/` is the custom telemetry dashboard.

---

## Current Implementation Boundaries

| Area | Boundary |
| :--- | :--- |
| Ambient mode | Observes and logs only; it does not currently perform the CLI write/patch/PR workflows. |
| STRIDE ambient target selection | Requires `target_file` in telemetry; most normal graph runs do not currently populate that field. |
| Pub/Sub | `/pubsub` decodes a prompt and starts the core graph. It does not parse GitHub pull-request diffs by itself. |
| Flywheel mode label | `QUALITY_FLYWHEEL_MODE` is loaded by config, but the current CLI path does not branch on `observe_only`, `optimize`, or `open_pr`. |
| Telemetry storage | Demo uses `telemetry_db.json`. Task records optionally append to a host-selected JSONL file with local file locking. Neither is a managed audit service. |
| Token savings | Monolithic comparison is a baseline estimate, not a measured cloud bill. |
| Host task policy | Requirements, risk, availability, and worker permissions come from trusted host code. The library does not infer them from arbitrary task text. |
| Scout | Only ambiguous eligible matches use a callback. The provided compatible adapter supplies HTTP timeouts, bounded retries, and per-attempt metering; custom callbacks retain that responsibility. |
| Approval | The task API returns `human_review`; the host must hold execution and authenticate approval. The demo retains its ADK interruption flow. |
| Python imports | The library has its own `capability_arbitrator` namespace. Importing it does not initialize the demo, ADK models, or MCP tools. The original `app` entry point remains unchanged. |

## Task Routing Flow

```mermaid
flowchart TD
    Task[Bounded task with trusted requirements and risk] --> Risk{Low risk and no external consequences?}
    Risk -->|No or unknown| Human[Host human review queue]
    Risk -->|Yes| Match[Filter available capabilities satisfying every requirement]
    Match --> Prefer[Prefer complete deterministic matches]
    Prefer --> Unique{Unique match?}
    Unique -->|Yes| Recommend[Recommendation]
    Unique -->|Multiple| Scout{Host Scout available?}
    Scout -->|Yes| Classify[Classify only eligible matches]
    Classify -->|Valid and confident| Recommend
    Classify -->|Unavailable, invalid, or uncertain| Existing[Existing harness flow]
    Scout -->|No| Existing
    Prefer -->|No match| Existing
    Recommend --> Approval{Capability requires approval?}
    Approval -->|Yes| Human
    Approval -->|No| Mode{Mode}
    Mode -->|Shadow| Existing
    Mode -->|Active| Worker[Host executes registered worker]
    Existing --> Verify[Host verifies and records actual outcome]
    Worker --> Verify
```

The host can register code tools, scoped LLM workers, or both. Labels such as
`python_lint` and `document_summary` describe capabilities rather than vendors.
The [integration guide](TASK_ROUTING.md) explains contracts and failure behavior.
