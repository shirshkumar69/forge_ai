# FORGE AI · v0.1

Feature-Oriented Repository Generation & Evaluation — Track 1 / Coding Task Factory, Innodata AI Hackathon.

## Milestone: repository intake and baseline gate

This is the first working module, **not a complete hackathon submission**. It indexes Click using Python AST, records file hashes, runs the repository's unmodified default pytest suite, exports JUnit XML and a machine-readable evidence report, and refuses to approve a failing or archive-only baseline. It does not generate tasks or run Harbor yet.

### Run the supplied archive (Python 3.13 recommended)

Install pytest in a virtual environment (`python -m pip install pytest==9.0.2`), then from the extracted FORGE folder:

```powershell
python -m unittest discover -s tests -v
python -m forge.intake --archive "C:\path\to\click-main.zip" --out evidence/local_archive_run
```

An archive-only run will deliberately return exit code 2, because Git identity is not verified. Do not reuse an existing evidence output directory. The upstream ZIP is not bundled; use the original official upload.

### Verify the real Git checkout in Docker Desktop (Linux containers)

Start Docker Desktop. Open PowerShell in the extracted FORGE folder:

```powershell
docker build -f Dockerfile.baseline -t forge-baseline:v0.1 .
docker run --rm --mount "type=bind,source=$($PWD.Path)\evidence,target=/evidence" forge-baseline:v0.1
```

The Dockerfile installs the real `less` pager and Git, checks out the candidate commit, and installs Click editable. Network access is needed for the Docker build. The run produces `evidence/run/baseline_report.json` and related logs. A green `PASS_LOCAL_BASELINE` is required before task generation. For repeat runs, rename or move `evidence/run` first. The Docker setup is supplied but not executed in the authoring environment.

The default candidate is the ZIP comment `08b803cf32ceb2ae6a772c62d5da42757a897d44`, version `8.6.0.dev`. It is not yet verified as a stable upstream commit. Prefer a verified stable release if this candidate is unsuitable. To choose a different verified release commit, supply `--build-arg BASE_COMMIT=<40-character-hash>` on the build command. The intake checks the local Git HEAD and expected origin URL, not cryptographic upstream authenticity; the Docker build obtains the checkout directly from the official remote.

### Measured evidence in this ZIP

- Four FORGE unit tests passed.
- Click: 2604 passed, 24 failed, 24 skipped, 1 xfailed; 31000 stress tests deselected by upstream configuration. The failures all involve `less`, which is absent in the authoring environment. No failures were suppressed or fixed in the source.
- Source and test hashes remained unchanged.
- Baseline gate: BLOCKED. Official Git clone was unavailable because DNS resolution failed; Docker, Harbor and less were unavailable. No official Harbor results exist yet.

The JSON JUnit summary combines skipped and expected failures in one count. `baseline.log` retains the detailed pytest summary. The manifest covers `src`, `tests` and key configuration/license files, not every repository file. Git status checks are additionally used for local Git clones. The default test command respects upstream stress-test deselection; the stress suite was not run.

### Evidence directory

`archive_baseline/` contains the source hash manifest, AST inventory, pytest log, JUnit XML and baseline JSON. `intake_tests.log` contains the unit test run. `run_summary.log` contains the gate output.

### Next milestones

Verified Git baseline → feature discovery and novelty filtering → independent requirement/test/solution generation → Harbor 0.25.x packaging → nop/oracle checks → mutation checks → select five diverse tasks → technical report/demo/dashboard. Do not present local pytest results as Harbor results or submit this milestone as the complete project.
