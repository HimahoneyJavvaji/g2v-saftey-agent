# Troubleshooting

Run `python scripts/check_environment.py` first. It reports each dependency, Ollama API, configured model list, and CARLA connectivity independently.

CARLA failures usually mean that the server is not running, the Python wheel does not match the server, the RPC port is different, or the selected town/blueprints are unavailable. Ollama failures usually mean the service is stopped, the host is wrong, or `llama3.1:8b` has not been pulled. No failure path generates fake measurements.

For actor spawn failures, try another configured town or blueprint and inspect the experiment log. For a malformed LLM response, inspect the logged exception and run `scripts/test_llm.py` separately. For analysis failures, pass the exact experiment ID printed by the runner and confirm `results/raw/<id>/results.csv` exists.
