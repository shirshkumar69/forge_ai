# FORGE AI v1.4 — Production verification toolkit

The approved Intelligence Works UI and both previous generation paths are preserved. This release adds a strict workstation CLI; it does not silently upgrade the earlier dashboard launcher into a certified production path. **No tasks are certified for submission.**

## Windows / WSL2 setup

1. In an administrator PowerShell, if WSL is not installed, run `wsl --install -d Ubuntu-24.04` and restart if Windows requests it. If WSL is already installed, `wsl -l -v` should show your Ubuntu distribution using version 2. Use an existing distribution with Python >=3.12 if preferred. These system changes are intentionally not automated.
2. Install Docker Desktop from https://docs.docker.com/desktop/setup/install/windows-install/ and launch it. In Settings > General, enable the WSL 2 engine; in Settings > Resources > WSL Integration, enable your Ubuntu distribution. Use Linux containers. Verify `docker info` in Ubuntu. Follow Docker's current system requirements and license terms.
3. Extract this ZIP. Open Ubuntu and copy the extracted project to its Linux home directory (replace `YOUR_WINDOWS_USER` and the extraction path; use quotes for paths containing spaces):

```bash
cp -r '/mnt/c/Users/YOUR_WINDOWS_USER/Downloads/FORGE_AI_v1.4' "$HOME/"
cd ~/FORGE_AI_v1.4
sudo apt update
sudo apt install -y python3 python3-venv git less ca-certificates
bash scripts/setup_wsl.sh
```

The setup script creates separate virtual environments for pytest 9.0.2 and Harbor 0.25.0, executes the FORGE unit suite and runs the environment doctor. Docker Desktop and WSL require manual installation/approval. Network access is required for dependency installation, official Git and model requests. If your machine is resource constrained, ask a teammate with a suitable machine to run the containers. Harbor 0.25.0 requires Python >=3.12; do not replace it with an arbitrary newer Harbor release.

## Prepare and verify the base before using credits

```bash
bash scripts/run_production.sh prepare
```

By default, the tool selects Click 8.5.1 as a **candidate** stable release, rather than the original development archive. The organizer permits a real stable commit; verify any additional event-specific constraints. `prepare --tag X.Y.Z` can select another stable tag; use a fresh workstation directory for another tag (see direct CLI below), not a modified checkout. The tool resolves the tag against the official remote (including annotated-tag peeling), clones it, checks the exact commit and clean worktree, builds the v1.4 sandbox, captures its image ID, and executes the untouched default pytest regression suite inside the restricted container. It writes `workstation/readiness.json` and `workstation/baseline/result.json` only when the relevant stages are reached. `READY_FOR_LIVE_SMOKE` requires real green results and source integrity. It does not mean Harbor certification or semantic novelty.

```bash
cat workstation/readiness.json
```

Do not proceed if it says `BLOCKED`. Check `workstation/diagnostics/diagnostics.json`, `workstation/baseline/baseline.docker.log` (if created), and the baseline JSON. Missing Docker/Harbor, failed tests, Git mismatches or changed evidence fail closed. The doctor can be used on its own:

```bash
export PATH="$PWD/.venv-harbor/bin:$PATH"
.venv/bin/python -m forge.production doctor --out workstation/doctor
.venv/bin/python -m forge.production prepare --work workstation-alt --tag 8.5.1
```

## Real AI smoke run (only after preparation succeeds)

A supported OpenAI-compatible chat-completions endpoint and a working model ID/key are required. Default base is `https://api.openai.com/v1`; optionally set `FORGE_API_BASE` to your provider's documented HTTPS base URL. The provider must support the request format (including temperature and JSON text). Confirm API pricing and data handling; the factory sends public repository context to the chosen provider. Never paste keys into chat, code, logs or screenshots.

```bash
bash scripts/run_production.sh launch --out runs/model-smoke --target 1 --call-budget 15 --mutations 3
```

The script prompts for the model identifier and a hidden API key if they are not already in the environment. The launch re-verifies Git, the source fingerprint, the image ID, baseline receipt hash, and tool readiness. A separate one-call connectivity probe sends no repository data. Then the factory may make up to 15 additional calls; a call count is not a monetary limit. This is a real paid API path, not a simulated test. A smoke run can fail or produce zero accepted drafts. Inspect `production_report.json`, `model_audit.json`, `workstation_launch.json` and per-candidate evidence in the output folder. The new strict launch does not automatically provide the optional newer comparison snapshot for lexical novelty screening. That and independent semantic novelty review are still required.

For a five-task run after the smoke succeeds, in a fresh output directory:

```bash
bash scripts/run_production.sh launch --out runs/model-five --target 5 --call-budget 45 --mutations 6
```

The smoke call is additional to the generation call budget. Selection is not guaranteed. Review generated instructions, tests and patches before official Harbor execution. Use a disposable credential-free environment; official Harbor does not use the restricted model sandbox. For the explicit handoff, see README_v1.3.md (adapt Python/Harbor executable paths to WSL). Official Harbor nop and oracle must yield 0.0 and 1.0 respectively with clean regressions. Do not submit quarantined drafts or the earlier offline template samples as live AI outputs.

## Approved dashboard

The approved design is unchanged except for the version label. Legacy UI controls still use v1.3's diagnostic/generalized launcher and are **not** the new strict production gate. For a real strict production run use the CLI above. To view the offline dashboard:

```bash
.venv/bin/python -m forge.dashboard
```

Open http://127.0.0.1:8765 on the Windows host (WSL localhost forwarding may depend on configuration). The dashboard is a loopback-only trusted-operator application. It is not yet connected to the strict production receipt.

## Verification and evidence in this release

* 142 cumulative pytest tests passed (19 new test cases). Setup shell syntax and frontend JavaScript syntax checks passed.
* `evidence/v14/doctor_stdout.json` and `prepare_stdout.json` record real blocked preflight results. The direct Git remote probe failed because DNS/network access is unavailable in the execution environment.
* Docker and Harbor missing; model credentials unavailable. No live API requests, new upstream checkouts, baseline container runs, or official Harbor trials were completed. New readiness/launch gate tests use synthetic fixtures. The selected stable release's exact commit and green baseline are not yet independently verified here. Previous offline 55/56 mutation result belongs only to the template-based diagnostic run.
* No new browser render was attempted; visual assets are unchanged. Zero tasks certified for submission. Next milestone: execute real smoke and five-task production runs, review artifacts and validate official Harbor matrix, then close independent novelty and submission gates.

References: official Click releases https://github.com/pallets/click/releases ; Harbor 0.25.0 https://pypi.org/project/harbor/0.25.0/ ; Docker WSL integration https://docs.docker.com/desktop/features/wsl/ . Earlier documentation is retained for historical evidence, not as a claim of live validation.
