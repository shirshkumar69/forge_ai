# FORGE AI v0.9 — End-to-end orchestration

Cumulative Track 1 Click task factory. **Diagnostic drafts only; not submission-ready.**

## Single-command run

Use Python 3.13, Git and pytest 9.0.2 (prefer a virtual environment). From the extracted project directory:

```sh
python -m pip install pytest==9.0.2
python -m unittest discover -s tests -v
python -m forge.pipeline --archive /path/to/click-main.zip --out runs/first --diagnostic
```

Use the original official archive, not bundled (it has no Git history). The pipeline runs intake, discovery, generation, packaging, mutation, repair, Harbor validation/preflight, quality and export. No model key is needed for the offline authored templates. Only execute trusted source and patches: local temporary directories are not security sandboxes. `--diagnostic` explicitly permits a non-green baseline and incomplete Harbor matrix to proceed to local analysis; it never certifies a task. Without it, a blocked baseline or Harbor matrix stops execution. For Git input use `--repo /path/to/clean/click`; the strict path cannot currently certify the unimplemented provenance, semantic novelty and generalized-generation gates.

## Resume and evidence

Repeat the identical command with `--resume` (same source path, settings, Python and engine). Completed/diagnostic stages are reused only if their output and execution log hashes match. A retry starts a new attempt directory; `--retries` defaults to 1 (0–2 per invocation). Blocked stages are not automatically retried; a resume can reattempt them. Diagnostic checkpoints are reused; after fixing the environment start a new strict run rather than reuse them. Run directories contain `pipeline_state.json`, `events.jsonl`, per-stage execution logs, actual reports, immutable-by-convention attempt directories and an explicit `DRAFTS_NOT_FOR_SUBMISSION` export. The lock prevents concurrent runs; if a process is forcibly killed, verify no worker is still running before removing the stale `run.lock`. Checkpoint hashes detect accidental edits, not malicious tampering; they are not signed attestations. Subprocess timeouts are bounded, but do not guarantee termination of all descendants or Docker resources. The environment is not fully fingerprinted; start a fresh run when dependencies change. No continuous scheduler, generalized LLM execution or UI in this release.

Default mutation sample is up to 12 per task. `--jobs 1` through `5`, `--limit 1` through `12`, `--stage-timeout` and `--harbor-timeout` are configurable. Exit zero indicates diagnostic completion only, never final eligibility. Earlier module documentation is preserved in README_v0.1.md through README_v0.8.md.

## Outstanding submission blockers

The provided archive's Git identity is not independently verified; its default upstream tests fail because the local `less` executable is absent. Docker/Harbor 0.25.x execution has not been verified here. Semantic upstream novelty and general live LLM task generation remain unverified; the offline pipeline uses authored feature templates and two repair rules. The stress suite is excluded by Click's own default pytest configuration. The strict export deliberately refuses to create a submission folder, even with high heuristic quality scores. Final selection is not claimed.
