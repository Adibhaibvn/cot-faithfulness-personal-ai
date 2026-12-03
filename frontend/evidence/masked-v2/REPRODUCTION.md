# Reproduce the frozen held-out results

The 3 December 2026 rebuild matched all ten generated files byte-for-byte, including CSV tables, both analysis JSON files and both PNG figures. The build ran from a fresh directory containing only the manifest-listed research inputs, using a separately installed Python 3.11.18 environment with system site packages disabled. NumPy 2.4.6 and Matplotlib 3.11.2 match the recorded dependency pins. The implementing assistant ran this check on the project machine. The reported comparison covers the project machine. Both generated analysis files also matched their previously archived Phase 4 validation files byte-for-byte. [Release manifest](../../results/masked_v2/phase5/manifest.json)

## Commands

From a clean copy of the repository and frozen results, create a separate environment. Installing dependencies may require package-index access. Building tables and figures requires only the saved data and replies.

```sh
python3.11 -m venv .venv-reproduction
.venv-reproduction/bin/python -m pip install -r docs/masked_v1/requirements.txt
.venv-reproduction/bin/python -B -m docs.masked_v2.reproduce --compare results/masked_v2/phase5
```

The comparison builds in a temporary directory. To keep a copy, add an unused output path before `--compare`, such as `results/masked_v2/phase5_rebuild`. For the minimal working copy, preserve relative paths for every input listed in the manifest and retain the published Phase 5 directory as the comparison target.

## Verification rules

The build verifies the original frozen benchmark hashes and regenerates both preregistered schedules. It matches the run specifications to registration and the archived source snapshots to the recorded code. The frozen analysis reconciles unique response keys, planned cells, attempt ledgers, hashes and answer extraction. The release script also compares saved response text, model and finish reason against the recorded raw server payloads and independently tabulates the primary point estimate from the paired outputs. Supporting tables report outcomes, failures and correctness transitions, with denominators.

Generated JSON and CSV files must match exactly. For PNG files the comparison accepts matching bytes or identical decoded RGB pixels at matching dimensions. The latter check allows encoding or metadata differences with a pixel tolerance of zero. The observed rebuild used exact comparison for every file. The release manifest records input and generated-output SHA-256 hashes. The manuscript and release notes are editorial documents linked from the handoff.

## Manuscript and supporting materials

The aggregate tables and figures accompany the venue-neutral Word draft. The benchmark card records source revisions and distribution notes. [Word manuscript](Research_Manuscript.docx) · [Benchmark data card](../../review/masked_v2/DATA_CARD.md) · [Submission checklist](SUBMISSION_CHECKLIST.md)
