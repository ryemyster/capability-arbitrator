# Kaggle Competition Objectives Tracker

This document tracks our progress against the master rubric in [docs/RUBRIC.md](docs/RUBRIC.md). It outlines what we have completed, details where and how it was implemented in the code (with clickable citations), and lists outstanding items.

---

## 1. Complete Architecture & Governance Audit

### Section A: Core Architecture (ADK 2.0)

*   **[x] Uses ADK 2.0 Graph (Workflow)**
    *   *What:* The agent is constructed as a conditional flowchart (nodes and edges) rather than a flat script.
    *   *Citation:* Completed in [app/agent.py](app/agent.py) where `root_workflow` is defined. *(Completed: Phase 13 [Telemetry Watchdog Node for Runtime Budget Guardrail] in [app/app_utils/watchdog_utils.py](app/app_utils/watchdog_utils.py); hardened to prevent model configuration leaking across sessions.)*
*   **[x] Implements Conditional Branching**
    *   *What:* Dynamic routing based on intent (routing "math" to calculations, "research" to LLM analysis, etc.).
    *   *Citation:* Completed in [app/agent.py:L125-136](app/agent.py#L125-136) via `router_node` and conditional edges in [L252-267](app/agent.py#L252-267). *(Completed: Phase 14 [Scout Supervisor confidence gate and Scout module split] in [app/app_utils/scout_utils.py](app/app_utils/scout_utils.py), [app/app_utils/scout_supervisor_utils.py](app/app_utils/scout_supervisor_utils.py), and [app/agent.py](app/agent.py))* *(Completed: Outcome hardening [deterministic math route] in [app/app_utils/math_node_utils.py](app/app_utils/math_node_utils.py) and [app/app_utils/config_loader.py](app/app_utils/config_loader.py))*
*   **[x] Includes a Human-in-the-Loop (HITL) Node**
    *   *What:* A state hook that pauses execution for high-risk actions (like deleting databases) to await human permission.
    *   *Citation:* Completed via `approval_node` utilizing `RequestInput` in [app/app_utils/approval_utils.py](app/app_utils/approval_utils.py). *(Completed: Phase 14 [Low-confidence Scout decisions route to HITL approval] in [app/app_utils/scout_supervisor_utils.py](app/app_utils/scout_supervisor_utils.py))* *(Hardened: Phase 19 [Playground checkpoints persist gate outcomes, workflow state preserves Scout's route and original prompt, unique interrupt IDs support sequential gates, and binary approval does not make the operator choose routing] in [app/app_utils/approval_utils.py](app/app_utils/approval_utils.py), [app/app_utils/telemetry.py](app/app_utils/telemetry.py), and [tests/unit/test_arbitrator.py](tests/unit/test_arbitrator.py))*

### Section B: Specialization (Skills)

*   **[x] Features at least one custom Agent Skill**
    *   *What:* A domain-specific skill with specialized system instructions.
    *   *Citation:* Completed in [app/skills/researcher/SKILL.md](app/skills/researcher/SKILL.md) (Specialized academic literature parsing SOP).
*   **[x] Skill utilizes Progressive Disclosure**
    *   *What:* Execution selects a skill-specific LLM branch and its scoped context. The current graph constructs agents and reads configured skill instructions at startup; it does not defer all file loading until after routing.
    *   *Citation:* Completed in [app/agent.py:L215-223](app/agent.py#L215-223) via loading skill instructions dynamically only at runtime execution.
*   **[x] Includes Few-Shot Examples in the Skill**
    *   *What:* Providing sample inputs/outputs in the skill folder to guide the LLM's formatting.
    *   *Citation:* Completed in [app/skills/researcher/few_shots.json](app/skills/researcher/few_shots.json) and dynamically appended to the agent's prompt in [app/agent.py:L81-113](app/agent.py#L81-113).

### Section C: Interoperability (Model Context Protocol)

*   **[x] Connects to at least one MCP Server**
    *   *What:* Connects to an external service (a local filesystem MCP server in this case).
    *   *Citation:* Completed in [app/agent.py:L187-204](app/agent.py#L187-204) via `coding_node` and `mcp_node` tool definitions.
*   **[x] Agent uses MCP tools**
    *   *What:* The agent queries or modifies the environment using MCP actions (such as listing files or reading files).
    *   *Citation:* Verified by [tests/integration/test_routing_bdd.py:L32-36](tests/integration/test_routing_bdd.py#L32-36) where workspace file indexing is tested.

### Section D: Security & Safety

*   **[x] Implements a Security Screen**
    *   *What:* Pre-execution regex checking to detect PII (like SSNs) and route covered matches to approval. Expanded to support GDPR-scoped items (SSNs, Emails, Phone Numbers, Credit Cards, IP Addresses).
    *   *Citation:* Completed in [app/agent.py:L225-244](app/agent.py#L225-244) and verified by unit tests in [tests/unit/test_config_loader.py](tests/unit/test_config_loader.py).
*   **[x] Uses a Persistent Context file (`CONTEXT.md`)**
    *   *What:* Permanent baseline rules that govern the agent's runtime instructions.
    *   *Citation:* Completed in a local `.agents/CONTEXT.md` workspace file (not published in this repository) and linked in [agents-cli-manifest.yaml](../agents-cli-manifest.yaml).
*   **[x] (Optional) Implements a STRIDE Threat Modeling skill**
    *   *What:* A security analysis capability to automatically assess code for threat vectors.
    *   *Citation:* *(Completed: Phase 10 [STRIDE Threat Modeling Skill] in [app/skills/stride/SKILL.md](app/skills/stride/SKILL.md))*

### Section E: Quality & Evaluation

*   **[x] Uses Gherkin syntax for Behavior-Driven Development (BDD)**
    *   *What:* Natural-language BDD testing scenarios.
    *   *Citation:* Completed in [tests/integration/features/routing.feature](tests/integration/features/routing.feature) and resolved in [tests/integration/test_routing_bdd.py](tests/integration/test_routing_bdd.py). *(Completed: Phase 14 [Mocked Scout confidence support for BDD routing] in [tests/conftest.py](tests/conftest.py))*.
*   **[x] Provides an Evaluation Scorecard**
    *   *What:* An autonomous validation system that generates traces and evaluates routing outcomes.
    *   *Citation:* Completed via BDD test outcomes and verified in [tests/scripts/phase5-enterprise-telemetry-and-logging/test_telemetry.py](tests/scripts/phase5-enterprise-telemetry-and-logging/test_telemetry.py). *(Completed: Phase 6 [Autonomous Red-Teaming & LLM-as-a-Judge Loop] in [tests/scripts/phase6-deep-testing/test_deep_testing.py](tests/scripts/phase6-deep-testing/test_deep_testing.py))*. *(Completed: Phase 12 [Expanded Evaluation Scorecard Metrics: latency_seconds, token_efficiency, pii_redaction_accuracy] in [tests/eval/eval_config.yaml](tests/eval/eval_config.yaml))*. *(Completed: Phase 13 [Telemetry Watchdog recovery compliance metric and deterministic unit coverage] in [tests/eval/eval_config.yaml](tests/eval/eval_config.yaml) and [tests/unit/test_watchdog_utils.py](tests/unit/test_watchdog_utils.py))*. *(Completed: Phase 14 [Scout confidence gate and deterministic offload scorecard hardening] in [tests/eval/eval_config.yaml](tests/eval/eval_config.yaml) and [tests/scripts/phase12-eval-scorecard/test_eval_scorecard.py](tests/scripts/phase12-eval-scorecard/test_eval_scorecard.py))*.
*   **[x] Expanded Unit Tests**
    *   *What:* Additional developer-written tests targeting critical utility functions.
    *   *Citation:* Completed in [tests/unit/test_arbitrator.py](tests/unit/test_arbitrator.py). *(Completed: Phase 14 [Scout Supervisor unit and phase tests plus stale math module cleanup] in [tests/unit/test_scout_supervisor_utils.py](tests/unit/test_scout_supervisor_utils.py), [tests/scripts/phase14-scout-supervisor/test_scout_supervisor.py](tests/scripts/phase14-scout-supervisor/test_scout_supervisor.py), and [tests/unit/test_math_utils.py](tests/unit/test_math_utils.py))*. *(Completed: Issue #23 [ComplianceJudge runtime output safety gate with 13 unit tests covering secret detection and auto-heal routing] in [tests/unit/test_compliance_judge_utils.py](tests/unit/test_compliance_judge_utils.py))*. *(Completed: Issue #20 [Product Agent KPI auditor with 17 unit tests covering all 5 KPI thresholds and telemetry persistence] in [tests/unit/test_product_agent_utils.py](tests/unit/test_product_agent_utils.py))*. *(Completed: Issue #18 [Quality Flywheel autonomic optimizer with 15 unit tests covering detect/generate/write/validate/revert pipeline stages, all LLM calls mocked] in [tests/unit/test_flywheel_utils.py](tests/unit/test_flywheel_utils.py))*. *(Completed: Issue #16 [STRIDE Self-Healing autonomic security loop with 14 unit tests covering config loading, env override, STRIDE table parsing, LLM-mocked audit/patch, apply/revert, and GitHub flag validation] in [tests/unit/test_patch_agent_utils.py](tests/unit/test_patch_agent_utils.py))*. *(Completed: Phase 19 [HITL persistence, resume deduplication, and dashboard refresh regression coverage] in [tests/unit/test_telemetry.py](tests/unit/test_telemetry.py) and [tests/unit/test_dashboard.py](tests/unit/test_dashboard.py))*.
*   **[x] Code passes Automated Linting**
    *   *What:* Running `agents-cli lint` cleanly.
    *   *Citation:* Completed via typing and formatting resolutions in [app/agent_runtime_app.py:L62-108](app/agent_runtime_app.py#L62-108) and [app/agent.py](app/agent.py).

### Section F: Deployment & Production

*   **[x] Successfully configured for Agent Runtime deployment**
    *   *What:* Hosting the agent on Google Cloud so it is live.
    *   *Citation:* *(Completed: Phase 5 [Remote Agent Runtime deployment configuration] in [agents-cli-manifest.yaml](agents-cli-manifest.yaml) and [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md))*
*   **[x] CI/CD Pipeline (GitHub Actions)**
    *   *What:* Automate testing and deployment using GitHub Actions workflows.
    *   *Citation:* *(Completed: Phase 4 [CI/CD via GitHub Actions] in [.github/workflows/](.github/workflows/))*
*   **[x] (Optional) Uses a FastAPI Manager Dashboard**
    *   *What:* A frontend user interface to monitor and resume paused tasks.
    *   *Citation:* *(Completed: Phase 9 [FastAPI Telemetry Dashboard & HUD] in [app/fast_api_app.py](app/fast_api_app.py) and [app/templates/index.html](app/templates/index.html)) -- Enhanced with dynamic token saturation tracking (TSR), tool bloat calculations, and verbose streaming traces matching the outcomes in [docs/OUTCOMES.md](docs/OUTCOMES.md).* *(Hardened: Phase 19 [Five-second external-run refresh and approved/denied HITL counters] in [app/templates/index.html](app/templates/index.html))*
*   **[x] Uses Pub/Sub for event-driven "Ambient" triggers**
    *   *What:* Automatically triggers agent runs in response to webhooks or messages.
    *   *Citation:* *(Completed: Phase 11 [Pub/Sub Event Integration] in [app/fast_api_app.py](app/fast_api_app.py) and [app/app_utils/routing_utils.py](app/app_utils/routing_utils.py))*

---

## 2. Outstanding Rubric Checklist

The following items are still required to achieve a gold-standard project submission:

The checked items above record historical implementation against the Kaggle
rubric. They are not current proof of cloud availability, production readiness,
live routing accuracy, or real cost savings. The 2026-12-05 local review verified
the starting 141-test offline suite; live deployment and paid-model comparisons
were not verified in that review.

## 3. Phase 20: practical task integration

- [x] Expose a bounded task-routing function independent of the demo runner.
  *(Completed: `arbitrate` and validated task/capability contracts in [src/capability_arbitrator/](../src/capability_arbitrator/), packaged via [pyproject.toml](../pyproject.toml) and included in existing AST quality checks. The demo's imports are preserved.)*
- [x] Add deterministic-first matching, an optional ambiguous-match Scout, shadow
  mode, safe fallback, and explicit human-review instructions.
  *(Completed: Phase 20 routing policy in [router.py](../src/capability_arbitrator/router.py), covered by [test_task_routing.py](../tests/unit/test_task_routing.py).)*
- [x] Record actual execution separately from recommendations, including all
  reported usage, charges, retries, verification, latency, and human overrides.
  *(Completed: Phase 20 contracts and accounting in [models.py](../src/capability_arbitrator/models.py) and [telemetry.py](../src/capability_arbitrator/telemetry.py); unknowns remain null.)*
- [x] Supply an executable host example, paired local smoke, local metric, and QA.
  *(Completed: [task_routing_example.py](../scripts/task_routing_example.py), [task_routing_config.yaml](../tests/eval/task_routing_config.yaml), [phase test](../tests/scripts/phase20-task-routing/test_task_routing.py), and [manual QA](../tests/manual_test_scripts/phase20-task-routing/QA_task_routing.md). Results and limits are recorded in [TASK_ROUTING_EVALUATION.md](TASK_ROUTING_EVALUATION.md).)*
- [x] Provide a real harness connection for Scout/worker usage, HTTP timeouts, and
  host-authenticated approval hooks.
  *(Completed: Phase 21 [compatible adapter](../src/capability_arbitrator/adapters/openai.py) and [Agents SDK integration](../src/capability_arbitrator/integrations/agents.py); per-decision approval binding is covered by isolated SDK checks. A host still supplies its identity/authentication mechanism.)*
- [ ] Collect representative shadow evidence and a real paired baseline with
  complete prices/charges, verified quality, and meaningful latency distributions.
- [ ] Agree rollout thresholds before expanding a small low-risk active allowlist.

## 4. Phase 21: external adoption increments

- [x] Lightweight core install, with demo dependencies optional.
  *(Completed: [pyproject.toml](../pyproject.toml) extras and lazy [core CLI](../src/capability_arbitrator/cli.py); fresh-wheel checks verify no Google or model SDK in the core environment.)*
- [x] Optional compatible Scout/text adapter with explicit endpoint, key, model,
  timeout, structured-output mode, and retry configuration.
  *(Completed: [adapters](../src/capability_arbitrator/adapters/), tested through actual SDK HTTP requests.)*
- [x] Per-attempt usage and explicit provider/configured pricing, with unknowns
  preserved and worker/verifier calls captured separately.
  *(Completed: [metering.py](../src/capability_arbitrator/adapters/metering.py), [transports](../src/capability_arbitrator/adapters/transport.py), and [isolated checks](../tests/core/). Fixture data is labeled in every outcome.)*
- [x] Complete existing-harness example with real SDK tool execution, deterministic
  dispatch, verification, review gates, and reports.
  *(Completed: [installed repository-search example](../src/capability_arbitrator/examples/repository_search.py), using the actual Agents SDK Runner and the same bounded search tool in both paths.)*
- [x] Focused adapter/harness checks, isolated installation proof, local evaluation,
  CI coverage, and timestamped QA scripts.
  *(Completed: [check_adoption.py](../scripts/check_adoption.py), [phase entry point](../tests/scripts/phase21-adoption/test_adoption.py), [manual QA](../tests/manual_test_scripts/phase21-adoption/QA_adoption.md), [local metric](../tests/eval/adoption_config.yaml), and [adoption guide](ADOPTION.md).)*

All five software increments are implemented. Representative paid-provider quality
and cost evidence, live host authentication integration, broad active rollout,
and cloud deployment verification remain separate follow-up work. These evidence
limits preserve the Kaggle experiment's purpose. Existing repository-wide lint
debt also remains outstanding.
 
---
*Last Updated: 2026-12-05 (Added bounded task integration and separated historical Kaggle implementation from live adoption evidence).*
