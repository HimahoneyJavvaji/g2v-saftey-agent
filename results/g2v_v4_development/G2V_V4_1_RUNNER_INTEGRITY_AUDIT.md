# G2V-V4.1 Runner Integrity Audit

## Hash verification

SHA-256 and file-length checks were run against the frozen manifests after the
runner implementation and offline test suite:

| Evidence set | Manifest entries | Verified unchanged | Mismatches |
|---|---:|---:|---:|
| FINAL V3 integrity manifest | 2,213 | 2,213 | 0 |
| Preserved FINAL V3 backup manifest | 311 | 311 | 0 |
| Pre-task V4 pilot/config/audit integrity snapshot | 16 | 16 | 0 |

No missing or changed files were found in any of these manifest sets. The
V3 check covered the files listed by
`results/g2v_v4_development/integrity/final_v3_integrity_before.json`.
The V4 check used the pre-task session integrity snapshot, including the
fingerprinted pilot/configuration/audit evidence.

## Scope and limitations

- No FINAL V3 source, configuration, result, report, or backup was modified.
- No existing V4 source, configuration, pilot result, raw trace, or audit report
  was modified.
- New runner code, tests, and reports are confined to the separate V4.1
  development line.
- No CARLA simulation, Ollama request, pilot, or full experiment was run.
- The workspace is not a Git repository, so a repository diff/status audit was
  unavailable. Integrity was checked directly against the recorded hashes and
  lengths.
- Verification proves the listed manifest entries are unchanged; it does not
  establish hashes for historical files absent from those manifests.
