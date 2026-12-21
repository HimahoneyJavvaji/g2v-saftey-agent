# Final integrity audit — evaluation blocked

## Completion and allocation

- Pre-registered seeds: 9501–9505.
- Methods: exactly Random, Search-only, Independent LLM, Scenic-inspired DSL, ChatScene-inspired, and proposed G2V-V4.1; FGBM excluded.
- Planned target: 90 valid completed simulations.
- Verified valid completed simulations: **51/90**.
- Baselines: 9/15 valid completions each, with 3/3 target in each of seeds 9501–9503.
- G2V-V4.1: 3/3 in seed 9501, 3/3 in seed 9502, 0/3 in seed 9503, and seeds 9504–9505 not run.
- No duplicate fresh run IDs or scenario IDs are permitted; the regeneration audit checks the result IDs and hashes.
- Unrun cells are explicitly marked as not run; they are not represented as observed safe outcomes.

## Execution and metric integrity

- Fresh baseline records include the five baselines across seeds 9501–9503. Fresh G2V records include the two completed seeds and the interrupted seed-9503 attempt.
- All recorded starts, failures, retries, proposal rejections, and incomplete maneuvers remain preserved in raw logs.
- The unmatched G2V seed-9503 start is not counted as a valid completion.
- TTC, distance, cut-in TTC, closing speed, reaction-distance estimate, and projection-gap values are never replaced with zero.
- TTC threshold rates use finite TTC denominators; center-distance violation rates use finite distance denominators. Missingness counts are included in the safety table.
- Projection gaps are labeled separately from Euclidean physical clearance. The reaction distance is labeled as a derived estimate.
- Statistical comparisons use at most two paired seed-level observations. Exact Wilcoxon p-values and Holm adjustments are exploratory only; 95% confidence intervals and claims of superiority are withheld.
- No classification metrics are reported because no common independent ground-truth task exists.
- Checkpoint figures are labeled partial and are not publication-ready final comparison figures.

## Runtime and source integrity

- The original prompt-contamination defect and repair are covered by regression tests and documented in `RUNTIME_ROOT_CAUSE_AND_FIX.md`.
- The fresh seed-9503 CARLA streaming/actor-destruction failure remains unresolved at the lower-level transport/server cause; execution stopped.
- Current RPC check: CARLA client/server 0.9.15, Town10HD_Opt, 155 spawn points. Current Ollama check: API reachable and `llama3.1:8b` present. Neither later check proves the CARLA stream was healthy at failure time.
- No frozen V3 data or historical experiment was modified. Fresh evidence was copied into this directory; source raw records remain intact.
- `generate_partial_evidence.py` rebuilds the partial tables and figures from bundled raw evidence and writes `INTEGRITY_CHECKS.json`. The audit verified exactly six methods, the five-seed grid, 51 valid completions, 39 missing targets, unique fresh result/scenario IDs, and exact SHA-256 equality between bundled and source raw directories for seeds 9501–9503.
- Full offline test suite after the V4.1 repair and evidence changes: **262 passed in 8.16 s** using Python 3.7.9.

## Cleanup and conclusion

No files were moved or deleted. See `CLEANUP_MANIFEST.csv`. The experiment and paper-ready comparison are **not complete**. The preserved evidence supports descriptive checkpoint reporting only; it does not support a final five-seed six-method claim.
