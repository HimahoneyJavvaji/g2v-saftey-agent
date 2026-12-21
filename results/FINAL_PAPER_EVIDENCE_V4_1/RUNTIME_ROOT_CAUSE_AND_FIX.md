# Runtime root cause and fix

## Verified sequence

During G2V seed 9503, five infeasible proposals were rejected and one feasible proposal passed generation validation and was handed to CARLA. The runtime log then records repeated streaming-client connection refusals and a 60-second timeout while destroying actor 252. The attempt log had a durable start but no terminal result. The runner correctly did not count it as a valid completion; continuation later appended an explicit interrupted terminal record with null measurements.

The failure occurred after generation and feasibility validation, in CARLA execution/cleanup. It was not caused by candidate selection or response parsing. The CARLA Unreal crash context shows a game-thread null-read access violation through `FSkeletalMeshSceneProxy`, `UTaggedComponent::CreateSceneProxy`, end-of-frame world updates, and reflection-capture update. This evidence establishes that the CARLA server became unavailable, explaining downstream streaming refusals and cleanup timeout. It does **not** identify the initiating engine defect. The server crash context reports `bIsOOM=0`; this is not reliable proof of available memory. No evidence supports attributing the incident to Ollama or G2V generation.

## Correction

`src/carla_sim/simulator.py` now uses a bounded cleanup RPC timeout, stops sensor listeners before destroying actors, destroys unique actors in reverse order, and surfaces/logs cleanup failures instead of silently treating them as success. The G2V runner preserves orphaned starts and appends a terminal interruption record when safely resuming. No scoring weights, feasibility rules, safety thresholds, candidate-selection logic, or method definitions were changed for this CARLA correction.

Regression tests cover cleanup ordering/bounds and append-only interrupted-attempt handling. Four live Town10HD_Opt stability cycles each completed 300 samples with RPC and streaming connectivity checked before/after; the subsequent continuation finished all 39 missing valid simulations without reproducing the streaming refusal. CARLA 0.9.15 was used. Ollama's configured `llama3.1:8b` endpoint separately returned HTTP 200 and `OK`. These results demonstrate successful later operation, not a proof that the unknown Unreal engine trigger has been eliminated.

## Evidence

Detailed server/client timeline, logs, test and live-validation evidence, and limitations are in [CARLA_RUNTIME_DIAGNOSIS_AND_VALIDATION.md](./CARLA_RUNTIME_DIAGNOSIS_AND_VALIDATION.md). The preserved interrupted trace and all continuation evidence are under [raw_final_g2v_v4_1/](./raw_final_g2v_v4_1/); the live continuation directory remains under `results/g2v_v4_1/g2v_v4_1_repair_seed_9503/`.
