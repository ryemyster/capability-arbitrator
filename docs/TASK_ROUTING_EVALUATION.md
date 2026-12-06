# Task Routing Evaluation and Adoption Evidence

## Current Adoption Evidence

Phase 21 supplies the compatible API adapter and a complete Agents SDK integration.
The isolated adoption suite passes 45 checks, and fresh non-editable wheel installs
verify a six-distribution core environment (the project plus Pydantic and its
dependencies) with no provider, agent, MCP, or Google SDK. A separate SDK install
performs real HTTP and function-tool execution without Google dependencies.

The combined repository suite passes **247 tests**. The local agents-cli grader evaluated five real SDK-host outcomes over synthetic
API replies: **5 valid cases, 0 errors, mean contract score 1.0000**. The baseline
uses two fixture model calls around the search tool; a complete deterministic
match uses none; ambiguous selection records one Scout plus two worker calls.
All fixture outcomes carry their synthetic provenance. Neither these prices nor
these replies establish paid-provider savings or live model quality.

See [Install and Connect](ADOPTION.md) for the runnable commands and installation
checks. The Phase 20 arithmetic evidence below is retained as historical contract
evidence. Live compatible-provider execution, invoice reconciliation, representative
quality/latency comparisons, and deployment remain unverified in this session.

## Why and what this measures

The first increment needs to establish that a host can observe a recommendation,
retain its normal execution, optionally dispatch a selected capability, and
record the complete reported cost and result. That is a contract and integration
question. Real routing quality and savings require a later representative harness
experiment with real workers and pricing.

The original demo's baseline is a simulated monolithic input of
`prompt_tokens + 13000` with illustrative prices. Its default tests mock GenAI.
Neither is a measured no-arbitration control for a real harness.

## Reproduce the local check

From the repository root:

```bash
uv sync --locked --extra demo --extra agents
uv run python tests/scripts/phase20-task-routing/test_task_routing.py
uv run python scripts/task_routing_example.py --evaluate --report artifacts/task-routing/report.json --eval-traces artifacts/task-routing/traces.json
agents-cli eval grade --traces artifacts/task-routing/traces.json --config tests/eval/task_routing_config.yaml --output artifacts/task-routing/grade
uv run --extra demo --extra agents pytest tests/unit tests/integration -q
```

The phase wrapper uses the repository's documented `uv run --extra demo --extra agents pytest` verification
path; the installed agents-cli has no `test` subcommand. The grader uses the
existing agents-cli mechanism with a local Python metric. It makes no model or
LLM-judge calls and needs no credentials. The example exports actual host
executions into the grader's trace format; it does not fabricate model responses.

`artifacts/` is ignored by Git. Keep separate output directories for experiments.
The timestamped grader JSON and HTML contain the per-case scores. The report
contains all six run records and the paired comparison.

## Baseline, candidate, and verification

| Item | Local method |
| :--- | :--- |
| Baseline | The example's `existing_agent()` arithmetic stand-in, with no arbitration call. |
| Candidate | The task API in active mode, then the registered `python_math` worker. |
| Shared worker logic | Both paths use the example's same bounded arithmetic helper. This deliberately avoids inventing an expensive baseline. The original demo math helper is preserved separately. |
| Cases | `2500 multiplied by 4`, `12 plus 7`, and `81 divided by 9`. |
| Verification | Compare actual output with `10000`, `19`, and `9`; record completion and a binary quality score. |
| Latency | `perf_counter()` around route selection, execution, and verification. Alternate baseline/candidate order across cases. Ledger write time is outside the measured task boundary. |
| Model cost | Actual no-model executions: zero model calls/tokens/charges in both paths. |
| Other cost scope | No external service charges; local compute attribution and human labor excluded explicitly in each record. |

This is a tiny local smoke, rather than an estimate of the cost of a deployed
agent. Sub-millisecond timing differences here are noise, not evidence of a
performance improvement.

## Recorded evidence, 2026-12-05

- Starting repository suite: **141 tests passed** before implementation.
- Final unit/integration suite: **202 tests passed**. The phase wrapper passed
  **63 checks**, including the shared AST and branch-safety tests.
- Focused new routing tests exercise complete requirement matching, deterministic
  preference, Scout avoidance, shadow behavior, unsafe/unknown risk, unavailable
  and duplicate capabilities, low confidence, malformed output, and exceptions.
- Accounting checks use **synthetic test prices**, labeled as fixtures. They verify
  that Scout attempts, worker retries, verifier calls, and other charges are
  included; unknown totals remain null; an arbitrated run can cost more; and
  completion/verification regressions remain visible. These prices are not results.
- Local paired smoke: **3/3 baseline and 3/3 candidate tasks completed and verified**;
  **0 model tokens and $0 model charges in both**. The saved report contains measured
  latency, usage provenance, and total charge scope.
- agents-cli local contract grading: **6 cases, 6 valid, 0 errors, mean score 1.0000**.
  This verifies the arithmetic host contract, not live Scout reasoning.
- Latest local snapshot: baseline mean task latency **0.019792 ms**, candidate
  mean **0.086708 ms**, candidate-minus-baseline **+0.066916 ms**. These three
  tiny tasks are insufficient for a speed claim; the values simply demonstrate
  that route selection, execution, and verification are timed together.
- Wheel build succeeded, and the wheel contains all four `capability_arbitrator`
  modules. The import-isolation check confirms the library does not load ADK.
- Repository-wide `agents-cli lint --skip-codespell --skip-ty` reaches Ruff and
  initially reported **128 existing findings**. Scoped Ruff checks cover the
  library and integration changes; formatting is checked for the new Python
  files. The legacy quality-check files retain their surrounding format. After
  fixing lint in the touched quality-check files, **124 existing findings remain**
  elsewhere in the repository. This is a known verification gap, not a clean
  repository-wide lint result.

The phase check also runs the existing AST quality and branch-safety tests. The
manual checklist is [QA_task_routing.md](../tests/manual_test_scripts/phase20-task-routing/QA_task_routing.md).

## Paired comparison in a real harness

1. Choose a bounded task family and acceptance checks with an owner. Supply trusted
   requirements, risk labels, and an accurate capability registry. Preserve the
   host's existing safety controls in every cohort.
2. Run a **baseline** with arbitration disabled. Use the same inputs, tools,
   verification, and success definition as the candidate. Record real downstream
   model usage, other charges, retries, human decisions, quality, and latency.
3. Run **shadow** for recommendations while the baseline worker still executes.
   Its actual charge is Scout overhead plus the original host execution and
   verification. It cannot tell you what the recommended worker would have cost
   or whether that unexecuted worker would have completed the task.
4. In an isolated replay or approved low-risk trial, run the **candidate** with
   arbitration active. Include all Scout attempts, downstream workers, retries,
   verification/judge calls, and other charges. Separate evaluation-only judge
   charges from runtime costs, but include them in the experiment's overall bill.
5. Use the same task ID for a baseline/candidate pair, and a new ID for each repeated
   pair. Alternate or randomize order, hold workspace state constant, and report
   failures and unmatched runs. Do not rerun external side effects for comparison.
6. Call `compare_pairs(records)` on the records produced by `record_run()`. It
   reports paired completion, verification coverage, quality-score coverage,
   token totals, pricing coverage, mean latency, and candidate-minus-baseline
   cost/latency deltas. Positive cost deltas mean the candidate cost more. Unknown
   costs are not silently dropped. Duplicate task/cohort rows are rejected.

Compare completion and quality first, then charges and latency. Also inspect tail
latency, retry rates, Scout frequency, disagreement reasons, overrides, and safety
violations by task family. Aggregate savings can conceal a costly or unreliable
subgroup. The library's comparison helper is descriptive; it does not supply
statistical significance or reconcile provider invoices.

## Evidence needed for a controlled active trial

Before broadening shadow mode, agree on a sample size and acceptance criteria
for the chosen task family. Suggested evidence requirements are:

- A representative labeled set with independently checked expected capability
  choices and task acceptance criteria, including fallback and risky cases.
- No unauthorized risky/external action, and authenticated approvals that remain
  bound to the intended task, action, and environment.
- Completion and verification quality at least as good as the agreed baseline,
  with uncertainty and failure examples reported rather than hidden.
- Complete cost coverage for every compared run, using dated configured prices
  or provider billing evidence for every model and paid tool. Report the modeled
  cost scope and reconcile samples against billing before claiming actual savings.
- End-to-end median and tail latency within a pre-agreed budget; retries and human
  workload must remain acceptable. A Scout that costs more than its benefit should
  stay off for that task family.
- A small deterministic allowlist, a working fallback, operator-visible decisions,
  and a quick return to shadow. Keep high-risk actions behind approval throughout.

The interface now includes a compatible Scout/worker adapter and the real Agents
SDK integration, with verification and host-authenticated approval hooks. A
representative paid baseline, calibrated routing quality, a deployment-specific
approval connection, and agreed rollout thresholds remain follow-up evidence.
The first supported family is bounded repository search; choose the real endpoint
and workload to observe before extending active use.
