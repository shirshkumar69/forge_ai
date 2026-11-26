# FORGE AI v0.8 — Evidence-aware quality and task selection

Cumulative Innodata Track 1 Click task factory. **Local draft ranking only. Not submission-ready.** See README_v0.1.md through README_v0.7.md for earlier modules and usage.

## Reproduce

Python 3.11+, pytest, Git; use a trusted copy of the supplied Click archive. Run from project root:

```sh
python -m unittest discover -s tests -v
python -m forge.quality --archive /path/to/click-main.zip --packages evidence/v07_repair/packages/tasks --discovery evidence/discovery_archive --generation evidence/generation_archive --mutation evidence/v07_repair/revalidation --validation evidence/v05_preflight --out runs/quality
```

Use `--repo` instead of `--archive` for a matching clean Git checkout; regenerate upstream evidence when changing commit. Output must be a new directory separate from all inputs. This module executes trusted local feature tests and patches, not untrusted model outputs. It is not a sandbox.

## Scoring design

All weights sum to 100; these are our own heuristics, **not Innodata scores**.

| Dimension | Weight | Measurement |
|---|---:|---|
| Local novelty proxy | 15 | Proposed identifier absent from local source/tests/docs; not semantic novelty |
| Clarity proxy | 15 | Requirements, three rules, constraints, default and negative-case keywords |
| Scope proxy | 10 | 10–150 changed patch lines get full credit; 1–300 get half otherwise; arbitrary sizing heuristic, not complexity proof |
| Test breadth proxy | 15 | Average of capped feature node count / 12 and test function count / 5; not line/branch coverage |
| Mutation resistance | 25 | Killed / all sampled mutations, including invalid in denominator |
| Diversity | 10 | Marginal new family and source path, half each |
| Evidence integrity | 10 | Current local feature gate and evidence checks |

Greedy selection recalculates marginal diversity and uses stable IDs to break ties. Reject locally failing tasks; never fill missing slots with rejected tasks. The input contains five packaged drafts, so this ranks those five rather than proving they beat ungenerated candidates. The official selection also requires every mandatory gate, and a separate five-task readiness check. Independent upstream provenance, semantic upstream novelty and generalized generation verification are deliberately fail-closed placeholders; this version cannot certify a submission. They must be implemented in later milestones. Archived evidence hashes are consistency checks, not signed attestations.

## Evidence

- `evidence/v08_quality/quality_report.json`: dimension values, rank, package hashes, local gates, blockers and distinct official selection.
- `evidence/v08_quality/execution/`: ten fresh feature-test executions and their hashes in the report.
- `evidence/v08_quality.log`: CLI output.
- `evidence/v08_tests.log`: cumulative tests, including synthetic selection/tamper-rejection tests.

The module verifies all 56 archived mutation records from their phase outcomes and hashes, checks current package hashes, source digest, source anchor and original contract/patch, then reruns baseline and oracle feature tests on current packages. If a Harbor report is supplied, it re-reads both trial records and matches their evidence hashes to the current package. Prior green baseline flags are checked but not sufficient to establish independent provenance. No new upstream regression run or official Harbor execution is performed. The same 24 pager-related baseline failures, upstream verification, Docker/Harbor, and live model integration remain outstanding. Offline discovery and repair use authored templates/rules. The remaining mutant is unresolved, and no claim of 100% coverage is made.
