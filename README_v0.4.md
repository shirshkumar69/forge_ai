# FORGE AI v0.4 — Harbor task packaging

Feature-Oriented Repository Generation & Evaluation | Innodata Track 1 | Click

**Draft milestone, not a qualifying submission.** The cumulative project retains intake, feature discovery, offline task generation, optional model roles, and local regression checking. This release adds automatic packaging and a standalone verifier. Earlier implementation and commands are in `README_v0.3.md`, `README_v0.2.md`, and `README_v0.1.md`.

## Quick start (Python 3.13.5, pytest 9.0.2, Git)

From this project directory, using the original uploaded `click-main.zip`:

```sh
python -m pip install pytest==9.0.2
python -m unittest discover -s tests -v
python -m forge.packaging --archive ../click-main.zip --drafts evidence/generation_archive --out runs/packages --allow-drafts
python -m forge.local_package_check --archive ../click-main.zip --packages runs/packages/tasks --out runs/local
```

Output directories must be new. The local checker runs only trusted offline-generated code, without container isolation; do not run arbitrary model-generated code locally. Packages are source-fingerprint-bound and pinned to the archive-declared 40-character commit. The archive is not a verified Git checkout. For a clean checkout, run intake, discovery, and generation from scratch as in previous READMEs, then use `forge.packaging --repo /path/to/click --drafts runs/generated --out runs/packages` (without `--allow-drafts`). This enforces a green default regression suite, local Git provenance, and the recorded intake gate. Current upstream behavioral novelty still requires independent verification. The bundled samples use 8.6.0.dev, not a stable tag.

## Package layout

Each `evidence/harbor_drafts/tasks/<id>/` contains `task.toml`, `instruction.md`, `environment/Dockerfile`, `solution/solve.sh`, `solution/solution.patch`, `tests/test.sh`, `tests/verifier.py`, `tests/test_feature.py`, `tests/fail_to_pass.json`, `tests/pass_to_pass.json`, `tests/regression_nodes.json` and `tests/protected_files.json`. The build context is only the environment directory. No tests or patches are baked into the agent environment. Test IDs are actual pytest node IDs. `pass_to_pass.json` records the 2,604 originally passing cases; the verifier still executes and checks all 2,653 default regression cases, including the 24 known failures and skipped/xfail cases. It rejects missing cases, newly skipped previously passing tests, and changed upstream tests/config. A new clean-baseline generation must replace these draft manifests before submission. Stress tests are excluded by Click's unchanged default configuration.

## Reward logic

- Existing regression failure, missing regression node, or changed protected tests/config: 0.0.
- All regression gates pass: fraction of feature tests passing, with missing/skipped feature tests rejected.
- Infrastructure crash: no reward file (null outcome expected); reason in verdict.json.
- `tests/test.sh` calls the verifier and writes evidence under `/logs/verifier` in Harbor. Unit tests exercise synthetic green baseline, oracle, partial credit, missing and skipped tests, and crash conditions; synthetic tests are not actual Harbor runs.

## Official Harbor validation (not executed here)

On a machine with Docker running and Git, install the required Harbor version:

```sh
python -m pip install 'harbor==0.25.*'
# after producing clean-baseline packages, for each generated task:
harbor run -p runs/packages/tasks/TASK_ID -a nop -k 1 -o runs/harbor/TASK_ID/nop --no-delete -y
harbor run -p runs/packages/tasks/TASK_ID -a oracle -k 1 -o runs/harbor/TASK_ID/oracle --no-delete -y
```

Replace TASK_ID with a real directory name. Expected rewards are 0.0 and 1.0 respectively, not observed Harbor results. The Dockerfile installs the real `less` dependency; Docker build, pinned dependency installation, official 0.25.x schema/CLI compatibility, and container test execution remain unverified. The Python image tag and package versions are chosen for consistency with the local run, not verified by a Docker pull. The verifier offers integrity checks, not a complete security sandbox against a malicious agent. Docker isolation and adversarial review remain essential.

## Evidence

- `evidence/v04_packaging.log`, `evidence/harbor_drafts/package_report.json`: draft package inventory and per-file SHA-256 hashes.
- `evidence/harbor_drafts/evidence`: captured node-level test runs used to create manifests.
- `evidence/v04_tests.log`: FORGE unit test run.
- `evidence/harbor_local_verifier`: local package verifier runs (not Harbor).

References: participant guide pages 2–3; Harbor task-creation documentation https://github.com/harbor-framework/docs/blob/main/guides/creating-tasks.mdx (current docs, not proof of 0.25.x compatibility).

## Remaining blockers

No Docker/Harbor installed in the current runtime, missing `less` causes 24 failures, no upstream commit verification or behavioral novelty verification, no live model API run, offline candidates are authored templates. Do not submit as validated. Next: clean baseline and official validation orchestration, then mutation testing, repair, dashboard and final submission.
