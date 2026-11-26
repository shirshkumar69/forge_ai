# FORGE AI · v0.3 — Task generation
Feature-Oriented Repository Generation & Evaluation — Innodata AI Hackathon Track 1.

## What works
The cumulative project retains v0.1 repository intake and v0.2 discovery. v0.3 automatically transforms the five supported shortlisted Click feature operators into detailed specifications, separately authored public-behavior test templates and source-checked patches. Each patch is created from the supplied source, not an already-modified repository. A structural reviewer checks syntax, test presence, single-file patch scope, basic leakage and skip markers. This is not an independent semantic audit. The actual Click repository is not bundled; use your original ZIP. These are **drafts**, not complete Harbor task packages.

## Reproduce (Python 3.13, Git, pytest)
Run from the extracted project directory. Output paths must be new and outside the source checkout. Install pytest in your environment if needed. For existing regression tests install Click's test dependencies as documented in the upstream repository; the baseline Dockerfile is included.

```powershell
python -m unittest discover -s tests -v
python -m forge.discovery --archive C:\path\to\click-main.zip --out evidence/my_discovery
python -m forge.generation --archive C:\path\to\click-main.zip --discovery evidence/my_discovery --out evidence/my_generation --execute-local
python -m forge.regression --archive C:\path\to\click-main.zip --tasks evidence/my_generation --out evidence/my_regression --jobs 2
```

`--execute-local` runs only the built-in authored feature operators in temporary source copies, using the actual repository's pytest runner. Without the flag, generation writes draft files without running pytest. The regression module executes the upstream default suite on a pristine copy and each patched copy. It intentionally does not change the upstream pytest stress-test deselection or hide failures. Temporary directories are not security sandboxes; only run trusted source and patches. No generated code from a model is executed by these commands. The archive hash is declared, not an independently verified official Git commit. New source versions may fail guarded edit anchors; that is deliberate.

## Optional four-role model drafting (not live-tested)
The four-role LLM adapter uses a configurable OpenAI-compatible HTTPS API. Architect produces requirements; test engineer sees the specification and bounded public source but not the solution; developer sees specification and source but not the tests; reviewer sees all artifacts. Outputs are validated for basic schema and stored in quarantined JSON, never executed or treated as Harbor tasks. The roles may share one configured model and are not independent reviewers in the statistical sense. Each candidate makes four API calls; count defaults to one. No fallback on API errors. Set credentials securely via environment, never in source. Calls may incur cost and send public repository excerpts to the configured provider.

```powershell
$env:FORGE_MODEL = "YOUR_MODEL_ID"
# Set FORGE_API_KEY securely; optional FORGE_API_BASE is an HTTPS endpoint.
python -m forge.model_agents --archive C:\path\to\click-main.zip --discovery evidence/my_discovery --out evidence/my_model_drafts --count 1
```

## Actual evidence
- `evidence/generation_archive`: five independently applied source patches, instructions, feature tests, structural reviews, local no-patch and patched pytest logs/XML, and generation report.
- 41 feature cases failed without their corresponding patch; all 41 passed after it. These are local feature-only gates, **not Harbor rewards**. Some baseline failures are expected missing API errors. Tests do not all need to fail for real grading; this implementation uses a stricter local gate for these templates.
- `evidence/regression_archive`: fresh default suite on base and all five separately patched versions. Each had 2,604 passes, 24 failures and 25 skipped/expected-failure cases; the same failure identity set as base. The missing `less` pager explains the original baseline failures. Equal non-green outcomes are not regression success.
- `evidence/v03_tests.log`: 23 unit tests across intake, discovery, generation and mock model role separation.
- Historical evidence and documentation remain included.

## Remaining blockers
No verified clean Git baseline, semantic/current-upstream novelty proof, Docker/Harbor validation, mutation testing, packaging, or live LLM test. The offline generator uses five authored reusable operator contracts and test templates rather than open-ended generative AI; it rejects unsupported operators. It is not yet a complete autonomous task factory. The model path is a separate draft-only experimental stage and does not yet integrate automated safe execution. The user's uploaded Click archive is a development snapshot; stable commit selection may require adapting the operators. No selection or final submission is claimed. Next: package drafts into Harbor-compatible folders with official task metadata, regression IDs, Dockerfile, solution runner and reward harness; enforce clean baseline and independent novelty gate; execute in Docker with Harbor 0.25.x.
