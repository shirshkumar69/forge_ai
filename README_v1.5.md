# FORGE AI v1.5 — Live qualification handoff

This release preserves the approved Intelligence Works UI and extends v1.4 with per-run production receipts, review templates bound to exact package hashes, a gated Harbor handoff, and a raw-evidence audit for one- and five-task runs. **No live runs or official task certification have been completed here.**

Start with [QUALIFICATION.md](QUALIFICATION.md) for the complete execution sequence, then [README_v1.4.md](README_v1.4.md) for Windows/WSL setup. Use folder `FORGE_AI_v1.5` instead of the old version in the setup example. The sandbox image is now tagged `forge-model-sandbox:1.5`; prepare again rather than reusing prior image receipts. The diagnostic dashboard still uses the previous launcher, not the new qualification CLI. Run `python -m forge.dashboard` to view it locally.

The qualification audit validates evidence consistency, not remote attestation or independent human review. Live execution requires external software, network access and a model API credential. Synthetic unit tests and archived template-based task evidence are not hackathon submission results. See evidence/v15 for this release's actual preflight and unit-test outputs.
