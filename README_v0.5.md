# FORGE AI v0.5 — Harbor validation controller

Feature-Oriented Repository Generation & Evaluation | Innodata Track 1 | Click

**Implemented and unit-tested; official Harbor validation BLOCKED.** This cumulative version retains all previous source, draft tasks and evidence. See README_v0.4.md and earlier documents for generation and packaging commands.

## New controller

Python 3.11+ (tested 3.13.5), Git, Docker running, Harbor 0.25.x. Run on Linux or WSL2 with Docker integration. Install Harbor in a virtual environment according to its Python requirements:

```sh
python -m pip install 'harbor==0.25.*'
python -m unittest discover -s tests -v
python -m forge.validation --packages evidence/harbor_drafts/tasks --out runs/harbor-diagnostic
```

The bundled archive-based tasks are diagnostic drafts only. For the real run, clone official Click, choose and verify a stable clean commit, install its dependencies including the actual `less` executable, rerun intake/discovery/generation/packaging with the Git checkout (see previous READMEs), and point the controller at `runs/packages/tasks`. Do not reuse the old archive manifests with another commit. Output directories must be new. Only run trusted reviewed task packages; this controller is not a security sandbox.

The controller checks Git, Docker daemon, Harbor version and CLI flags. It issues the guide's two commands per task (`harbor run -p ... -a nop|oracle -k 1 -o ... --no-delete -y`), records exit code and duration, and requires exactly one finished, correctly identified trial with no recorded exception. It reads `verifier_result.rewards.reward`, checks the corresponding verdict and node-level evidence, requires all regressions to pass and all new tests to fail on nop / pass on oracle, hashes the evidence and checks package integrity. It never accepts a regression-caused zero as a valid nop. It separately records whether prior packaging evidence claims a clean Git baseline and matches current package hashes. Neither that prior claim nor a matrix pass independently establishes upstream novelty or submission readiness. `submission_ready` remains false by design. CLI exit 0 means five matrices passed, not qualification; exit 2 means blocked/incomplete. Timeout default 4000 seconds per command; use `--timeout` to change it. The guide's `--no-delete` flag retains environments; inspect and clean up your own containers after review.

## Evidence and limitations

- `evidence/v05_preflight/validation_report.json`: actual runtime preflight, zero official trials, five packages blocked; Git present, Docker and Harbor absent.
- `evidence/v05_tests.log`: 47 local unit tests, including 14 new controller tests. Synthetic trial fixtures and mocked commands are not actual Harbor runs.
- Prior archive baseline still has 24 pager-related failures; `less` is absent. No upstream Git provenance or novelty check completed. Live model generation remains unverified; offline generator uses authored templates.
- Harbor 0.25.0 source was consulted for result fields, not executed; actual CLI behavior, Docker build, artifact collection, and all reward results remain unverified.
- Next milestone: mutation testing and bounded repair, followed by actual clean Git/Docker validation and dashboard. Do not submit current artifacts as a validated submission.

References: official participant guide pp. 2–3; Harbor v0.25.0 source:
https://github.com/harbor-framework/harbor/blob/v0.25.0/src/harbor/models/trial/result.py
https://github.com/harbor-framework/harbor/blob/v0.25.0/src/harbor/models/verifier/result.py
https://github.com/harbor-framework/harbor/blob/v0.25.0/src/harbor/cli/jobs.py
