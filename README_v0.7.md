# FORGE AI v0.7 — Bounded contract-driven test repair

Cumulative Innodata Track 1 Click task factory. **Diagnostic local evidence only, not submission-ready.** Earlier modules and usage are documented in README_v0.1.md through README_v0.6.md.

## Execute

Python 3.11+, pytest and Git. From project root, using the original supplied Click archive:

```sh
python -m unittest discover -s tests -v
python -m forge.repair --archive /path/to/click-main.zip --packages evidence/harbor_drafts/tasks --previous evidence/v06_mutation --out runs/repair --jobs 4
```

Use `--repo /path/to/click` instead for a matching clean Git checkout. Regenerate packages and mutation evidence first if changing the source. Output must be new and outside inputs. Only run reviewed trusted local code; this is not a security sandbox.

## Repair contract

Read the previous mutation report, verify source and package fingerprints and the targeted mutation patch hash, then identify supported contract clauses. Two authored repair rules address the uppercase affirmative default and no-alias group behavior. Candidate public-API tests are appended to a temporary copy. A candidate is committed into a new draft package only when all feature tests fail on the untouched source, all pass on the unmutated reference implementation, and the new test specifically fails on the targeted mutant. Otherwise the candidate is rejected and the original draft retained. Original requirements, solutions, regression tests and verifier remain unchanged. Unsupported survivors are explicitly unresolved, not automatically counted as equivalent. Revalidation runs the complete same bounded mutant sample and compares patch hashes and prior kills; a failed global revalidation marks the repair report rejected (candidate drafts remain for diagnosis, not use as accepted outputs).

## Evidence and next steps

- `evidence/v07_repair/repair_report.json`: before/after scores and gate decisions.
- `evidence/v07_repair/packages/tasks/`: revised draft packages; use these for subsequent local validation only if repair report is successful.
- `evidence/v07_repair/attempts/`: individual proposal tests and all three execution logs.
- `evidence/v07_repair/revalidation/`: complete mutation re-execution and logs.
- `evidence/v07_tests.log`: cumulative unit tests.

This is a narrow rule-based repair loop, not a general autonomous LLM repair agent. The offline task generator still uses authored templates. Mutation sampling is bounded and feature-only; the remaining survivor is not formally proven equivalent. No new regression run or Harbor reward is claimed. Existing 24 pager-related baseline failures, upstream provenance and novelty checks, Docker/Harbor execution and live model integration remain outstanding. Never present these drafts as final hackathon-valid tasks.
