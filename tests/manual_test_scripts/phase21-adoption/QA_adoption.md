# Phase 21: external adoption QA

## Why and when

Run these checks after changing packaging, endpoint configuration, the SDK adapter,
per-attempt accounting, or the real harness integration. Offline mode uses a real
SDK/tool loop against a synthetic loopback API. It performs no model inference.

## Setup and checks

- [ ] From this checkout, install `python -m pip install ".[agents]"` in a fresh
  Python 3.11–3.13 environment. A Google account and agents-cli are not prerequisites.
- [ ] Run `arbitrator --help`. Expect `route`, `agents-demo`, and `demo-help`.
- [ ] Run `arbitrator agents-demo --offline --compare` from a different directory.
  Expect two completed, verified searches using the bundled sample repository.
  Baseline records two synthetic API calls; the deterministic candidate records zero.
  `backend` and every outcome's `run_source` must say `synthetic_contract_fixture`.
- [ ] Run `arbitrator agents-demo --offline --ambiguous --mode active`.
  Expect one Scout call and two worker calls, all captured separately.
- [ ] Run `arbitrator agents-demo --offline --risk high`. Repeat with `--risk unknown`.
  Expect `human_review`, no output, and no Scout/worker API call.
- [ ] Run `uv run --extra agents python tests/scripts/phase21-adoption/test_adoption.py`.
  Expect passing adapter/SDK checks, AST checks, and clean installation checks.
  The clean core environment must contain no Google, OpenAI, MCP, or Agents SDK.
- [ ] Follow [the adoption guide](../../../docs/ADOPTION.md) to configure a real
  endpoint and chosen model. Confirm that no key appears in console output or ledger.
- [ ] Supply documented provider USD fields or dated model prices. When pricing
  is missing, expect null cost, not a zero-dollar claim.
- [ ] Follow the local grading instructions in the guide. Expect five valid cases
  and a contract score of 1. A passing fixture score is not a live quality result.
- [ ] Before active use, verify the host's authenticated approval callback and
  acceptance criteria on the intended task family. A stale approval must remain held.

*Created: 2026-12-05T10:41:53-07:00*
