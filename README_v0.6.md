# FORGE AI v0.6 — Adversarial mutation testing

Cumulative Innodata Track 1 Click task factory. **Diagnostic local evidence only; not submission-ready.** Previous milestones and their instructions are retained in README_v0.1.md through README_v0.5.md.

## Run mutation analysis

Python 3.11+, pytest and Git required. From the project root:

```sh
python -m unittest discover -s tests -v
python -m forge.mutation --archive /path/to/click-main.zip --packages evidence/harbor_drafts/tasks --out runs/mutation --limit 12 --jobs 4 --timeout 30
```

For a clean Git checkout use `--repo /path/to/click` instead of `--archive`. Regenerate packages for that checkout first using earlier README instructions. Output must be new. Only run trusted reviewed packages; local subprocesses are not security sandboxes.

The engine applies each solution to a fresh copy and verifies the unmutated oracle passes every expected feature test. It uses Python AST and diff line information to generate single-expression mutants (comparison inversion, boolean changes, boundary shifts, discarded transformations, etc.), balances operator families, and caps the number per task. Each mutant runs in a fresh temporary copy and separate pytest process with a deadline. No edits to upstream tests or bundled tasks. Source and package fingerprints are checked; archive commit metadata is not independently verified. Results include per-mutant diff, pytest log, exact test outcomes, runtime and hashes. Collection failures, crashes, setup/teardown failures, skipped or missing tests are invalid, not kills. A killed mutant has at least one actual test call failure; a surviving mutant passes all expected feature tests. Mutation score = killed / (killed + survived); invalid excluded and separately counted. CLI exit 0 means execution completed without invalid mutants, not a quality pass or Harbor approval.

Read `evidence/v06_mutation/mutation_report.json` for actual results and per-task summaries and logs. `evidence/v06_tests.log` contains the cumulative unit test run. Mutants are sampled, not exhaustive, and survivors may be equivalent or indicate missing coverage. Feature tests only, not regression tests or official Harbor runs. The 24 missing-pager baseline failures, unverified upstream provenance and novelty, live LLM mode and unavailable Docker/Harbor remain blockers. The offline generator uses authored templates. No official reward or qualification claim is made.
