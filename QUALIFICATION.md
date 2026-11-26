# FORGE AI v1.5 — qualification runbook

**Status: not certified.** This is a CLI handoff and audit layer, not a claim of real execution. The existing offline dashboard and archived results are diagnostic only. Do not submit those examples as model-generated tasks.

## 1. Prepare the environment

Use Ubuntu 24.04 on WSL2, Docker Desktop with WSL integration, Python 3.12+, Git and the pinned Harbor 0.25.0. See README_v1.4.md for initial installation. Use a Linux filesystem checkout. Run:

```bash
bash scripts/setup_wsl.sh
bash scripts/run_production.sh prepare
cat workstation/readiness.json
```

Proceed only with `READY_FOR_LIVE_SMOKE`. The proposed release is Click 8.5.1, subject to the official remote and green default test suite. Save the actual commit hash. If blocked, inspect `workstation/diagnostics/diagnostics.json` and any baseline logs. Do not modify upstream tests to get a green result.

## 2. One genuine model-generated task

```bash
bash scripts/run_production.sh launch --out runs/model-smoke --target 1 --call-budget 15 --mutations 3
```

The wrapper prompts for the model and hidden API key. For a nondefault OpenAI-compatible provider, set `FORGE_API_BASE` to its documented HTTPS endpoint first. Use event-approved models and budget. 15 generation calls plus one connectivity call is a request limit, not a cost cap. Never send credentials to collaborators or put them in logs. The candidate can be rejected; do not manufacture success. Each launch now writes its own `provider_smoke.json` and binds report and model-audit digests to its preparation receipt. Existing v1.4 receipts are not compatible; rerun the model launch with v1.5.

## 3. Review exact package bytes

```bash
bash scripts/qualify.sh review --run runs/model-smoke --target 1 --review smoke-review.json
```

The command verifies the official release checkout, current sandbox image, green baseline, per-run receipt, recorded model roles, sandbox test matrix, protected tests, test manifests and package hashes. Open the task package and read all generated code. Compare behavior against the chosen base and current upstream Click documentation/source, searching relevant issues/PRs. Record the exact upstream comparison commit and URL in the review, and explain why the proposed behavior is new, realistic, and not a bug fix. Check positive/negative/default cases, independence of tests, test integrity and execution safety. Complete the reviewer name, notes and booleans only if personally verified. The review binds to exact package bytes. It is human-reported evidence, not independent certification. Do not approve a suspicious candidate. Review records are local and editable; hashes establish consistency, not authenticity.

## 4. Official one-task Harbor matrix

Use a disposable, credential-free machine/environment (no sensitive mounted files or credential forwarding); generated code is untrusted. The official Harbor runner is separate from the restricted model sandbox and may have network access. Remove ALL credentials, not only the common API key variables scrubbed by the wrapper. The environment will need network for Docker build dependencies. Follow the event's security rules. Only after inspection:

```bash
bash scripts/qualify.sh validate --run runs/model-smoke --target 1 --review smoke-review.json --harbor runs/harbor-smoke --disposable-workstation-reviewed
bash scripts/qualify.sh audit --run runs/model-smoke --target 1 --review smoke-review.json --harbor runs/harbor-smoke
```

`SMOKE_EVIDENCE_CHECKS_PASSED` requires real nop=0.0 and oracle=1.0, green regression outcomes identical to the prepared baseline, complete feature test call phases and matching raw trial hashes. The validation controller's `submission_ready` remains false; a successful audit does not attest authorship or guarantee selection. The one-task controller may label its overall status MATRIX_INCOMPLETE because five are required for the event; its per-task matrix count is used for smoke. If blocked, keep evidence and diagnose; use fresh output paths for retries.

## 5. Repeat for five distinct tasks

Only proceed after the real smoke audit passes (operator workflow; the CLI does not enforce that ordering). Use the same prepared commit and model:

```bash
bash scripts/run_production.sh launch --out runs/model-five --target 5 --call-budget 45 --mutations 6
bash scripts/qualify.sh review --run runs/model-five --target 5 --review five-review.json
```

Complete the independent human review for all five packages before running:

```bash
bash scripts/qualify.sh validate --run runs/model-five --target 5 --review five-review.json --harbor runs/harbor-five --disposable-workstation-reviewed
bash scripts/qualify.sh audit --run runs/model-five --target 5 --review five-review.json --harbor runs/harbor-five
```

The desired audit result is `FIVE_TASK_EVIDENCE_CHECKS_PASSED`. The five packages must differ in feature family and implementation module as a conservative diversity gate. Inspect their actual semantic diversity and mutation reports as well. The strict audit requires successful audited provider records; interrupted or failed provider calls can block it. This version does not implement retry/resume of model runs, independent automated novelty verification, or cryptographic remote attestation. It does not automatically approve a submission.

## 6. Assemble final deliverables after passing

Collect runnable source and instructions; five inspected task packages at the verified commit; actual logs, execution metrics, mutation samples and repair/failure records; a technical explanation declaring model choices, all tools and limitations; and an end-to-end walkthrough video. Check the official participant guide and event submission portal. Retain only real evidence; do not edit rewards or submit synthetic unit fixtures as evaluation results. Remove credentials, personal files, unnecessary cache files and secrets before sharing. Record remaining manual fixes truthfully.

## Team handoff

- You: live provider configuration, smoke run, then five-task run.
- Naman: verified environment, clean Git baseline, disposable Harbor execution.
- Subham: task review, semantic novelty and diversity evidence, documentation/video.

These responsibilities are suggested, not assigned by the event.
