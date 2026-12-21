# Experiment log

This log contains runs executed with the revised code. The pre-revision log is preserved separately as `legacy_experiment_log_pre_revision.md`.

## Environment status (verified)

- Python runtime used for validation: Python 3.7.9
- Virtual environment: `.venv`
- Ollama server: reachable at http://127.0.0.1:11434
- Llama model: `llama3.1:8b` is available
- CARLA server status: reachable and operational on 127.0.0.1:2000 using the low-resource launch profile

## Result

The project code and Python 3.7 environment are working correctly. CARLA startup was stabilized by forcing the low-resource render profile and the simulator remained available on the configured port. Real CARLA-backed scenario execution succeeded, and valid experiment results were recorded for all five methods in the corrected environment.

- experiment_id: 20261030T051250Z; method: random; requested: 1; completed: 0; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 42

- experiment_id: 20261030T052305Z; method: random; requested: 1; completed: 1; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 42

- experiment_id: 20261030T052328Z; method: random; requested: 1; completed: 1; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 42

- experiment_id: 20261030T052328Z; method: search_only; requested: 1; completed: 1; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 42

- experiment_id: 20261030T052328Z; method: llm_only; requested: 1; completed: 1; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 42

- experiment_id: 20261030T052328Z; method: proposed; requested: 1; completed: 1; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 42

- experiment_id: 20261030T052328Z; method: fgbm; requested: 1; completed: 1; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 42

- experiment_id: 20261030T052328Z; method: random; requested: 10; completed: 0; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 42

- experiment_id: 20261030T052555Z; method: random; requested: 10; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 42

- experiment_id: 20261030T052555Z; method: search_only; requested: 10; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 42

- experiment_id: 20261030T052555Z; method: llm_only; requested: 10; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 42

- experiment_id: 20261030T052555Z; method: proposed; requested: 10; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 42

- experiment_id: 20261030T060337Z; method: random; requested: 2; completed: 2; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9001

- experiment_id: 20261030T060337Z; method: search_only; requested: 2; completed: 2; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9001

- experiment_id: 20261030T060337Z; method: llm_only; requested: 2; completed: 2; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9001

- experiment_id: 20261030T060337Z; method: proposed; requested: 2; completed: 2; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9001

- experiment_id: 20261030T060337Z; method: fgbm; requested: 2; completed: 2; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9001

- experiment_id: 20261030T061523Z; method: random; requested: 1; completed: 1; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 8001

- experiment_id: 20261030T061646Z; method: random; requested: 1; completed: 1; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 8001

- experiment_id: 20261030T061717Z; method: proposed; requested: 2; completed: 2; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9002

- experiment_id: 20261030T062214Z; method: random; requested: 2; completed: 2; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9003

- experiment_id: 20261030T062214Z; method: search_only; requested: 2; completed: 2; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9003

- experiment_id: 20261030T062214Z; method: llm_only; requested: 2; completed: 2; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9003

- experiment_id: 20261030T062214Z; method: proposed; requested: 2; completed: 2; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9003

- experiment_id: 20261030T062214Z; method: fgbm; requested: 2; completed: 2; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9003

- experiment_id: final_seed_4101; method: random; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4101

- experiment_id: final_seed_4101; method: search_only; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4101

- experiment_id: final_seed_4101; method: llm_only; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4101

- experiment_id: final_seed_4101; method: random; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4101

- experiment_id: final_seed_4101; method: search_only; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4101

- experiment_id: final_seed_4101; method: llm_only; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4101

- experiment_id: final_seed_4101; method: proposed; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4101

- experiment_id: final_seed_4101; method: fgbm; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4101

- experiment_id: final_seed_4102; method: random; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4102

- experiment_id: final_seed_4102; method: search_only; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4102

- experiment_id: final_seed_4102; method: random; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4102

- experiment_id: final_seed_4102; method: search_only; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4102

- experiment_id: final_seed_4102; method: llm_only; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4102

- experiment_id: final_seed_4102; method: proposed; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4102

- experiment_id: final_seed_4102; method: fgbm; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4102

- experiment_id: final_seed_4103; method: random; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4103

- experiment_id: final_seed_4103; method: search_only; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4103

- experiment_id: final_seed_4103; method: llm_only; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4103

- experiment_id: final_seed_4103; method: proposed; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4103

- experiment_id: final_seed_4103; method: fgbm; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4103

- experiment_id: final_seed_4104; method: random; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4104

- experiment_id: final_seed_4104; method: search_only; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4104

- experiment_id: final_seed_4104; method: llm_only; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4104

- experiment_id: final_seed_4104; method: proposed; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4104

- experiment_id: final_seed_4104; method: fgbm; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4104

- experiment_id: final_seed_4105; method: random; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4105

- experiment_id: final_seed_4105; method: search_only; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4105

- experiment_id: final_seed_4105; method: llm_only; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4105

- experiment_id: final_seed_4105; method: proposed; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4105

- experiment_id: final_seed_4105; method: fgbm; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4105

- experiment_id: pilot_improved_9001; method: random; requested: 3; completed: 0; invalid: 0; failed: 3; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9001

- experiment_id: pilot_improved_9001; method: random; requested: 3; completed: 0; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9001

- experiment_id: pilot_improved_9001; method: search_only; requested: 3; completed: 1; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9001

- experiment_id: pilot_improved_9001; method: llm_only; requested: 3; completed: 2; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9001

- experiment_id: pilot_improved_9001; method: proposed; requested: 3; completed: 2; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9001

- experiment_id: pilot_improved_9001; method: fgbm; requested: 3; completed: 2; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9001

- experiment_id: pilot_improved_9002; method: random; requested: 3; completed: 2; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9002

- experiment_id: pilot_improved_9002; method: search_only; requested: 3; completed: 2; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9002

- experiment_id: pilot_improved_9002; method: llm_only; requested: 3; completed: 2; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9002

- experiment_id: pilot_improved_9002; method: proposed; requested: 3; completed: 2; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9002

- experiment_id: pilot_improved_9002; method: fgbm; requested: 3; completed: 2; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9002

- experiment_id: pilot_improved_9003; method: random; requested: 3; completed: 0; invalid: 0; failed: 3; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9003

- experiment_id: pilot_improved_9003; method: search_only; requested: 3; completed: 0; invalid: 0; failed: 3; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9003

- experiment_id: pilot_improved_9003; method: llm_only; requested: 3; completed: 0; invalid: 0; failed: 3; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9003

- experiment_id: pilot_improved_9003; method: proposed; requested: 3; completed: 0; invalid: 0; failed: 3; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9003

- experiment_id: pilot_improved_9003; method: fgbm; requested: 3; completed: 0; invalid: 0; failed: 3; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9003

- experiment_id: pilot_improved_9003_bboxfix; method: random; requested: 3; completed: 0; invalid: 0; failed: 3; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9003

- experiment_id: pilot_improved_9003_bboxfix; method: search_only; requested: 3; completed: 0; invalid: 0; failed: 3; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9003

- experiment_id: pilot_improved_9003_bboxfix; method: llm_only; requested: 3; completed: 0; invalid: 0; failed: 3; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9003

- experiment_id: pilot_improved_9003_bboxfix; method: proposed; requested: 3; completed: 0; invalid: 0; failed: 3; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9003

- experiment_id: pilot_improved_9003_bboxfix; method: fgbm; requested: 3; completed: 0; invalid: 0; failed: 3; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9003

- experiment_id: six_method_town10hd_seed_4101; method: random; requested: 12; completed: 10; invalid: 0; failed: 2; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4101

- experiment_id: six_method_town10hd_seed_4101; method: search_only; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4101

- experiment_id: six_method_town10hd_seed_4101; method: llm_only; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4101

- experiment_id: six_method_town10hd_seed_4101; method: scenic_dsl; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4101

- experiment_id: six_method_town10hd_seed_4101; method: chatscene; requested: 12; completed: 10; invalid: 0; failed: 2; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4101

- experiment_id: six_method_town10hd_seed_4101; method: proposed; requested: 12; completed: 9; invalid: 0; failed: 3; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4101

- experiment_id: six_method_town10hd_seed_4102; method: random; requested: 12; completed: 6; invalid: 0; failed: 6; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4102

- experiment_id: six_method_town10hd_seed_4102; method: search_only; requested: 12; completed: 9; invalid: 0; failed: 3; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4102

- experiment_id: six_method_town10hd_seed_4102; method: llm_only; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4102

- experiment_id: six_method_town10hd_seed_4102; method: scenic_dsl; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4102

- experiment_id: six_method_town10hd_seed_4102; method: chatscene; requested: 12; completed: 9; invalid: 0; failed: 3; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4102

- experiment_id: six_method_town10hd_seed_4102; method: proposed; requested: 12; completed: 6; invalid: 0; failed: 6; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4102

- experiment_id: six_method_town10hd_seed_4103; method: random; requested: 12; completed: 10; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4103

- experiment_id: six_method_town10hd_seed_4103; method: random; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4103

- experiment_id: six_method_town10hd_seed_4103; method: search_only; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4103

- experiment_id: six_method_town10hd_seed_4103; method: llm_only; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4103

- experiment_id: six_method_town10hd_seed_4103; method: scenic_dsl; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4103

- experiment_id: six_method_town10hd_seed_4103; method: chatscene; requested: 12; completed: 9; invalid: 0; failed: 3; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4103

- experiment_id: six_method_town10hd_seed_4103; method: proposed; requested: 12; completed: 3; invalid: 0; failed: 9; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4103

- experiment_id: six_method_town10hd_seed_4104; method: random; requested: 12; completed: 6; invalid: 0; failed: 6; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4104

- experiment_id: six_method_town10hd_seed_4104; method: search_only; requested: 12; completed: 4; invalid: 0; failed: 8; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4104

- experiment_id: six_method_town10hd_seed_4104; method: llm_only; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4104

- experiment_id: six_method_town10hd_seed_4104; method: scenic_dsl; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4104

- experiment_id: six_method_town10hd_seed_4104; method: chatscene; requested: 12; completed: 10; invalid: 0; failed: 2; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4104

- experiment_id: six_method_town10hd_seed_4104; method: proposed; requested: 12; completed: 9; invalid: 0; failed: 3; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4104

- experiment_id: six_method_town10hd_seed_4105; method: random; requested: 12; completed: 5; invalid: 0; failed: 7; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4105

- experiment_id: six_method_town10hd_seed_4105; method: search_only; requested: 12; completed: 10; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4105

- experiment_id: six_method_town10hd_seed_4105; method: llm_only; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4105

- experiment_id: six_method_town10hd_seed_4105; method: scenic_dsl; requested: 12; completed: 10; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4105

- experiment_id: six_method_town10hd_seed_4105; method: chatscene; requested: 12; completed: 8; invalid: 0; failed: 4; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4105

- experiment_id: six_method_town10hd_seed_4105; method: proposed; requested: 12; completed: 7; invalid: 0; failed: 5; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4105

- experiment_id: g2v_improved_pilot_9101; method: random; requested: 5; completed: 0; invalid: 0; failed: 5; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9101

- experiment_id: g2v_improved_pilot_9101; method: search_only; requested: 5; completed: 0; invalid: 0; failed: 5; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9101

- experiment_id: g2v_improved_pilot_9101; method: llm_only; requested: 5; completed: 0; invalid: 0; failed: 5; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9101

- experiment_id: g2v_improved_pilot_9101; method: scenic_dsl; requested: 5; completed: 0; invalid: 0; failed: 5; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9101

- experiment_id: g2v_improved_pilot_9101; method: chatscene; requested: 5; completed: 0; invalid: 0; failed: 5; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9101

- experiment_id: g2v_improved_pilot_9101; method: proposed; requested: 5; completed: 0; invalid: 0; failed: 5; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9101

- experiment_id: g2v_improved_pilot_9102; method: random; requested: 5; completed: 0; invalid: 0; failed: 5; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9102

- experiment_id: g2v_improved_pilot_9102; method: search_only; requested: 5; completed: 0; invalid: 0; failed: 5; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9102

- experiment_id: g2v_improved_pilot_9102; method: llm_only; requested: 5; completed: 0; invalid: 0; failed: 5; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9102

- experiment_id: g2v_improved_pilot_9102; method: scenic_dsl; requested: 5; completed: 0; invalid: 0; failed: 5; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9102

- experiment_id: g2v_improved_pilot_9102; method: chatscene; requested: 5; completed: 0; invalid: 0; failed: 5; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9102

- experiment_id: g2v_improved_pilot_9102; method: proposed; requested: 5; completed: 0; invalid: 0; failed: 5; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9102

- experiment_id: g2v_improved_pilot_9103; method: random; requested: 5; completed: 0; invalid: 0; failed: 5; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9103

- experiment_id: g2v_improved_pilot_9103; method: search_only; requested: 5; completed: 0; invalid: 0; failed: 5; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9103

- experiment_id: g2v_improved_pilot_9103; method: llm_only; requested: 5; completed: 0; invalid: 0; failed: 5; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9103

- experiment_id: g2v_improved_pilot_9103; method: scenic_dsl; requested: 5; completed: 0; invalid: 0; failed: 5; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9103

- experiment_id: g2v_improved_pilot_9103; method: chatscene; requested: 5; completed: 0; invalid: 0; failed: 5; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9103

- experiment_id: g2v_improved_pilot_9103; method: proposed; requested: 5; completed: 0; invalid: 0; failed: 5; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9103

- experiment_id: g2v_spawn_pool_v2_9111; method: random; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9111

- experiment_id: g2v_spawn_pool_v2_9111; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9111

- experiment_id: g2v_spawn_pool_v2_9111; method: llm_only; requested: 5; completed: 1; invalid: 0; failed: 4; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9111

- experiment_id: g2v_spawn_pool_v2_9111; method: scenic_dsl; requested: 5; completed: 2; invalid: 0; failed: 3; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9111

- experiment_id: g2v_spawn_pool_v2_9111; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 2; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9111

- experiment_id: g2v_joint_feas_holdout_4201_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4201

- experiment_id: g2v_joint_feas_holdout_4201_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4201

- experiment_id: g2v_joint_feas_holdout_4201_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4201

- experiment_id: g2v_joint_feas_holdout_4201_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 2; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4201

- experiment_id: g2v_joint_feas_holdout_4201_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4201

- experiment_id: g2v_joint_feas_holdout_4201_v1; method: proposed; requested: 5; completed: 3; invalid: 0; failed: 2; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4201

- experiment_id: g2v_joint_feas_holdout_4202_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4202

- experiment_id: g2v_joint_feas_holdout_4202_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4202

- experiment_id: g2v_joint_feas_holdout_4202_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 2; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4202

- experiment_id: g2v_joint_feas_holdout_4202_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4202

- experiment_id: g2v_joint_feas_holdout_4202_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4202

- experiment_id: g2v_joint_feas_holdout_4202_v1; method: proposed; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4202

- experiment_id: g2v_joint_feas_holdout_4203_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4203

- experiment_id: g2v_joint_feas_holdout_4203_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4203

- experiment_id: g2v_joint_feas_holdout_4203_v1; method: llm_only; requested: 5; completed: 2; invalid: 0; failed: 3; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4203

- experiment_id: g2v_joint_feas_holdout_4203_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4203

- experiment_id: g2v_joint_feas_holdout_4203_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4203

- experiment_id: g2v_joint_feas_holdout_4203_v1; method: proposed; requested: 5; completed: 3; invalid: 0; failed: 2; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4203

- experiment_id: g2v_joint_feas_holdout_4204_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4204

- experiment_id: g2v_joint_feas_holdout_4204_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4204

- experiment_id: g2v_joint_feas_holdout_4204_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4204

- experiment_id: g2v_joint_feas_holdout_4204_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4204

- experiment_id: g2v_joint_feas_holdout_4204_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4204

- experiment_id: g2v_joint_feas_holdout_4204_v1; method: proposed; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4204

- experiment_id: g2v_joint_feas_holdout_4205_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4205

- experiment_id: g2v_joint_feas_holdout_4205_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4205

- experiment_id: g2v_joint_feas_holdout_4205_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4205

- experiment_id: g2v_joint_feas_holdout_4205_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4205

- experiment_id: g2v_joint_feas_holdout_4205_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4205

- experiment_id: g2v_joint_feas_holdout_4205_v1; method: proposed; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4205

- experiment_id: g2v_joint_feas_holdout_4206_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4206

- experiment_id: g2v_joint_feas_holdout_4206_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4206

- experiment_id: g2v_joint_feas_holdout_4206_v1; method: llm_only; requested: 5; completed: 2; invalid: 0; failed: 3; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4206

- experiment_id: g2v_joint_feas_holdout_4206_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4206

- experiment_id: g2v_joint_feas_holdout_4206_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4206

- experiment_id: g2v_joint_feas_holdout_4206_v1; method: proposed; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4206

- experiment_id: g2v_joint_feas_holdout_4207_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4207

- experiment_id: g2v_joint_feas_holdout_4207_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4207

- experiment_id: g2v_joint_feas_holdout_4207_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4207

- experiment_id: g2v_joint_feas_holdout_4207_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4207

- experiment_id: g2v_joint_feas_holdout_4207_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4207

- experiment_id: g2v_joint_feas_holdout_4207_v1; method: proposed; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4207

- experiment_id: g2v_joint_feas_holdout_4208_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4208

- experiment_id: g2v_joint_feas_holdout_4208_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4208

- experiment_id: g2v_joint_feas_holdout_4208_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4208

- experiment_id: g2v_joint_feas_calibration_9115_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9115

- experiment_id: g2v_joint_feas_calibration_9115_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9115

- experiment_id: g2v_joint_feas_calibration_9115_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 2; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9115

- experiment_id: g2v_joint_feas_calibration_9115_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9115

- experiment_id: g2v_joint_feas_calibration_9115_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9115

- experiment_id: g2v_joint_feas_calibration_9115_v1; method: proposed; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9115

- experiment_id: g2v_joint_feas_calibration_9116_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9116

- experiment_id: g2v_joint_feas_calibration_9116_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9116

- experiment_id: g2v_joint_feas_calibration_9116_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9116

- experiment_id: g2v_joint_feas_calibration_9116_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9116

- experiment_id: g2v_joint_feas_calibration_9116_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9116

- experiment_id: g2v_joint_feas_calibration_9116_v1; method: proposed; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9116

- experiment_id: g2v_joint_feas_calibration_9117_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9117

- experiment_id: g2v_joint_feas_calibration_9117_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9117

- experiment_id: g2v_joint_feas_calibration_9117_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9117

- experiment_id: g2v_joint_feas_calibration_9117_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9117

- experiment_id: g2v_joint_feas_calibration_9117_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9117

- experiment_id: g2v_joint_feas_calibration_9117_v1; method: proposed; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9117

- experiment_id: g2v_joint_feas_final_v3_4301_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4301

- experiment_id: g2v_joint_feas_final_v3_4301_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4301

- experiment_id: g2v_joint_feas_final_v3_4301_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4301

- experiment_id: g2v_joint_feas_final_v3_4301_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4301

- experiment_id: g2v_joint_feas_final_v3_4301_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4301

- experiment_id: g2v_joint_feas_final_v3_4301_v1; method: proposed; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4301

- experiment_id: g2v_joint_feas_final_v3_4302_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4302

- experiment_id: g2v_joint_feas_final_v3_4302_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4302

- experiment_id: g2v_joint_feas_final_v3_4302_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4302

- experiment_id: g2v_joint_feas_final_v3_4302_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4302

- experiment_id: g2v_joint_feas_final_v3_4302_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4302

- experiment_id: g2v_joint_feas_final_v3_4302_v1; method: proposed; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4302

- experiment_id: g2v_joint_feas_final_v3_4303_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4303

- experiment_id: g2v_joint_feas_final_v3_4303_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4303

- experiment_id: g2v_joint_feas_final_v3_4303_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4303

- experiment_id: g2v_joint_feas_final_v3_4303_v1; method: scenic_dsl; requested: 5; completed: 2; invalid: 0; failed: 3; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4303

- experiment_id: g2v_joint_feas_final_v3_4303_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4303

- experiment_id: g2v_joint_feas_final_v3_4303_v1; method: proposed; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4303

- experiment_id: g2v_joint_feas_final_v3_4304_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4304

- experiment_id: g2v_joint_feas_final_v3_4304_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4304

- experiment_id: g2v_joint_feas_final_v3_4304_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4304

- experiment_id: g2v_joint_feas_final_v3_4304_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4304

- experiment_id: g2v_joint_feas_final_v3_4304_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4304

- experiment_id: g2v_joint_feas_final_v3_4304_v1; method: proposed; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4304

- experiment_id: g2v_joint_feas_final_v3_4305_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4305

- experiment_id: g2v_joint_feas_final_v3_4305_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4305

- experiment_id: g2v_joint_feas_final_v3_4305_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4305

- experiment_id: g2v_joint_feas_final_v3_4305_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4305

- experiment_id: g2v_joint_feas_final_v3_4305_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4305

- experiment_id: g2v_joint_feas_final_v3_4305_v1; method: proposed; requested: 5; completed: 2; invalid: 0; failed: 3; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4305

- experiment_id: g2v_joint_feas_final_v3_4306_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4306

- experiment_id: g2v_joint_feas_final_v3_4306_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4306

- experiment_id: g2v_joint_feas_final_v3_4306_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4306

- experiment_id: g2v_joint_feas_final_v3_4306_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4306

- experiment_id: g2v_joint_feas_final_v3_4306_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4306

- experiment_id: g2v_joint_feas_final_v3_4306_v1; method: proposed; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4306

- experiment_id: g2v_joint_feas_final_v3_4307_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4307

- experiment_id: g2v_joint_feas_final_v3_4307_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4307

- experiment_id: g2v_joint_feas_final_v3_4307_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 2; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4307

- experiment_id: g2v_joint_feas_final_v3_4307_v1; method: scenic_dsl; requested: 5; completed: 2; invalid: 0; failed: 3; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4307

- experiment_id: g2v_joint_feas_final_v3_4307_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4307

- experiment_id: g2v_joint_feas_final_v3_4307_v1; method: proposed; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4307

- experiment_id: g2v_joint_feas_final_v3_4308_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4308

- experiment_id: g2v_joint_feas_final_v3_4308_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4308

- experiment_id: g2v_joint_feas_final_v3_4308_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4308

- experiment_id: g2v_joint_feas_final_v3_4308_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 2; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4308

- experiment_id: g2v_joint_feas_final_v3_4308_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 2; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4308

- experiment_id: g2v_joint_feas_final_v3_4308_v1; method: proposed; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4308

- experiment_id: g2v_joint_feas_final_v3_4309_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4309

- experiment_id: g2v_joint_feas_final_v3_4309_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4309

- experiment_id: g2v_joint_feas_final_v3_4309_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4309

- experiment_id: g2v_joint_feas_final_v3_4309_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4309

- experiment_id: g2v_joint_feas_final_v3_4309_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4309

- experiment_id: g2v_joint_feas_final_v3_4309_v1; method: proposed; requested: 5; completed: 2; invalid: 0; failed: 3; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4309

- experiment_id: g2v_joint_feas_final_v3_4310_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4310

- experiment_id: g2v_joint_feas_final_v3_4310_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4310

- experiment_id: g2v_joint_feas_final_v3_4310_v1; method: llm_only; requested: 5; completed: 0; invalid: 0; failed: 5; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4310

- experiment_id: g2v_joint_feas_final_v3_4310_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4310

- experiment_id: g2v_joint_feas_final_v3_4310_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4310

- experiment_id: g2v_joint_feas_final_v3_4310_v1; method: proposed; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4310

- experiment_id: g2v_joint_feas_final_v3_4311_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4311

- experiment_id: g2v_joint_feas_final_v3_4311_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4311

- experiment_id: g2v_joint_feas_final_v3_4311_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 2; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4311

- experiment_id: g2v_joint_feas_final_v3_4311_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 2; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4311

- experiment_id: g2v_joint_feas_final_v3_4311_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4311

- experiment_id: g2v_joint_feas_final_v3_4311_v1; method: proposed; requested: 5; completed: 3; invalid: 0; failed: 2; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4311

- experiment_id: g2v_joint_feas_final_v3_4312_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4312

- experiment_id: g2v_joint_feas_final_v3_4312_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4312

- experiment_id: g2v_joint_feas_final_v3_4312_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4312

- experiment_id: g2v_joint_feas_final_v3_4312_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4312

- experiment_id: g2v_joint_feas_final_v3_4312_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4312

- experiment_id: g2v_joint_feas_final_v3_4312_v1; method: proposed; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4312

- experiment_id: g2v_joint_feas_final_v3_4313_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4313

- experiment_id: g2v_joint_feas_final_v3_4313_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4313

- experiment_id: g2v_joint_feas_final_v3_4313_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4313

- experiment_id: g2v_joint_feas_final_v3_4313_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4313

- experiment_id: g2v_joint_feas_final_v3_4313_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4313

- experiment_id: g2v_joint_feas_final_v3_4313_v1; method: proposed; requested: 5; completed: 3; invalid: 0; failed: 2; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4313

- experiment_id: g2v_joint_feas_final_v3_4314_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4314

- experiment_id: g2v_joint_feas_final_v3_4314_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4314

- experiment_id: g2v_joint_feas_final_v3_4314_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4314

- experiment_id: g2v_joint_feas_final_v3_4314_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4314

- experiment_id: g2v_joint_feas_final_v3_4314_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4314

- experiment_id: g2v_joint_feas_final_v3_4314_v1; method: proposed; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4314

- experiment_id: g2v_joint_feas_final_v3_4315_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4315

- experiment_id: g2v_joint_feas_final_v3_4315_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4315

- experiment_id: g2v_joint_feas_final_v3_4315_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 2; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4315

- experiment_id: g2v_joint_feas_final_v3_4315_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 2; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4315

- experiment_id: g2v_joint_feas_final_v3_4315_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4315

- experiment_id: g2v_joint_feas_final_v3_4315_v1; method: proposed; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4315

- experiment_id: g2v_joint_feas_final_v3_4316_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4316

- experiment_id: g2v_joint_feas_final_v3_4316_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4316

- experiment_id: g2v_joint_feas_final_v3_4316_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4316

- experiment_id: g2v_joint_feas_final_v3_4316_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 2; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4316

- experiment_id: g2v_joint_feas_final_v3_4316_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4316

- experiment_id: g2v_joint_feas_final_v3_4316_v1; method: proposed; requested: 5; completed: 2; invalid: 0; failed: 3; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4316

- experiment_id: g2v_joint_feas_final_v3_4317_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4317

- experiment_id: g2v_joint_feas_final_v3_4317_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4317

- experiment_id: g2v_joint_feas_final_v3_4317_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4317

- experiment_id: g2v_joint_feas_final_v3_4317_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4317

- experiment_id: g2v_joint_feas_final_v3_4317_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4317

- experiment_id: g2v_joint_feas_final_v3_4317_v1; method: proposed; requested: 5; completed: 3; invalid: 0; failed: 2; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4317

- experiment_id: g2v_joint_feas_final_v3_4318_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4318

- experiment_id: g2v_joint_feas_final_v3_4318_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4318

- experiment_id: g2v_joint_feas_final_v3_4318_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4318

- experiment_id: g2v_joint_feas_final_v3_4318_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4318

- experiment_id: g2v_joint_feas_final_v3_4318_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4318

- experiment_id: g2v_joint_feas_final_v3_4318_v1; method: proposed; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4318

- experiment_id: g2v_joint_feas_final_v3_4319_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4319

- experiment_id: g2v_joint_feas_final_v3_4319_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4319

- experiment_id: g2v_joint_feas_final_v3_4319_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 2; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4319

- experiment_id: g2v_joint_feas_final_v3_4319_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4319

- experiment_id: g2v_joint_feas_final_v3_4319_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4319

- experiment_id: g2v_joint_feas_final_v3_4319_v1; method: proposed; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4319

- experiment_id: g2v_joint_feas_final_v3_4320_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4320

- experiment_id: g2v_joint_feas_final_v3_4320_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4320

- experiment_id: g2v_joint_feas_final_v3_4320_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4320

- experiment_id: g2v_joint_feas_final_v3_4320_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 2; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4320

- experiment_id: g2v_joint_feas_final_v3_4320_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4320

- experiment_id: g2v_joint_feas_final_v3_4320_v1; method: proposed; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4320

- experiment_id: g2v_joint_feas_final_v3_4321_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4321

- experiment_id: g2v_joint_feas_final_v3_4321_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4321

- experiment_id: g2v_joint_feas_final_v3_4321_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 2; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4321

- experiment_id: g2v_joint_feas_final_v3_4321_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4321

- experiment_id: g2v_joint_feas_final_v3_4321_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4321

- experiment_id: g2v_joint_feas_final_v3_4321_v1; method: proposed; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4321

- experiment_id: g2v_joint_feas_final_v3_4322_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4322

- experiment_id: g2v_joint_feas_final_v3_4322_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4322

- experiment_id: g2v_joint_feas_final_v3_4322_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4322

- experiment_id: g2v_joint_feas_final_v3_4322_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4322

- experiment_id: g2v_joint_feas_final_v3_4322_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4322

- experiment_id: g2v_joint_feas_final_v3_4322_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4322

- experiment_id: g2v_joint_feas_final_v3_4322_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4322

- experiment_id: g2v_joint_feas_final_v3_4322_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4322

- experiment_id: g2v_joint_feas_final_v3_4322_v1; method: scenic_dsl; requested: 5; completed: 1; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4322

- experiment_id: g2v_joint_feas_final_v3_4322_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4322

- experiment_id: g2v_joint_feas_final_v3_4322_v1; method: proposed; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4322

- experiment_id: g2v_joint_feas_final_v3_4323_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4323

- experiment_id: g2v_joint_feas_final_v3_4323_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4323

- experiment_id: g2v_joint_feas_final_v3_4323_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 2; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4323

- experiment_id: g2v_joint_feas_final_v3_4323_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4323

- experiment_id: g2v_joint_feas_final_v3_4323_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4323

- experiment_id: g2v_joint_feas_final_v3_4323_v1; method: proposed; requested: 5; completed: 3; invalid: 0; failed: 2; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4323

- experiment_id: g2v_joint_feas_final_v3_4324_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4324

- experiment_id: g2v_joint_feas_final_v3_4324_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4324

- experiment_id: g2v_joint_feas_final_v3_4324_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 2; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4324

- experiment_id: g2v_joint_feas_final_v3_4324_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4324

- experiment_id: g2v_joint_feas_final_v3_4324_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4324

- experiment_id: g2v_joint_feas_final_v3_4324_v1; method: proposed; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4324

- experiment_id: g2v_joint_feas_final_v3_4325_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4325

- experiment_id: g2v_joint_feas_final_v3_4325_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4325

- experiment_id: g2v_joint_feas_final_v3_4325_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4325

- experiment_id: g2v_joint_feas_final_v3_4325_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4325

- experiment_id: g2v_joint_feas_final_v3_4325_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4325

- experiment_id: g2v_joint_feas_final_v3_4325_v1; method: proposed; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4325

- experiment_id: g2v_joint_feas_final_v3_4326_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4326

- experiment_id: g2v_joint_feas_final_v3_4326_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4326

- experiment_id: g2v_joint_feas_final_v3_4326_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4326

- experiment_id: g2v_joint_feas_final_v3_4326_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 2; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4326

- experiment_id: g2v_joint_feas_final_v3_4326_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4326

- experiment_id: g2v_joint_feas_final_v3_4326_v1; method: proposed; requested: 5; completed: 1; invalid: 0; failed: 4; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4326

- experiment_id: g2v_joint_feas_final_v3_4327_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4327

- experiment_id: g2v_joint_feas_final_v3_4327_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4327

- experiment_id: g2v_joint_feas_final_v3_4327_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4327

- experiment_id: g2v_joint_feas_final_v3_4327_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4327

- experiment_id: g2v_joint_feas_final_v3_4327_v1; method: chatscene; requested: 5; completed: 2; invalid: 0; failed: 3; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4327

- experiment_id: g2v_joint_feas_final_v3_4327_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4327

- experiment_id: g2v_joint_feas_final_v3_4327_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4327

- experiment_id: g2v_joint_feas_final_v3_4327_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4327

- experiment_id: g2v_joint_feas_final_v3_4327_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4327

- experiment_id: g2v_joint_feas_final_v3_4327_v1; method: chatscene; requested: 5; completed: 2; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4327

- experiment_id: g2v_joint_feas_final_v3_4327_v1; method: proposed; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4327

- experiment_id: g2v_joint_feas_final_v3_4328_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4328

- experiment_id: g2v_joint_feas_final_v3_4328_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4328

- experiment_id: g2v_joint_feas_final_v3_4328_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 2; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4328

- experiment_id: g2v_joint_feas_final_v3_4328_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4328

- experiment_id: g2v_joint_feas_final_v3_4328_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4328

- experiment_id: g2v_joint_feas_final_v3_4328_v1; method: proposed; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4328

- experiment_id: g2v_joint_feas_final_v3_4329_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4329

- experiment_id: g2v_joint_feas_final_v3_4329_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4329

- experiment_id: g2v_joint_feas_final_v3_4329_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4329

- experiment_id: g2v_joint_feas_final_v3_4329_v1; method: scenic_dsl; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4329

- experiment_id: g2v_joint_feas_final_v3_4329_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4329

- experiment_id: g2v_joint_feas_final_v3_4329_v1; method: proposed; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4329

- experiment_id: g2v_joint_feas_final_v3_4330_v1; method: random; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4330

- experiment_id: g2v_joint_feas_final_v3_4330_v1; method: search_only; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4330

- experiment_id: g2v_joint_feas_final_v3_4330_v1; method: llm_only; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4330

- experiment_id: g2v_joint_feas_final_v3_4330_v1; method: scenic_dsl; requested: 5; completed: 2; invalid: 0; failed: 3; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4330

- experiment_id: g2v_joint_feas_final_v3_4330_v1; method: chatscene; requested: 5; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4330

- experiment_id: g2v_joint_feas_final_v3_4330_v1; method: proposed; requested: 5; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 4330

- experiment_id: final_six_method_seed_9501; method: random; requested: 12; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9501

- experiment_id: final_six_method_seed_9501; method: search_only; requested: 12; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9501

- experiment_id: final_six_method_seed_9501; method: llm_only; requested: 12; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9501

- experiment_id: final_six_method_seed_9501; method: scenic_dsl; requested: 12; completed: 3; invalid: 0; failed: 2; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9501

- experiment_id: final_six_method_seed_9501; method: chatscene; requested: 12; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9501

- experiment_id: final_v41_repair_seed_9501; method: random; requested: 12; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9501

- experiment_id: final_v41_repair_seed_9501; method: search_only; requested: 12; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9501

- experiment_id: final_v41_repair_seed_9501; method: llm_only; requested: 12; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9501

- experiment_id: final_v41_repair_seed_9501; method: scenic_dsl; requested: 12; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9501

- experiment_id: final_v41_repair_seed_9501; method: chatscene; requested: 12; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9501

- experiment_id: final_v41_repair_seed_9502; method: random; requested: 12; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9502

- experiment_id: final_v41_repair_seed_9502; method: search_only; requested: 12; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9502

- experiment_id: final_v41_repair_seed_9502; method: llm_only; requested: 12; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9502

- experiment_id: final_v41_repair_seed_9502; method: scenic_dsl; requested: 12; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9502

- experiment_id: final_v41_repair_seed_9502; method: chatscene; requested: 12; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9502

- experiment_id: final_v41_repair_seed_9503; method: random; requested: 12; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9503

- experiment_id: final_v41_repair_seed_9503; method: search_only; requested: 12; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9503

- experiment_id: final_v41_repair_seed_9503; method: llm_only; requested: 12; completed: 3; invalid: 0; failed: 1; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9503

- experiment_id: final_v41_repair_seed_9503; method: scenic_dsl; requested: 12; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9503

- experiment_id: final_v41_repair_seed_9503; method: chatscene; requested: 12; completed: 3; invalid: 0; failed: 2; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9503

- experiment_id: final_v41_repair_seed_9504; method: random; requested: 12; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9504

- experiment_id: final_v41_repair_seed_9504; method: search_only; requested: 12; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9504

- experiment_id: final_v41_repair_seed_9504; method: llm_only; requested: 12; completed: 3; invalid: 0; failed: 3; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9504

- experiment_id: final_v41_repair_seed_9504; method: scenic_dsl; requested: 12; completed: 3; invalid: 0; failed: 3; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9504

- experiment_id: final_v41_repair_seed_9504; method: chatscene; requested: 12; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9504

- experiment_id: final_v41_repair_seed_9505; method: random; requested: 12; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9505

- experiment_id: final_v41_repair_seed_9505; method: search_only; requested: 12; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9505

- experiment_id: final_v41_repair_seed_9505; method: llm_only; requested: 12; completed: 3; invalid: 0; failed: 3; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9505

- experiment_id: final_v41_repair_seed_9505; method: scenic_dsl; requested: 12; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9505

- experiment_id: final_v41_repair_seed_9505; method: chatscene; requested: 12; completed: 3; invalid: 0; failed: 0; CARLA: configured runtime; LLM: llama3.1:8b; seed: 9505
