# Install and Connect Capability Arbitrator

## Why and when

Use this package when an existing Python harness already has bounded tasks and
workers, and you want to observe or apply a capability choice for each task.
The integration keeps the host's tools, acceptance checks, and approval policy.
It supplies compatible model access, usage capture, SDK execution, and outcome
reporting so adopters do not have to build that plumbing themselves.

The original Kaggle ADK experiment remains an optional demonstration. The core,
compatible API adapter, and Agents SDK integration can be installed independently.
This is source/wheel installation from a checkout containing these changes;
no public package-index release is claimed here.

## What to install

Use Python 3.11–3.13. From the checkout, install one of these:

| Command | Includes | Use it for |
| :--- | :--- | :--- |
| `python -m pip install .` | Pydantic and the task router/recorder/CLI | Decisions inside your own host; no provider or agent SDK required. |
| `python -m pip install ".[openai]"` | Core, OpenAI-compatible client, HTTP metering | A provided Scout callback or direct text worker through a configured endpoint. |
| `python -m pip install ".[agents]"` | Compatible adapter and OpenAI Agents SDK | The complete supported runner/tool integration and installed search example. |
| `python -m pip install ".[demo]"` | Original ADK/GCP/MCP/FastAPI dependencies | Kaggle graph, playground, dashboard, and existing demo commands. |

The compatible client uses the OpenAI API format; its endpoint, credentials, and
model names are supplied by the host. It has no default vendor or model. Neither
Google credentials nor agents-cli are required by the first three installation
paths. The wheel still contains the demo source files, but their dependencies
are optional and their imports are not part of the core path.

## First run without an account

After installing the `agents` extra, run this from any directory:

```bash
arbitrator agents-demo --offline --compare
arbitrator agents-demo --offline --ambiguous --mode active
arbitrator agents-demo --offline --risk high
```

The first command uses the real Agents SDK `Runner`, function-tool dispatch, a
bundled sample repository, independent file-result verification, and telemetry.
The baseline agent calls the API around its search tool. The active deterministic
route calls that same tool directly. Both must return the same matching paths,
line numbers, and bounded text excerpts. The example searches `.md`, `.py`, and
`.toml` files, capped at 200 files, 20 matches, and 512 characters per excerpt.

The second command exercises Scout selection between reasoning-worker slots.
The third holds execution at `human_review` before any Scout or worker API call.
High and unknown risk are also held in shadow mode.

**Offline mode is a contract fixture.** A local loopback endpoint returns synthetic
model replies, token counts, and USD values. It runs no model and incurs no model
charges. The report's `backend` and every ledger outcome's `run_source` say
`synthetic_contract_fixture`, so these values cannot be mistaken for a paid
provider experiment. The ambiguous fixture verifies connection mechanics; it
does not establish that one reasoning worker produces better answers.

## Connect a real compatible endpoint

Configure the endpoint and its own API key in your environment, then choose the
model names supported by that endpoint:

```bash
export ARBITRATOR_BASE_URL="https://your-compatible-service.example/v1"
export ARBITRATOR_API_KEY="your-service-key"
arbitrator agents-demo --root /path/to/repository --query "capability" --worker-model YOUR_WORKER_MODEL
```

The default mode is shadow. A read-only comparison can be requested explicitly:

```bash
arbitrator agents-demo --root /path/to/repository --query "capability" --worker-model YOUR_WORKER_MODEL --compare --report search-report.json
```

For Scout-backed ambiguous selection, also pass `--scout-model YOUR_SCOUT_MODEL`
and `--ambiguous`. The same models may be used for both roles if that is your
chosen baseline. Existing demo model settings are unchanged.
Each CLI run gets a fresh task ID; `--task-id` can bind it to a host issue/sub-task.
Both sides of a comparison use the same ID. Use a fresh ID for each repeated pair.

The [ACE guide](https://platform.acedata.cloud/documents/openai-chat-completions-integration)
documents `https://api.acedata.cloud/openai` as its compatible base URL. That is
one configurable endpoint example, not a vendor dependency or a certification
that every feature of that service has been tested here. Direct compatible
providers and other proxies use the same adapter contract.

An optional JSON file passed with `--config` can contain `base_url`, `worker_model`,
`scout_model`, `timeout_seconds`, `max_retries`, `retry_delay_seconds`,
`max_output_tokens`, `structured_output`, cost-field settings, and `rates`.
Keys are supplied only through `ARBITRATOR_API_KEY`; the adapter never loads `.env`
files. `EndpointConfig.from_env()` reads the named variables without printing them.

## Use the adapter in your host

```python
from capability_arbitrator import arbitrate
from capability_arbitrator.adapters.config import EndpointConfig
from capability_arbitrator.adapters.openai import OpenAICompatible

with OpenAICompatible(EndpointConfig.from_env()) as gateway:
    scout = gateway.scout("YOUR_SCOUT_MODEL")
    decision = arbitrate(task, capabilities, scout=scout)  # shadow by default
```

The router skips Scout when a unique complete match exists. For ambiguous matches,
the adapter sends only eligible capability IDs in its structured-output schema.
Bad JSON, invalid selection, low confidence, or service failure retains the
existing flow and keeps any captured Scout usage. Use `structured_output:
"json_object"` when an endpoint supports JSON objects but not strict JSON schemas.
There is no hidden fallback that issues another call with different parameters.

The client defaults to a 30-second HTTP timeout and zero retries. HTTP timeouts
apply to client operations; they are not a total task deadline. The host can set
up to three retries, with bounded exponential delay, for connection/timeouts,
429 responses, or server errors. SDK automatic retries are disabled. Parsing,
authentication, and unsupported-parameter errors are not retried. Each HTTP
attempt is recorded separately, including failures that may still be billed.

## Wrap an existing Agents SDK workflow

The provided integration accepts ordinary SDK `Agent` objects and code workers.
Keep your existing instructions and function tools, and bind an explicit metered
model rather than relying on a global client:

```python
from capability_arbitrator.integrations.agents import AgentsHarness
from capability_arbitrator.integrations.agents_model import MeteredChatModel

existing_agent = existing_agent.clone(
    model=MeteredChatModel(gateway, "YOUR_WORKER_MODEL")
)
harness = AgentsHarness(
    existing_agent=existing_agent,
    capabilities=capabilities,
    workers=registered_workers,
    verify=acceptance_check,
    scout=gateway.scout("YOUR_SCOUT_MODEL"),
    verification_is_deterministic=True,  # only if this check makes no model calls
    other_cost_usd=0,
    other_cost_reference="No other external charges; compute/labor excluded",
)
result = await harness.run(task, mode="shadow", path="task-runs.jsonl")
```

`registered_workers` maps each available capability ID to a synchronous code
function taking `Task` and returning text, or to an SDK `Agent` using
`MeteredChatModel`. The host's `acceptance_check(task, output)` returns
`Verification(passed=..., quality_score=...)`. A model ending its turn does not
establish completion; the acceptance check decides that.

The harness captures worker and verifier requests in separate task-local contexts,
including nested calls through the compatible adapter. Concurrent runs do not
share usage lists. An undeclared verifier with no captured traffic remains unknown;
only an explicitly declared deterministic check receives zero model usage.
Other clients used inside custom tools must also be metered or explicitly reported.

Use `await gateway.aclose()` or `async with OpenAICompatible(...)` to close both
clients. The complete installed example is
[repository_search.py](../src/capability_arbitrator/examples/repository_search.py).

## Approval and execution boundaries

Provide an `approve(task, decision)` callback only when connecting the host's
authenticated review system. It returns `Approval` with the exact `decision_id`,
an approval/denial, explicit route, actor, and reason. Approved capability routes
must still be available and meet the task requirements. Stale or invalid approvals
remain held and record a failure type; they cannot dispatch a worker.

Without an approval callback, risky work stays at `human_review`. The CLI has no
automatic approval flag. The library does not authenticate identities or replace
the host's tool permissions. Ordinary SDK function tools remain host-controlled;
SDK tool-level approval interruptions require the host's own SDK resume flow.

The first integration supports non-streaming `Runner.run()` and function tools.
Agent handoffs and Runner-managed retry policies are rejected; use endpoint
retries so their attempts remain visible. Streaming has no usage accumulator yet
and is explicitly rejected. This is bounded-task integration, not a server that
intercepts every chat turn.

## Charges and evidence

The adapter captures original HTTP usage before the SDK can normalize absent
values into zeros. It records reported model, request ID, status, latency, input
and output tokens, cached-input and reasoning-output subsets, and cost provenance.
Cached/reasoning subsets are not added to the token totals a second time.

Prices are never inferred from model names. Choose one source:

- Configure `provider_cost_field`, such as `usage.cost`, or
  `provider_cost_header`, such as `x-litellm-response-cost`, only when the endpoint
  documents that the field is a total **USD** charge. Missing fields remain unknown.
- Supply `rates` keyed by the exact reported model, with `reference`,
  `input_per_million`, `output_per_million`, and optionally
  `cached_input_per_million`. These are operator-supplied, dated text prices, not
  invoice reconciliation. Cached counts must be reported; unpriced cached usage,
  audio/prediction categories, or a different reported model keep price unknown.

Requested aliases and reported model IDs are recorded separately. A missing
reported model never causes the requested alias to be used for configured pricing.
Flat text rates must already reflect the applicable context, service/batch tier,
and provider terms; the adapter does not infer vendor-specific pricing tiers.

`model_cost_usd` includes Scout, worker, retry, and verifier calls.
`cost_usd` also requires the host's `other_cost_usd` and scope reference. Missing
model or other charges leave the total null. SDK error types and failed
verification remain visible alongside billed usage. Task text and raw outputs
are omitted from the ledger; the explicitly requested example report also includes
outputs for inspection. SDK trace export is disabled per run, independently of
the configured gateway.

## Verification and current limits

From a development checkout, run:

```bash
uv run --extra agents python tests/scripts/phase21-adoption/test_adoption.py
uv run --extra agents python scripts/evaluate_adoption.py
agents-cli eval grade --traces artifacts/adoption/eval/traces.json --config tests/eval/adoption_config.yaml --output artifacts/adoption/eval/grade
uv run --extra demo --extra agents pytest
```

The phase check runs isolated core checks, the repository's AST checks, and clean
non-editable wheel installs from an empty working directory. The core install is
checked for absence of Google, OpenAI, MCP, and Agents SDK distributions. The SDK
install is checked without Google and exercises real HTTP, tool dispatch, Scout,
verification, telemetry, and review gates. CI includes this installation check.

The local grader evaluates five actual SDK-host outcomes against synthetic API
responses, covering baseline, shadow, active, Scout, and review. It validates the
adoption contract rather than model reasoning quality. Fresh installation and
POSIX execution were checked locally; cloud deployment and Windows execution
were not run in this session. The existing Cloud Run Buildpacks path selects
`.[demo]` through the root `requirements.txt`, while normal package installation
remains lightweight.

No live compatible endpoint/key was configured during implementation. Live feature
parity, paid task quality, invoice reconciliation, and a representative baseline
comparison remain unverified. Use the [paired evaluation method](TASK_ROUTING_EVALUATION.md)
before expanding active mode. [Manual QA](../tests/manual_test_scripts/phase21-adoption/QA_adoption.md)
provides the operator checklist.
