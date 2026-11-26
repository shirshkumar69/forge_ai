# FORGE AI v1.1 — Intelligence Works

Cumulative Innodata Track 1 Click task factory with a local interactive operator dashboard. **Diagnostic drafts only; zero certified submission tasks.**

## Launch on Windows (PowerShell)

Extract this ZIP. Keep the original organizer-provided `click-main.zip` outside the project. Open PowerShell in the extracted `FORGE_AI_v1.1` directory:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install pytest==9.0.2
.\.venv\Scripts\python.exe -m forge.dashboard --archive "C:\path\to\click-main.zip"
```

Use Python 3.13 and Git. Replace the placeholder with the actual path. Open http://127.0.0.1:8765/ in a browser. No Node build or API key is required for the offline dashboard. Use `python -m forge.dashboard` without an archive for read-only archived evidence. On Linux/macOS use `.venv/bin/python` instead. Press Ctrl+C in the terminal to stop the web server; a running worker may continue, so check the run lock and process before restarting. Never expose this local trusted-operator server to the internet or other users.

## Dashboard

The default view reads the actual v0.9 diagnostic pipeline evidence, labeled **ARCHIVED**. It includes a locally authored SVG isometric industrial illustration with animated conveyor and pointer tilt (not a simulation or live telemetry), ivory/forest-green editorial typography, top navigation, pointer-responsive movement, scroll reveal, nine-stage execution graph, repository metrics, mutation analysis, task leaderboard, actual package-file inspector, mandatory gates and execution events. A diagnostic run starts a fresh v1.1 pipeline using the configured archive. Strict mode stops at mandatory failures. Resume is available for new local runs with matching configuration; the archived v0.9 run cannot be resumed under the changed engine version. Live state polls every 2.5 seconds. The run terminal displays recorded events and launcher output, not a general interactive shell. Only the configured trusted archive is executed; no arbitrary command execution or browser-supplied path is accepted. The API binds to loopback and requires a local origin and session token for POST requests. This is not a multi-user production server or a security sandbox.

## Verification

```sh
python -m unittest discover -s tests -v
```

98 unit tests pass. Actual Chromium UI verification uses an inline document and fetch bridge to the real localhost HTTP API because direct browser navigation is blocked by this environment's policy. Five cards, nine stages, six gates, actual instruction and patch selection, mobile document width, and the strict-run control were checked; the strict run stopped at the baseline blocker. The missing-token POST returned 403. Full direct browser navigation and a new full diagnostic run/resume through the dashboard have not been tested. See `evidence/v11_tests.log`, `evidence/v11_browser.log`, and the screenshots. The archived metrics derive from the prior 9-stage diagnostic run, not a new full run.

## CLI and unresolved gates

`README_v0.9.md` retains the CLI instructions, checkpoint semantics and safety limitations. All five existing tasks remain drafts. Docker, Harbor 0.25.x, clean upstream baseline, independent Git provenance, semantic upstream novelty and live generalized model generation remain outstanding. The offline generator uses authored feature templates and repair rules. No high score can override a mandatory gate. The strict export currently intentionally refuses final submission until unimplemented gates are addressed. The visual layer does not change that behavior.
