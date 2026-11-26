# FORGE AI · v0.2

Feature-Oriented Repository Generation & Evaluation — Innodata AI Hackathon Track 1.

## Milestone
Cumulative v0.1 intake plus v0.2 feature discovery. It reads the actual Click source, locates implementation methods with AST, instantiates applicable feature-design operators, records file hashes/line ranges/signatures, scans local source/docs/tests for proposed identifiers, rejects duplicates and ranks a diverse shortlist. **This is a candidate discovery prototype, not a complete task factory or a submission.** No source is modified.

## Run offline (Windows PowerShell or Linux)
From the extracted folder, using Python 3.11+ (3.13 recommended for Click):

```powershell
python -m unittest discover -s tests -v
python -m forge.discovery --archive "C:\path\to\click-main.zip" --out evidence/my_discovery
```

The original Click ZIP is not bundled. Each run needs a new empty output folder. Discovery works without API keys, external packages, Docker or network. It never authorizes a task package from archive-only evidence.

## Optional model-powered feature proposals
The model adapter uses an OpenAI-compatible HTTPS chat-completions endpoint. Explicitly opting in sends bounded excerpts of the public Click source to the configured provider. Choose a model you have access to; no model is hardcoded. Set credentials in the environment, never in committed files. The adapter is unit-tested with a mocked response, not live-tested. Provider requests may incur cost. Model output is treated as candidate data, not executed as code. No fallback is silently substituted on API errors.

```powershell
$env:FORGE_MODEL = "YOUR_MODEL_ID"
# Set FORGE_API_KEY securely in your environment before proceeding.
# Optional: $env:FORGE_API_BASE = "https://your-provider.example/v1"
python -m forge.discovery --archive "C:\path\to\click-main.zip" --mode model --out evidence/model_discovery
```

The current model context is limited to the AST surfaces recognized by the Click rule catalog. Rules are manually authored design priors, not five completed task packages. The offline generation is deterministic and repository-dependent, not an LLM run. This prototype targets only Click, as required by the single-repository choice.

## Evidence and interpretation
- `discovery_report.json`: provenance, gate status, actual counts and limitations.
- `candidates.json`: accepted draft candidates with AST evidence and score components.
- `rejected.json`: rejection reason and local matches.
- `selected.json`: deterministic diverse shortlist (default five).
- `evidence/v02_tests.log`: 14 passed unit tests, including the four preserved intake tests.
- `evidence/reproducibility.log`: independent runs produce byte-identical JSON.

Local run: 502 callable symbols, 8 proposals, 7 accepted by lexical screen, 1 rejected, 5 shortlisted across five behavior families and five files. The rejected identifier `aliases` occurs in documentation; this conservative check may produce false positives. Conversely, a different identifier may conceal equivalent existing behavior. The score is a transparent heuristic (anchor 30, identifier absence 25, default case 15, negative case 15, specificity up to 15), not a probability of validity or a model benchmark. Greedy selection penalizes repeat families by 35 and repeat modules by 12. It is a diversity heuristic, not proof of substantive novelty.

## Verify baseline before progressing
See `README_v0.1.md` for original baseline evidence and Docker commands. The previous baseline remains blocked by missing `less`, unverified official Git checkout and absent Docker/Harbor in the authoring environment. The supplied archive is a development snapshot; use a verified stable Git commit if available. On a clean official checkout with a fresh successful baseline report and matching source manifest, run:

```powershell
python -m forge.discovery --repo C:\path\to\click --baseline evidence/run --out evidence/verified_discovery
```

Even with a passing local baseline, the v0.2 report deliberately sets `generation_ready=false`: independent semantic/upstream novelty review, feature tests, implementation patches, and official Harbor validation are not implemented yet. No current-upstream novelty has been verified. Existing regression tests are unchanged. No final qualification is claimed.

## Next
Generate precise specifications and independent tests, use isolated worktrees for implementation patches, package Harbor tasks, validate nop/oracle, test mutations and automate rejection/repair. Then build the dashboard and submission materials.
