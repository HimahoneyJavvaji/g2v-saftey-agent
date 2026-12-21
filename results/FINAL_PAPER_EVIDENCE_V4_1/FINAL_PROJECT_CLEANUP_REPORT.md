# Final project cleanup report

## Actions

Thirty-four superseded 51/90 checkpoint files (reports, tables, plots, integrity snapshots, and the previous partial evidence generator) were preserved as copies in [archive_checkpoint_51_of_90/](./archive_checkpoint_51_of_90/). Two obsolete partial plots, two seed-9501 checkpoint graphs, and two generated Python cache files were moved from the package root into clearly named archive subfolders after checking that no current report referenced them. The former generator was renamed to `generate_final_evidence.py` to reflect its final-snapshot inputs and output. Root-level final CSVs, reports, and figures are now the authoritative completed package; the older partial checkpoint remains identifiable and was not presented as final.

The complete archive inventory, original relative paths, archive destinations, and action types are recorded in [CLEANUP_MANIFEST.csv](./CLEANUP_MANIFEST.csv). Checkpoint evidence was copied; the six root artifacts were moved, not deleted. Historical V3/V4 evidence, raw experiment results, source, tests, configurations, manifests, literature, backups, and references were not deleted.

## Final package

The final evidence is in this directory. Canonical raw records are in `raw_final_baselines/` and `raw_final_g2v_v4_1/`; final aggregate CSVs, paper-ready figures, protocol, reports, and hashes are at the package root. The prior 51/90 checkpoint and frozen protocol remain available for provenance. No cleanup action changed the experiment result counts.
