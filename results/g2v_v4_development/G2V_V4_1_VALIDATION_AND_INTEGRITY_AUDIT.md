# G2V-V4.1 Validation and Integrity Audit

## Validation performed

- Inspected all four approval/audit documents and the relevant V4 feedback, selection, generation, adaptation, diversity, feasibility, schema, verifier, prompt, and pilot-runner code before implementation.
- Ran the final offline suite: **252 passed, 0 failed, 0 skipped**. Targeted V4.1 plus unchanged V4 tests: **54 passed, 0 failed, 0 skipped**.
- Compiled the new package and its test module using the project’s Python **3.7.9** executable.
- Confirmed the V4.1 package does not import `src.g2v_v4.*`; it uses only shared scenario schema/feasibility primitives and its own V4.1 code.
- The suite’s CARLA/Ollama-facing tests use test doubles/mocked `urlopen`; no CARLA simulator, Ollama process, LLM request, pilot, or full experiment was launched.

## Historical artifact hashes

Pre-implementation SHA-256 fingerprints were saved outside the project workspace in the session state. Post-implementation verification found:

| Scope | Pre-change entries | Missing | Changed |
|---|---:|---:|---:|
| FINAL V3 files in the frozen integrity manifest | 2,213 | 0 | 0 |
| Preserved FINAL V3 backup contents | 311 | 0 | 0 |
| V4 historical implementation/config/pilot/audit files fingerprinted before changes | 16 | 0 | 0 |

The V3 baseline manifest still reports 2,213 entries. The separate backup checksum manifest is unchanged and has SHA-256 `4c2f1679b567745b35e1572ecd552bae5505dff456407ad4f4c22197acbeed67`.

The 16 pre-fingerprinted V4 files comprise the seven existing `src/g2v_v4/` modules, `config/g2v_v4_pilot.yaml`, the four files in the completed V4 pilot directory (including raw `attempts.jsonl` and its saved config), and the four audit documents used as the basis for this implementation.

## Change isolation

- New implementation: `src/g2v_v4_1/`.
- New config: `config/g2v_v4_1_development.yaml`.
- New tests: `tests/test_g2v_v4_1.py`.
- New reports: this file, `G2V_V4_1_IMPLEMENTATION_REPORT.md`, `G2V_V4_1_TEST_REPORT.md`, and `G2V_V4_1_CHANGELOG.md`.
- No existing source, configuration, audit report, raw result, summary, or experiment record was targeted for modification.

## Integrity limitations

The V3 check is scoped to the 2,213 paths in the preserved FINAL V3 baseline manifest; it is not a hash of every unrelated workspace file. The V4 pre/post snapshot covers the existing V4 source modules, pilot config and four pilot evidence files, and the four source audit documents listed above. Other unrelated workspace files and reports were not included in these hash comparisons. The implementation made no writes to the V3 or V4 pilot directories.

## Safety constants

The V4.1 configuration validator enforces the unchanged strict gap rule (`> 2.0 m`), critical TTC threshold (1.0 s), near-critical TTC threshold (2.0 s), minimum **center-distance** threshold (8.0 m), V4 selection weights (`0.35/0.10/0.10/0.20/0.15/0.10`), three-candidate budget, and one retry per candidate. Bounding-box projection clearance is not used as a substitute for center distance.

