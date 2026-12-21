# Failure and missingness report

## Reconciliation

- Raw final result rows: 526
- Valid completed result rows: 526
- Final attempt rows: 642
- Final raw directories: 30

## Integrity observations

- No audit integrity failures detected.

## TTC missingness

| method | valid_completed | finite_ttc | missing_ttc | missing_pct | missing_status_counts |
|---|---|---|---|---|---|
| Random | 90 | 74 | 16 | 17.77777777777778 | non_closing=12; outside_lateral_corridor=4 |
| Search-only | 90 | 69 | 21 | 23.333333333333332 | non_closing=14; outside_lateral_corridor=7 |
| Independent LLM | 87 | 85 | 2 | 2.2988505747126435 | non_closing=2 |
| Scenic-inspired DSL | 85 | 78 | 7 | 8.235294117647058 | non_closing=7 |
| ChatScene-inspired | 89 | 88 | 1 | 1.1235955056179776 | outside_lateral_corridor=1 |
| Proposed G2V | 85 | 80 | 5 | 5.882352941176471 | non_closing=5 |