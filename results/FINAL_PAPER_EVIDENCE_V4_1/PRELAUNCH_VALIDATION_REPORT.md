# Prelaunch and continuation validation

## Frozen scope

The append-only continuation retained the existing experiment and protocol, began from the preserved 51/90 checkpoint, and targeted only the 39 missing valid completions. The five common seeds were 9501–9505; target was three valid completed simulations per method and seed. The registered comparison contains exactly Random, Search-only, Independent LLM, Scenic-inspired DSL, ChatScene-inspired, and proposed G2V-V4.1. The legacy `proposed` method and FGBM were not run as additional comparison methods.

The immutable continuation authorization and frozen source/configuration hashes are recorded in [CONTINUATION_PRELAUNCH_FREEZE.md](./CONTINUATION_PRELAUNCH_FREEZE.md). The original protocol files were not edited. Frozen baseline configuration SHA-256: `a7d727da3a741c0578886c7d9c10323ed21503daa9f01ca9876c574ff3168010`; frozen G2V configuration SHA-256: `005ebe87b052b3dee05d5dea1aa6f147cad2c66d13ce71e7f894dc2f78f6d9a0`.

## Validation evidence

- The offline suite passed 266 tests before final report generation; the final post-generation run is documented in [FINAL_INTEGRITY_AUDIT.md](./FINAL_INTEGRITY_AUDIT.md).
- CARLA server version 0.9.15 and Town10HD_Opt were verified. Four repeated spawn/execute/cleanup stability cycles completed 300 samples each; RPC and streaming connectivity was checked before and after each cycle.
- Ollama was checked separately; the configured `llama3.1:8b` endpoint returned HTTP 200 with `OK`.
- The continuation retained append-only attempt/result evidence. The seed-9503 orphaned G2V start was terminalized as interrupted, not counted as a completion, and retained null measurements.
- Raw snapshots were copied to `raw_final_baselines/` and `raw_final_g2v_v4_1/`; their file hashes matched the live source directories at copy time.

## Final post-execution confirmation

The completed evidence has 90 valid runs, 30/30 method–seed cells at 3/3, and 90 unique valid scenario IDs. Full results and the remaining limitations are in [FINAL_EXPERIMENT_REPORT.md](./FINAL_EXPERIMENT_REPORT.md). This validation record does not claim the initial Unreal crash trigger is resolved; see [RUNTIME_ROOT_CAUSE_AND_FIX.md](./RUNTIME_ROOT_CAUSE_AND_FIX.md).
