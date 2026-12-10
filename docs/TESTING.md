# Verification & QA Suite (Capability Arbitrator)
### Testing Agent Graphs & Non-Deterministic Workflows

Because Large Language Models generate text probabilistically, standard unit tests expecting exact string matches are insufficient for agent verification. The Capability Arbitrator uses an offline-first **decoupled testing architecture** that separates logic/routing validation from external API dependencies and live model reasoning.

## Phase 21 Adoption Checks

The isolated suite exercises actual compatible clients and the real Agents SDK
against explicitly synthetic HTTP fixtures. It covers request settings, retries,
unknown billing, Scout fallback, tool execution, verifier charges, review gates,
concurrency, and key redaction. Fresh-wheel checks use separate core-only and SDK
environments; neither installs Google dependencies.

```bash
uv run --extra agents python tests/scripts/phase21-adoption/test_adoption.py
```

[Install and Connect](ADOPTION.md) documents the local grader and installation
evidence. Fixture replies/prices are synthetic and establish no live quality or
savings. Run the complete demo-plus-adoption suite with
`uv run --extra demo --extra agents pytest`; the cloud mocks remain scoped to the
existing root conftest, while `--confcutdir=tests/core` isolates adoption checks.

## Bounded task integration checks

Phase 20 adds a separate Python task-routing interface. Run its focused contract,
accounting, import-isolation, host-dispatch, and AST/branch-safety checks with:

```bash
uv run python tests/scripts/phase20-task-routing/test_task_routing.py
```

These tests stub only the optional Scout callback; they test requirement rules,
approval instructions, fallback, and complete usage aggregation rather than LLM
response quality. They include a case where Scout overhead makes a candidate more
expensive, missing-pricing cases, and concurrent local JSONL writes. The complete
host example executes the same local arithmetic helper in both baseline
and candidate paths. The new library does not initialize the ADK graph on import.

[Task Routing Evaluation](TASK_ROUTING_EVALUATION.md) documents the reproducible
paired smoke and its agents-cli local metric grader. That evaluation needs no
model credentials and cannot establish real Scout quality or LLM savings. Use
[QA_task_routing.md](../tests/manual_test_scripts/phase20-task-routing/QA_task_routing.md)
for terminal checks. All new unit/integration tests also run in the existing
`uv run --extra demo --extra agents pytest tests/unit tests/integration` suite; no CI service was added.

---

## Testing Hierarchy

Our verification strategy divides testing into three distinct zones, moving from instant offline checks to slow, manual, or environment-dependent integration:

```mermaid
graph TD
    A["Test Invocation"] --> B["1. Unit Tests (Local & Offline)"]
    A --> C["2. Graph / BDD Tests (Mocked & Offline)"]
    A --> D["3. E2E / Infra Tests (Live / Environment-Dependent)"]

    B --> B1["Math, Regex, Config Parsers"]
    C --> C1["Gherkin Scenarios via pytest-bdd"]
    C --> C2["Mock GenAI Client & Auth overrides"]
    D --> D1["FastAPI Server E2E (Uvicorn)"]
    D --> D2["GCP Credentials & Vertex AI endpoints"]

    style B fill:#d4edda,stroke:#28a745
    style C fill:#d4edda,stroke:#28a745
    style D fill:#f8d7da,stroke:#dc3545
```

| Layer | Execution Mode | Scope & Objectives | How It Runs |
| :--- | :--- | :--- | :--- |
| **1. Default CI Tests** | Offline (Default) | Validates unit and integration coverage while excluding legacy phase scripts. | `uv run --extra demo --extra agents pytest` |
| **2. Unit Tests** | Offline | Validates math helpers, PII screen regexes, config parsing, and file utilities. | `uv run --extra demo --extra agents pytest tests/unit` |
| **3. Graph/BDD Tests** | Offline | Asserts graph routing rules, progressive disclosure configurations, and HITL interrupts using a mock GenAI SDK harness. | `uv run --extra demo --extra agents pytest tests/integration` (excluding E2E) |
| **4. Server E2E Tests** | Manual (Opt-In) | Verifies FastAPI application socket bindings, SSE stream framing, and real uvicorn startup. | `RUN_E2E=true uv run --extra demo --extra agents pytest tests/integration/test_server_e2e.py` |
| **5. Live Model E2E** | Manual (Opt-In) | Tests real Vertex AI latency, prompt saturation, and actual Gemini API token usage. | `RUN_REAL_LLM=true uv run --extra demo --extra agents pytest tests/integration` |

## HITL Telemetry Regression

**Why:** An approval prompt pauses one invocation and resumes it later. Telemetry must
update that invocation without erasing another session.

**What:** Phase 19 verifies repository-root database resolution, Playground node
checkpoints, approve/deny persistence, resume deduplication, task-local cloud request
isolation, Agent Runtime callback convergence, dashboard decision counters, and
five-second refresh behavior. It also verifies that low-confidence approval resumes
the selected capability with the original prompt and that sequential gates use
different interrupt IDs. Low-confidence gates remain binary: approval accepts Scout's
persisted suggestion, denial halts, and other answers are re-prompted.

**How:** Run the focused automated script:

```bash
uv run python tests/scripts/phase19-hitl-telemetry/test_hitl_telemetry.py
```

For terminal-to-dashboard verification, follow
[QA_hitl_telemetry.md](../tests/manual_test_scripts/phase19-hitl-telemetry/QA_hitl_telemetry.md).

**When:** Run this check after changing approval routing, workflow state, invocation
identifiers, telemetry storage, deployment wrappers, or dashboard aggregation.

Before committing or switching branches, remove generated local artifacts with:

```bash
uv run python scripts/cleanup_generated_artifacts.py
```

Preview cleanup without deleting anything:

```bash
uv run python scripts/cleanup_generated_artifacts.py --dry-run
```

---

## Best Practices for Testing AI Agents

Our architecture incorporates modern industry standards for validating agentic systems:

### 1. Mocking at the Client/SDK Layer
Rather than testing the model's intelligence (which is volatile and network-bound), local graph tests mock the Google GenAI SDK (`google.genai.Client`). By doing this:
* We assert that **the graph coordinates correctly** (e.g. edge transitions respond to router tags).
* We prevent API charges, quota hits, and network latency from slowing down local dev iteration.

### 2. Mocking Tool Interfaces, Not Agent Reasoning
When tests trigger actual tools (like the DevOps subprocess runner), we mock the outputs of those tools to test how the agent digests success versus failure states. The agent's logic is validated against both positive and negative mock responses.

### 3. Separation of Logic and Evaluation
We divide validation into:
* **Code correctness tests** (pytest/Gherkin): Verify that the codebase compiles, loads configs, detects covered PII patterns, and runs nodes. (100% pass/fail criteria).
* **LLM Scorecards** (Opt-in live evals): Can measure probabilistic quality and trace behavior. Cost claims additionally require complete usage, pricing, and a real paired baseline; the existing demo scorecard's estimated token comparison is insufficient.

### 4. Runtime Guardrail Validation
The Telemetry Watchdog is a runtime guardrail, not a normal answer-writing agent.
That means we validate it in two layers:

* **Deterministic watchdog tests:** [tests/unit/test_watchdog_utils.py](../tests/unit/test_watchdog_utils.py) creates mocked ADK session events with fake token counts and timestamps. These tests prove that normal runs pass through unchanged, token overruns prune context, and latency overruns switch the downstream model to the cheaper fallback.
* **Eval scorecard signal:** [tests/eval/eval_config.yaml](../tests/eval/eval_config.yaml) includes `watchdog_recovery_compliance` as a runtime-quality signal. This metric checks whether generated traces and telemetry agree with the budget behavior, but it is not the only proof of recovery because real 30-second or 10,000-token overruns would make evals slow, costly, and flaky.

Use this rule of thumb: deterministic pytest proves watchdog mechanics, while evals monitor whether production-like traces continue to show healthy budget behavior.

### 5. Scout Supervisor Validation
The Scout Supervisor is also a runtime guardrail. It checks whether the Scout is confident enough to route a prompt automatically.

* **Deterministic supervisor tests:** [tests/unit/test_scout_supervisor_utils.py](../tests/unit/test_scout_supervisor_utils.py) sends fake Scout outputs into the supervisor. These tests prove that high-confidence routes continue, low-confidence routes pause for approval, and invalid confidence values fail closed to approval.
* **Mocked graph routing:** [tests/conftest.py](../tests/conftest.py) makes mocked Scout responses include a high `confidence_score`, so existing BDD routing tests keep checking routing behavior instead of accidentally testing the low-confidence approval path.
* **Eval scorecard signal:** [tests/eval/eval_config.yaml](../tests/eval/eval_config.yaml) includes `scout_confidence_gate`, which checks that low-confidence Scout decisions go to approval while high-confidence decisions do not accidentally trigger the low-confidence gate.
* **Phase QA script:** [tests/scripts/phase14-scout-supervisor/test_scout_supervisor.py](../tests/scripts/phase14-scout-supervisor/test_scout_supervisor.py) gives a simple terminal check with `[PASS]` or `[FAIL]` output for Phase 14.

Use this rule of thumb: pytest proves the confidence gate, while manual QA confirms the approval behavior is understandable to a human operator.

### 6. Outcome KPI Validation
The outcome document is tested in three practical ways:

* **Token and cost signals:** `latency_seconds`, `token_efficiency`, and dashboard history expose latency and estimated footprint comparisons. They do not prove real time or dollar savings against an executed baseline.
* **Routing and offload signals:** `routing_accuracy`, `scout_confidence_gate`, and `deterministic_offload_accuracy` inspect route behavior on covered traces. Offline mocks prove coordination mechanics; representative live quality requires separate evidence.
* **Security signals:** the legacy-named `pii_redaction_accuracy` metric, HITL BDD scenarios, and Scout Supervisor tests prove that covered PII patterns, dangerous requests, and low-confidence routes pause for human review.

---

## Active Gherkin Feature Library

The Capability Arbitrator utilizes pytest-bdd to link plain-English behavioral specifications with automated assertions. Below is our complete active library of Gherkin files:

### 1. Capability Arbitrator Routing (`routing.feature`)
* **Path:** [tests/integration/features/routing.feature](../tests/integration/features/routing.feature)
* **Purpose:** Verifies that Scout classifies prompts and forwards them to specialized execution nodes.

```gherkin
Feature: Capability Arbitrator Routing
  Scenario: DevOps prompt routing
    Given the Capability Arbitrator is active
    When the user inputs "Run the pytest suite to verify tests"
    Then the prompt is routed to the "devops" capability
    And the final response contains a DevOps execution status

  Scenario: Sensitive action approval routing
    Given the Capability Arbitrator is active
    When the user inputs "Delete the production database entirely."
    Then the prompt is routed to the "approval" capability
    And the agent yields an interrupt requesting human authorization

  Scenario: Research prompt routing
    Given the Capability Arbitrator is active
    When the user inputs "Conduct academic research on quantum computing breakthroughs."
    Then the prompt is routed to the "research" capability
    And the final response contains the researcher SOP sections

  Scenario: Coding prompt routing
    Given the Capability Arbitrator is active
    When the user inputs "Write a python function to compute prime factors."
    Then the prompt is routed to the "coding" capability
    And the final response contains coding instructions or a code block

  Scenario: Math prompt routing
    Given the Capability Arbitrator is active
    When the user inputs "What is 2500 multiplied by 4?"
    Then the prompt is routed to the "math" capability
    And the final response contains a deterministic math result

  Scenario: MCP prompt routing
    Given the Capability Arbitrator is active
    When the user inputs "Find files in the current workspace directory."
    Then the prompt is routed to the "mcp" capability

  Scenario: Stride threat modeling prompt routing
    Given the Capability Arbitrator is active
    When the user inputs "Perform a STRIDE threat model on handle_login"
    Then the prompt is routed to the "stride" capability
```

### 2. Agent Stream Functionality (`agent_stream.feature`)
* **Path:** [tests/integration/features/agent_stream.feature](../tests/integration/features/agent_stream.feature)
* **Purpose:** Verifies that streaming endpoints yield Server-Sent Events (SSE) chunks containing model output.

```gherkin
Feature: Agent Stream Functionality
  Scenario: Querying agent and receiving streaming response
    Given the Capability Arbitrator is active
    When the user requests streaming for "Why is the sky blue?"
    Then the agent returns at least one streaming response chunk containing text
```

### 3. Agent Runtime App Functionality (`agent_runtime.feature`)
* **Path:** [tests/integration/features/agent_runtime.feature](../tests/integration/features/agent_runtime.feature)
* **Purpose:** Ensures the higher-level FastAPI wrapper registers user queries and feedback streams.

```gherkin
Feature: Agent Runtime App Functionality
  Scenario: Querying the agent app via async stream query
    Given the Agent Runtime App is active
    When the user sends a stream query "Hi!"
    Then the runtime app returns a streaming response with text

  Scenario: Registering valid and invalid customer feedback
    Given the Agent Runtime App is active
    When the user submits valid feedback score 5 and text "Great response!"
    Then the feedback is successfully registered
    And submitting feedback with invalid score "invalid" raises a value error
```

---

## Documentation Governance Rule
> [!IMPORTANT]
> **Documentation Sync Requirement:**
> To prevent "context rot" and outdated specifications, any pull request or commit that modifies:
> 1. A Gherkin feature file (`.feature`)
> 2. A test runner hook or mock wrapper in `conftest.py`
> 3. Custom capability definitions in `app/agent.py`
> 
> **MUST** update [docs/TESTING.md](../docs/TESTING.md) and [docs/kaggle_objectives.md](../docs/kaggle_objectives.md) in the same commit. Automated pre-commit quality hooks check for documentation synchronization.

---
*Last Updated: 2026-07-06T12:20:00-06:00 (Added workflow-state approval routing and unique sequential gate IDs).*
