---
id: "8f9ba7bb"
title: "Smart Router: full session context (routing explainer, proxy-mode removal, docs restructure, demo upgrades)"
author: "dev-patel-ness"
project: "vLLMSemanticRouter"
branch: "main"
created_at: "2026-12-10T09:48:56+00:00"
updated_at: "2026-12-10T09:48:56+00:00"
summarizer: "claude-session"
files: ["docs/how-routing-decides.md", "docs/operations.md", "docs/upgrading.md", "docs/ci-cd.md", "integrations/litellm/README.md", "integrations/litellm/smart_router_hook.py", "router/readiness.py", "router/entrypoint.sh", "litellm/bootstrap_litellm.py", "eval/README.md", "eval/history/2026-11-proxy-era/README.md", "eval/run_eval.py", "demo/server.py", "demo/index.html", "CHANGELOG.md"]
tags: ["smart-router", "litellm", "docs", "demo", "eval"]
---
# Smart Router: full session context (routing explainer, proxy-mode removal, docs restructure, demo upgrades)

## Goal
A run of related requests on the Smart Router (vLLM Semantic Router v0.5 deciding the lane, claude-haiku, claude-sonnet or claude-opus, for LiteLLM's `smart-router/auto`):
1. Explain how routing works end to end, and why the real-world cases fail.
2. Answer design questions: proxy-mode budgets, alternative decision models, latency.
3. Review, fix and merge PR #18 (remove proxy mode).
4. Audit and restructure all documentation.
5. Improve the local demo page for a senior walkthrough.

## Outcome
Done. Everything is merged to main, and the local checkout is on main at `987291b`.

| PR | What | Merge commit |
| --- | --- | --- |
| #18 | Remove proxy mode; review fixes in `14f36f6` | `c6fc055` |
| #19 | Docs restructure, 4 commits | `f4cdb46` |
| #20 | Demo: known limits, warm-up, "what the Router read" | `5b5ebbd` |
| #21 | Demo: dark theme | `987291b` |

Before these, `bff0ba8` corrected the delegated-credential wording; #18 later replaced it.

## Key decisions
**Routing explainer.** Written as `docs/how-routing-decides.md`, now on main as the newcomer walkthrough. `docs/routing-policy.md` stays the reference.
- **Signals and thresholds:** context short ≤20 tokens, detailed ≥50, long ≥64K; task ≥0.4; difficulty "hard" ≥0.8; correction ≥0.5; attack ≥0.8.
- **Routes:** 14 in priority order, first match wins, all `algorithm: static`.
- **Why the 15 run-6 cases fail:**
  - proxy-only, so no longer relevant: X01, X07, M02, E17;
  - a pasted document looks like detailed work, so Haiku cases go to Sonnet: D03, D06, D08, X02, X04, M08;
  - security work rated hard, so Sonnet cases go to Opus: C02, D11;
  - "hard" below 0.8, so Opus cases go to Sonnet: C05 (0.63), M03 (0.79), M01.

**vela3-fast:** a 380M UltraBERT encoder whose adapter was trained on 18 fixed questions. Our task, difficulty and correction questions are zero-shot.
- Test on 23 labelled follow-ups: our correction question caught 13 of 13 corrections with 2 harmless false alarms; vela3's trained feedback question caught 8 of 13 with none.
- It missed terse corrections such as "no it isn't" and "I said quarterly", so we kept ours.

**Per-team budgets in proxy mode were impossible.** The Router called LiteLLM with one key, and extra Router API keys didn't change that. Passing each user's key through (`auth.credential: delegated`) needs an authenticator inside the Router's Envoy, because the Envoy template strips `x-vsr-delegated-credential` from clients. Answer: decision mode, where callers keep their own LiteLLM keys.

**PR #18 review: 7 findings posted, 6 fixed in `14f36f6`.**
- The hook's `httpx.Limits()` had no connection cap; it now uses 100 connections, 20 kept alive.
- The bootstrap now deletes the retired key alias `smart-router-semantic-router` (tested against a real LiteLLM: 200, then 404 "No keys found").
- New `readiness.py` path `GET :8081/healthy` for ECS and compose container checks: readiness until the model first loads, then a TCP liveness check. The ALB keeps `/ready`.
- `entrypoint.sh` restarts `readiness.py` if it exits.
- `run_eval.py routing` now uses the hook's `prepare_preview` and long-context override.
- CHANGELOG `.env` advice corrected.
- The grace-period finding was wrong: AWS applies `healthCheckGracePeriodSeconds` to container checks too. A correcting reply was posted on the PR.

**Docs restructure, PR #19.** Every one of the 37 Markdown files was audited against the code.
- **Wrong steps fixed:** the external example ran `bootstrap-tf-backend.sh` before its tfvars existed and overwrote `prod.tfvars`; it now uses `extprod`. `make check` now also runs `tf-fmt-check` and `validate-compose`, matching CI.
- **One owner page per topic:**
  - health checks: `docs/operations.md#health-checks`
  - all 16 `SMART_ROUTER_*` settings and what callers see: `integrations/litellm/README.md`
  - scores: `eval/README.md#current-results`
- **New pages:** `docs/ci-cd.md`, `docs/upgrading.md` (the full proxy-mode migration), `CONTRIBUTING.md`, `SECURITY.md`, PR template.
- **CHANGELOG** split by merge date with PR numbers.
- **Evaluation history:** old reports and runs moved to `eval/history/2026-11-proxy-era/`, nothing deleted.
- **Eval tooling:** `make eval-report` builds from new runs, while `make_report.py` with no flags rebuilds the archive. `cost_report.py` prices on the hook's lanes.

**Demo, PRs #20 and #21.**
- **"Where it gets it wrong":** D06, C02, C05 and M03, re-verified on main, each with its reason and known issue (4 or 5).
- **Warm-up:** runs on page load, once per tab.
- **"Show what the Router read":** the excerpt, with a marker showing how many characters in the middle were not read.
- **Dark theme** by default, with a remembered light/dark toggle. Colors come only from CSS variables.
- Cost panel left as list-price estimates, because demos run in mock mode.

## What did not work
- **GitHub auto-merge** is disabled for the repo, and branch protection isn't available (private repo, free plan). Merges are manual after all 5 CI checks pass.
- **Rancher Desktop's `host-switch` forwarder on `127.0.0.1:8080`** accepted TCP connections and returned nothing, even after `docker restart` and `--force-recreate`. Other ports (4100) and container-to-container calls worked. The local fix is `ROUTER_DECISION_PORT=18080` in `.env`; restarting Rancher Desktop may also fix it.
- **Two demo servers on :8765.** Windows let both bind; a stale background server from an earlier test answered with old proxy-mode text ("Router at localhost:8899 not ready").
- **E03 can't be shown in the demo.** It has no user message, only a system prompt.
- **Missing local tools:** `make`, `terraform` and `shellcheck` aren't installed; CI runs them.
- **Python `write_text` on Windows** writes CRLF. Git normalizes the files, but working copies show warnings.

## Important files, commands and facts
- **The Router caches identical decision requests.** A repeat takes about 2 s; changing one word costs 14–16 s again. The warm-up only helps if it sends byte-identical payloads, and the hook's second call in LiteLLM benefits too.
- **Latency:** about 30 ms per token on a laptop CPU; about 15 decisions a minute per task.
- **Levers:** the excerpt size (`SMART_ROUTER_EXCERPT_TOKENS`, default 500), measuring on Fargate (4 vCPU), more tasks for throughput, or a GPU (`device: cuda`, or a remote runtime via `endpoint`).
- **Decision models available in this version:**
  - vela3-fast (current, about 7 GB RAM);
  - vela3-lite, mini, flash and turbo (0.9B, 4.8B, 8.8B, 27.6B parameters; need a GPU);
  - a remote System One API (`provider: systemone`).

  Ordinary chat LLMs aren't supported as the decision model.
- **The Router image runs `-gateway=extproc`.** Ports: 8080 decision API, 8081 readiness, 9190 metrics.
- **Run locally:**
  - `docker compose up --build -d router`
  - `py -3 demo/server.py` (reads ports and keys from `.env`)
  - for answers: `docker compose --profile bundled up --build -d` with the mock template.

## Open questions / next steps
- **No dataset run with the current policy.** The 163/200 figure predates the 0.5 correction threshold and the `document-qa` hint. Run `make eval-routing`, then update `eval/README.md#current-results`.
- **Latency:** measure on Fargate; test a 250-token excerpt for accuracy against speed.
- **`SECURITY.md`** needs the team's real security contact.
- **Mock answers in the demo** need `LITELLM_CLIENT_KEY` in the (old-format) local `.env` and the bundled stack running.
- **Possible improvements not built:** real-cost display (needs real Bedrock), a side-by-side comparison with Opus, a "Router down" simulation, an end-of-tour summary.
- **Cleanup:**
  - old worktrees under `.claude/worktrees/` (two `.git/worktrees` folders are locked by OneDrive);
  - merged local branches;
  - the stash `run6-results-superseded-docs-2026-11-26`;
  - the untracked `demo-prep/` (runbook and sample sender);
  - the e2e containers `mock-llm`, `litellm-e2e` and `postgres-e2e`.
