# Prelaunch and live validation report

## Code and offline checks

- Full offline test suite after the V4.1 repair and evidence updates: **262 passed in 8.16 s** using the project Python 3.7.9 virtual environment.
- Focused V4.1 core/runner regression suite after the repair: **51 passed**.
- Python 3.7.9 compilation passed.
- Regression coverage reproduces the original `CutIn` enum mismatch and checks prompt projection, strict schema/feasibility rejection, request-start persistence, timeout classification, and interruption handling.

## Prelaunch environment checks

- CARLA client/server: 0.9.15 / 0.9.15.
- Map: `Carla/Maps/Town10HD_Opt`; 155 spawn points.
- Ollama API reachable; `llama3.1:8b` available.
- Revised-prompt live smoke (non-evaluation seed 772014): an infeasible lane/gap proposal was rejected; bounded retry returned a schema-valid candidate with a 4.444444 m predicted gap. The rejected candidate was not executed.
- Five seeds (9501–9505), six methods, target of three completions per method/seed, and 12-attempt ceiling were frozen before final outcomes. FGBM was excluded.
- Baseline and G2V configurations and their hashes are preserved in this evidence directory.

## Post-failure live checks

- After seed 9503 failed, `scripts/test_carla_connection.py` using `.venv\Scripts\python.exe` again reported matching CARLA 0.9.15 client/server versions, Town10HD_Opt, and 155 spawn points. TCP listeners on 2000 and 2001 were present.
- Ollama `/api/tags` was reachable and confirmed `llama3.1:8b`.
- These checks establish current RPC/API availability only. They do **not** validate the CARLA streaming client path that refused connections during seed 9503, and do not resolve its runtime cause.

## Outcome gate

The seed-9501 checkpoint passed and seed 9502 was run. The seed-9503 G2V CARLA streaming interruption, actor cleanup timeout, and missing attempt-result row triggered the frozen stop condition. Seeds 9504–9505 were not launched. No continuation or rerun is justified by the current evidence; final coverage is 51/90.
