# FORGE AI v1.2 — Intelligence Works

Cumulative Innodata Track 1 Click task factory with a local interactive operator dashboard. **Diagnostic drafts only; zero certified submission tasks.**

## Launch on Windows (PowerShell)

Extract this ZIP. Keep the original organizer-provided `click-main.zip` outside the project. Open PowerShell in the extracted `FORGE_AI_v1.2` directory:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install pytest==9.0.2
.\.venv\Scripts\python.exe -m forge.dashboard --archive "C:\path\to\click-main.zip"
```

Use Python 3.13 and Git. Replace the placeholder with the actual path. Open http://127.0.0.1:8765/ in a browser. No Node build or API key is required for the offline dashboard. Use `python -m forge.dashboard` without an archive for read-only archived evidence. On Linux/macOS use `.venv/bin/python` instead. Press Ctrl+C in the terminal to stop the web server; a running worker may continue, so check the run lock and process before restarting. Never expose this local trusted-operator server to the internet or other users.

## Dashboard

The default view reads the actual v0.9 diagnostic pipeline evidence, labeled **ARCHIVED**. It includes a locally authored SVG isometric industrial illustration with animated conveyor and pointer tilt (not a simulation or live telemetry), ivory/forest-green editorial typography, top navigation, pointer-responsive movement, scroll reveal, nine-stage execution graph, repository metrics, mutation analysis, task leaderboard, actual package-file inspector, mandatory gates and execution events. A diagnostic run starts a fresh v1.2 pipeline using the configured archive. Strict mode stops at mandatory failures. Resume is available for new local runs with matching configuration; the archived v0.9 run cannot be resumed under the changed engine version. Live state polls every 2.5 seconds. The run terminal displays recorded events and launcher output, not a general interactive shell. Only the configured trusted archive is executed; no arbitrary command execution or browser-supplied path is accepted. The API binds to loopback and requires a local origin and session token for POST requests. This is not a multi-user production server or a security sandbox.

## Verification

```sh
python -m unittest discover -s tests -v
```

114 unit tests pass (`python -m pytest -q tests`). The browser checks below are retained v1.1 evidence, not rerun in v1.2. Actual Chromium UI verification uses an inline document and fetch bridge to the real localhost HTTP API because direct browser navigation is blocked by this environment's policy. Five cards, nine stages, six gates, actual instruction and patch selection, mobile document width, and the strict-run control were checked; the strict run stopped at the baseline blocker. The missing-token POST returned 403. Full direct browser navigation and a new full diagnostic run/resume through the dashboard have not been tested. See `evidence/v12_tests.log`, `evidence/v11_tests.log`, `evidence/v11_browser.log`, and the screenshots. The archived metrics derive from the prior 9-stage diagnostic run, not a new full run.

## CLI and unresolved gates

`README_v0.9.md` retains the CLI instructions, checkpoint semantics and safety limitations. All five existing tasks remain drafts. Docker, Harbor 0.25.x, clean upstream baseline, independent Git provenance, semantic upstream novelty and live generalized model generation remain outstanding. The offline generator uses authored feature templates and repair rules. No high score can override a mandatory gate. The strict export currently intentionally refuses final submission until unimplemented gates are addressed. The visual layer does not change that behavior.

## v1.2 — generalized model factory (separate CLI)

The approved dashboard is unchanged except for its version footer. It still launches only the trusted offline template workflow. `forge.model_factory` is a separate opt-in CLI: broad AST catalog, dynamic candidate proposals, independent specification/test/patch roles, review, local lexical novelty screening, optional comparison snapshot, strict patch structure checks, bounded calls, candidate replacement, and optional restricted Docker validation plus draft Harbor packaging. No fallback to authored templates is used in this path. The model review is advisory; it is not semantic novelty proof. A full official Git baseline, independent provenance and Harbor matrix remain necessary. The sandbox is a defense-in-depth mechanism, not a tamper-proof adversarial evaluator. Do not run generated tests or patches on the host or use the old host-executing packaging/mutation modules on model outputs.

On PowerShell, set credentials locally (replace placeholders; never commit keys). Use a provider that implements OpenAI-compatible chat completions. Default base is https://api.openai.com/v1.

```powershell
$env:FORGE_MODEL = "YOUR_MODEL_ID"
$env:FORGE_API_KEY = "YOUR_API_KEY"
python -m forge.model_factory --archive "C:\path\to\click-main.zip" --out runs/model-review --call-budget 45
```

Without `--sandbox-image`, the generated artifacts are quarantined and never executed. For validation on a Docker-enabled workstation, first build the trusted sandbox image from this project's directory, then use a new output folder:

```powershell
docker build -f Dockerfile.model-sandbox -t forge-model-sandbox:1.2 .
python -m forge.model_factory --archive "C:\path\to\click-main.zip" --out runs/model-sandbox --sandbox-image forge-model-sandbox:1.2 --call-budget 45
```

Docker image build needs internet access for dependencies; validation containers disable networking, run as a non-root UID with dropped capabilities, read-only root filesystem, resource limits, read-only staged inputs and no API credentials passed in. Only a successful sandbox gate can trigger a Harbor-format draft package, and only with a full candidate commit hash. These are not official Harbor runs. `--repo` accepts a clean checkout of the official origin; `--comparison-repo` can optionally supply an independently obtained newer public Click checkout for identifier screening. That comparison is not semantic novelty verification. Prefer a disposable Linux/WSL2 environment. The Docker worker and live provider have not been executed in this environment.

Model results are logged under `model_factory_report.json`, `model_audit.json`, and per-candidate folders. `evidence/v12_mock_model` and `evidence/v12_model_smoke.log` are explicitly synthetic provider integration evidence on the actual organizer archive; no generated code was run. Unit test count is based on `pytest tests`, not recursive collection of archived sample tests. The legacy pipeline's strict export still refuses submission, and the generalized path is not yet wired into mutation/repair, the dashboard or official Harbor orchestration.
