# FORGE AI v1.6 — arranged source layout

- `frontend/`: original HTML, CSS and JavaScript (same-origin UI served by Python).
- `backend/forge/`: complete Python task factory, model agents, orchestration, sandbox, verification, and dashboard HTTP API.
- `forge/__init__.py`: compatibility entry point; keeps all existing `python -m forge.*` commands working from the project root.
- `scripts/`: setup, production and qualification launchers.
- `tests/`: FORGE application unit tests (not the generated task tests).
- `evidence/`: original archived diagnostic reports, draft Harbor tasks, prior logs and screenshots. These do not certify submission readiness.
- `Dockerfile.baseline`, `Dockerfile.model-sandbox`: Docker environments; build contexts updated to match the arranged layout.
- `README.md`, `QUALIFICATION.md`, version-specific README files: project instructions and historical documentation. Historical reports and browser-check scripts retain their original paths; they document earlier versions, not the new layout.
- `runs/` and `workstation/`: created at runtime, not prepopulated with official results.

## Launch
From this project root: `python -m forge.dashboard` (or `.venv/bin/python -m forge.dashboard` after WSL setup). Open http://127.0.0.1:8765. The production commands in QUALIFICATION.md remain unchanged. Start fresh runs after changing layout; older pipeline checkpoints may reject a changed engine fingerprint.

## Verification
158 unit tests passed in the arranged layout; HTTP checks confirmed all three frontend assets and the archived-state endpoint are served. Docker builds, live AI execution and official Harbor validation were not performed. No UI asset content or historical evidence was changed.

## v1.7 inputs and Windows launcher

- `inputs/click-main.zip`: bundled original repository used as the default local diagnostic source.
- `START_WINDOWS.bat`: native Windows virtual-environment setup and dashboard launch.
- `WINDOWS_QUICKSTART.md`: run instructions and the boundary between local diagnostics and official Harbor evaluation.
- `runs/dashboard/inputs/`: browser-selected ZIPs (local only, generated on use).
