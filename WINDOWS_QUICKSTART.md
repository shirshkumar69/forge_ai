# FORGE AI v1.7 — Windows operator quick start

No Ubuntu is needed for the local dashboard. Install Python 3.12+ and Git for Windows (make both available on PATH). From the project root, double-click `START_WINDOWS.bat` or run in PowerShell:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install pytest==9.0.2
.\.venv\Scripts\python.exe -m forge.dashboard
```

Open http://127.0.0.1:8765. The original Click archive is bundled at `inputs/click-main.zip`. Choose **Run diagnostic** for the local offline template pipeline, with no API key required. The environment panel reports dependency availability, not Docker daemon readiness or Harbor compatibility. Review stage logs and blockers. Windows can produce platform-specific pytest outcomes; a non-green or crashed run is not passed by suppressing tests. A diagnostic run is not an official Harbor evaluation.

## User inputs
- Upload an official Click GitHub ZIP (max 16 MiB compressed / 64 MiB uncompressed, single root, 40-character ZIP commit comment). Its metadata is not independently verified. An upload identical to the bundled archive can run on the host. Other snapshots are inspection/model-only; the trusted offline templates target the supplied snapshot. To explicitly trust a different local ZIP for host testing, launch `python -m forge.dashboard --archive "C:\path\click.zip"` only after reviewing its code. New snapshots may be incompatible with the fixed offline templates. Do not upload private credentials or arbitrary code.
- AI settings support OpenAI and OpenRouter, exact model ID, API key, 1–5 tasks, call limit 6–101 and mutation limit 1–12. Credentials are passed to the child process environment, not stored in files or command-line args. Repository context is sent to the selected provider. Without a configured Docker sandbox, AI outputs are quarantined drafts and not executed. Use the strict production CLI in QUALIFICATION.md for real qualification; the dashboard model launcher does not certify tasks.
- If a trusted sandbox image has already been built and reviewed, `python -m forge.dashboard --sandbox-image IMAGE` enables the model sandbox path. Do not use arbitrary images.
- To resume, select the actual local run, retain its identical input and use Resume. Changing code or inputs invalidates checkpoints; use a new run when upgrading versions. Uploaded selection resets to the bundled snapshot on server restart.

## Official validation
The guide requires Docker and Harbor 0.25.x. The existing production scripts are Bash/Linux-based. Use Ubuntu on WSL2 or a separate Linux machine for those scripts (see QUALIFICATION.md); Windows-native full Harbor execution has not been verified. Docker Desktop can run Linux containers from Windows without installing a separate Ubuntu distro. Never treat archived or local diagnostics as official validation. No live model or Harbor execution has been performed in this release.
