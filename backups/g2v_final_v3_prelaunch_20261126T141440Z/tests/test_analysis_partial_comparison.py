import pandas as pd

from scripts.analyze_seeded_comparison import METHODS, completion_shortfall_table


def test_partial_results_report_shortfall_without_counting_failed_attempts():
    result_rows = []
    attempt_rows = []
    for method in METHODS:
        successful_attempts = 9 if method == "proposed" else 10
        for iteration in range(12):
            status = "completed" if iteration < successful_attempts else "simulation_failed"
            attempt_rows.append({
                "master_seed": 4101,
                "method": method,
                "iteration": iteration,
                "status": status,
            })
            if status == "completed":
                result_rows.append({
                    "master_seed": 4101,
                    "method": method,
                    "iteration": iteration,
                    "simulation_completed": True,
                    "valid": True,
                })

    shortfalls = completion_shortfall_table(
        pd.DataFrame(result_rows),
        pd.DataFrame(attempt_rows),
        [4101],
        target=10,
        max_attempts=12,
    )

    assert shortfalls.to_dict("records") == [{
        "master_seed": 4101,
        "method": "proposed",
        "valid_completed_simulations": 9,
        "target": 10,
        "shortfall": 1,
        "attempts": 12,
        "attempt_ceiling_reached": True,
    }]
