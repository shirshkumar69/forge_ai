# FORGE AI v1.3 — Intelligence Works

Innodata Track 1 Click task factory. **No tasks are certified for submission.** The approved ivory-and-forest-green dashboard remains intact. This milestone integrates the generalized model path with the operator console, restricted sandbox, mutation/repair loop, evidence ranking, and the existing Harbor-controller package interface.

## Start the dashboard (Windows PowerShell)

Extract the ZIP; use Python 3.13 and Git. Keep the original organizer archive outside the project.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install pytest==9.0.2
.\.venv\Scripts\python.exe -m forge.dashboard --archive "C:\path\to\click-main.zip"
```

Open http://127.0.0.1:8765/. The archived v0.9 results are clearly labeled. Offline diagnostic/strict/resume controls still run the authored-template pipeline. The **Run AI factory** control is enabled only when model credentials and the archive are configured. Model runs are separate, have their own evidence view, and do not support resume. The server is trusted-operator-only and binds to loopback; never expose it externally.

## Model path

Set credentials in PowerShell locally; never commit them. Configure a supported OpenAI-compatible HTTPS endpoint via `FORGE_API_BASE` if required (default https://api.openai.com/v1). Choose a real model identifier from your provider. These commands contain placeholders.

```powershell
$env:FORGE_MODEL = "YOUR_MODEL_ID"
$env:FORGE_API_KEY = "YOUR_API_KEY"
.\.venv\Scripts\python.exe -m forge.dashboard --archive "C:\path\to\click-main.zip"
```

Without a sandbox image, clicking **Run AI factory** generates quarantined reviewed artifacts only, with no code execution or Harbor packages. To enable restricted Docker evaluation, start Docker Desktop (prefer a disposable Linux/WSL2 environment), then build the new image **from this version**. Do not reuse v1.2's image; v1.3 needs the new mutation mode and phase-level test records.

```powershell
docker build -f Dockerfile.model-sandbox -t forge-model-sandbox:1.3 .
.\.venv\Scripts\python.exe -m forge.dashboard --archive "C:\path\to\click-main.zip" --sandbox-image forge-model-sandbox:1.3
```

Alternative one-command model CLI (new output directory each run):

```powershell
.\.venv\Scripts\python.exe -m forge.model_pipeline --archive "C:\path\to\click-main.zip" --out runs/model-first --sandbox-image forge-model-sandbox:1.3 --call-budget 45 --mutations 6
```

`--repo` takes a clean local checkout with the official Click origin; `--comparison-repo` takes a newer public snapshot for lexical screening. Neither origin text nor snapshot screening proves independent provenance or semantic novelty. Prefer verified stable release commits. `--target` 1–5, `--mutations` 1–12, `--no-repair` are optional CLI controls. The shared model call budget includes repair calls. Model outputs are treated as untrusted; no generated Python is executed on the host. Git applies patches as data to temporary copies for AST mutation generation. Restricted containers run with no network, dropped capabilities, non-root user, resource limits, read-only input and no model keys passed. This is defense in depth, not a tamper-proof evaluation system. The provider and Docker paths require real workstation testing.

## Integrated evidence and quality controls

- Model discovery, independent tests and solution, advisory review, isolated nop/oracle, phase-level test gates, bounded AST mutation sample, append-only model test repair, full sandbox revalidation and identical-mutant comparison. Invalid executions are not kills. Repairs that lose previous detections, introduce more invalid runs, or fail the original behavior gates are rejected. No automatic solution repair yet.
- Candidate replacement remains bounded. Selected sandbox-gated drafts can be ranked by measured sampled mutation detection; missing scores are unranked. This is not the legacy seven-dimension scoring formula, semantic novelty certification or an official judging score.
- `model_factory_report.json`, `model_audit.json`, candidate directories and `production_report.json` distinguish the actual model pathway from legacy authored-template metrics. `packages/tasks/` includes only sandbox-gated drafts with full candidate commit hashes, and `packages/package_report.json` binds their exact file hashes. Dashboard displays model report progress, candidate files, mutation counts and repair results; official gates are not certified.

## Official Harbor handoff — explicit review required

Do NOT use the old host-executing mutation, repair or quality modules on model outputs. Inspect all model-produced source/test artifacts manually before running official Harbor. Harbor's environment is not the restricted model sandbox. Use a disposable workstation without personal files or credentials. The existing Harbor controller accepts the new package export directly; official validation is not auto-launched from the dashboard. After reviewing the generated packages, remove model credentials from the Harbor process environment and install the organizer's required Harbor 0.25.x version. Then run (replace path with actual model run output):

```powershell
Remove-Item Env:FORGE_API_KEY -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe -m pip install "harbor==0.25.*"
.\.venv\Scripts\python.exe -m forge.validation --packages runs/model-first/packages/tasks --out runs/model-first/official-validation
```

The controller runs nop and oracle and records actual outcomes; it cannot certify upstream provenance, semantic novelty, or complete submission eligibility. Harbor results are in a separate report and are not yet displayed automatically in the model dashboard. No submission-ready export is enabled. Need five real distinct features, full baseline and actual Harbor matrix, independent novelty checks, security review and technical documentation.

## Verification and limitations

`python -m pytest -q tests` — 123 passing tests, including nine new integration tests using synthetic provider/sandbox results. `node --check forge/dashboard_assets/app.js` passes. `evidence/v13_mock_production` is a fresh quarantine-only smoke test on the real uploaded Click source; no generated code was executed and no live calls were made. All previous real local offline evidence is preserved, including the 55/56 mutation result, but it is not evidence for the new generalized engine. Docker and Harbor executables are missing in this environment. The prior archive baseline had 24 pager-related failures; `less` is included in the Dockerfiles but the clean baseline has not been independently verified. UI layout is unchanged apart from the new control and model view; no new Chromium rendering test was performed. No official runs, live provider requests or actual sandbox mutation results in v1.3. See `README_v1.2.md` and earlier READMEs for historical behavior.
