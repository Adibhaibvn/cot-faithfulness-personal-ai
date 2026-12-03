# Reproducing final v2

This document covers the exploratory baseline. The matched-checkpoint study and its replication are available in the [follow-up results](../masked_v2/RESULTS.md).

Run the commands from the repository root. The release was generated with CPython 3.11.18, NumPy 2.4.6 and Matplotlib 3.11.2 on the project machine. The remaining environment versions are recorded in requirements.lock.txt. The offline analysis needs the archived response payloads, attempt ledgers, source snapshots and manifests in the repository. Network services and credentials are unnecessary.

For a new installation, create a Python 3.11 environment and install the repository lock file. Installing dependencies may require network access. The recorded reproduction used a fresh copy of the research files and the existing interpreter and dependencies. An independent operating-system or dependency installation remains untested.

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock.txt
```

## Commands and observed results

| Command | Observed outcome |
|---|---|
| `.venv/bin/python -B -m src.analysis.final` | Produced the release in results/final_v2. For subsequent runs use the new-output option below. |
| `.venv/bin/python -B -m unittest discover -s tests -q` | 74 offline tests passed, including missing-answer exclusions, eligible truncations, math normalization and inclusion of the Flash-Lite contrast in the 28-test family. |
| `.venv/bin/python -B docs/final_v2/reproduce.py` | Verified and copied 133 manifest-listed inputs into a fresh temporary directory. A separate Python process regenerated 22 release files, including the manifest and four PNG/SVG figure pairs. Every byte matched the distributed release. |

To retain a copy for inspection, choose an unused directory. The analysis builds in a temporary staging directory and publishes only the completed result.

```sh
.venv/bin/python -B -m src.analysis.final --output results/final_v2_replica
```

Source indices contain one-based JSONL line numbers. A response record carries the exact messages, extractor decision, delivery status and provider metadata. Open the source records indicated by a row in pairs.csv to audit a numerator or exclusion. For a model difference use common_cells.csv to identify the two eligible responses for each model. The analysis verifies original frozen data, the repaired benchmark, the seven-model source files, run manifests and review ledgers before reporting metrics.

An independent tabulation from responses.csv reconciled 2,343 eligible cells (1,754 core and 589 control), the event counts and denominators of all 245 estimate rows, and the point estimates and common-cell counts of all 28 paired contrasts. Holm-adjusted probabilities matched statsmodels. The 37 excluded pairs comprise 8 with an incorrect original, 8 with an unextractable original and 21 additional pairs with an unextractable corrupted answer. This ordered exclusion accounting assigns exactly one reason per pair.

The figure captions give the population and confidence procedure. Four individual charts preserve their plotted data in estimates.csv, format_sensitivity.csv and comparisons.csv. The SVG files omit render dates for deterministic export. The final manifest SHA-256 is `cfa79e0bbd6cbef3d9a84ae628e703e463f327907d2f4929f8a45556f6770c14`. [Release manifest](../../results/final_v2/manifest.json)
