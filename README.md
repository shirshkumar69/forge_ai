# FORGE AI v1.6 — Rosé Atelier

This release changes the dashboard presentation, not the v1.5 qualification engine. The off-white and rose-gold interface includes a six-faced CSS 3D core, orbit rings, levitating modules, pointer-responsive tilt, scroll-driven depth and rotation, section depth reveals, and reduced-motion support. The 3D scene is conceptual, not live telemetry. Status colors retain their semantic meaning. No external asset or JavaScript library is needed.

## Launch locally

From the extracted `FORGE_AI_v1.6` directory:

```bash
python -m forge.dashboard
```

Open http://127.0.0.1:8765. Use `.venv/bin/python` if following the WSL setup. To enable the original diagnostic controls, pass `--archive /path/to/click-main.zip`. The dashboard starts with archived diagnostic evidence and does not run the strict qualification launcher. Use [QUALIFICATION.md](QUALIFICATION.md) for production execution. The sandbox image and evidence receipt schema are unchanged from v1.5; the v1.5 runbook still applies. Replace the extracted folder name in prior setup examples with `FORGE_AI_v1.6`.

## Verification

158 existing unit tests pass. Chromium rendered the actual frontend using a fetch bridge to the running local HTTP API. Archived metrics, five task rows, file inspection, 3D rotation, scroll motion, mobile overflow checks (390 and 360 px), reduced motion and strict run control passed; the strict run stopped at the known non-green baseline. No browser JavaScript errors were observed. The direct HTTP server rejects missing-token POST requests. Live model, Docker and official Harbor qualification remain outstanding. See `evidence/v16` for the logs and screenshots. No tasks are certified.

## Organized source layout

See [STRUCTURE.md](STRUCTURE.md) for the separated `frontend/` and `backend/forge/` folders. Run all existing commands from the project root; the compatibility package preserves their names.

## v1.7 Windows-friendly operator
See [WINDOWS_QUICKSTART.md](WINDOWS_QUICKSTART.md). Run `START_WINDOWS.bat` or `python -m forge.dashboard`. Bundled Click input, repository selector, dependency checks and model settings are available.
