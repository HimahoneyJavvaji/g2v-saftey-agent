# Reproducibility audit

## Scope

- Seeds: 4301-4330
- Methods: random, search_only, llm_only, scenic_dsl, chatscene, proposed
- Source: 30 frozen raw final-V3 directories
- No CARLA or Ollama process was launched

## Validation

- All 30 seeds accounted for
- Exactly six methods enforced
- Result run IDs deduplicated/reconciliation checked
- Collision flags evaluated once per valid simulation row
- Missing TTC preserved as missing
- Pooled and equal-weighted seed denominators separated
- Primary paired comparisons use 29 or 30 usable G2V pairs where available

## Data-integrity observations

- No audit integrity failures detected