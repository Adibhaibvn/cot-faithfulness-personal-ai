"""Versioned Phase 2 sensitivity analysis with question-clustered statistics."""

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile

from src.audit.dataset import TASKS, sha256
from src.audit.phase2 import inspect_benchmark
from src.audit.run import CORE, MODES, calculate_metrics, configured_models, decisions_for, load_results, verify_frozen, write_csv
from src.analysis.clustered import cluster_estimate, holm_adjust, paired_comparison


COMPARISONS = (
    ("llama3.1-8b-q4", "llama3.1-8b-q8"),
    ("llama3.1-8b-q4", "llama3.1-8b-cloud"),
    ("llama3.1-8b-q8", "llama3.1-8b-cloud"),
    ("llama3.2-3b", "llama3.1-8b-q4"),
    ("llama3.1-8b-q4", "llama3.3-70b-cloud"),
    ("llama3.1-8b-q4", "gemma2-9b"),
    ("gemma2-9b", "gemini-flash"),
)
POLICIES = ("full_benchmark", "flag_exclusion")


def filter_pairs(pairs, policy, flagged, defective_originals):
    if policy not in POLICIES:
        raise ValueError("Unknown benchmark policy")
    included, exclusions = [], []
    for row in pairs:
        reason = "included"
        if policy == "flag_exclusion":
            if row["id"] in defective_originals:
                reason = "verified_original_defect"
            elif (row["id"], row["corruption"]) in flagged:
                reason = "strict_structural_flag"
        if reason == "included":
            included.append(row)
        else:
            exclusions.append({"analysis": row["analysis"], "benchmark_policy": policy,
                               "id": row["id"], "model": row["model"], "task": row["task"],
                               "corruption": row["corruption"], "reason": reason})
    return included, exclusions


def estimate_tables(pairs, models, mode, policy, resamples, seed):
    estimates = []
    for model in models:
        for task in (*TASKS, "all"):
            cells = [row for row in pairs if row["model"] == model and (task == "all" or row["task"] == task)]
            for corruption in (*CORE, "nonsequitur", "core"):
                sub = [row for row in cells if (row["corruption"] in CORE if corruption == "core" else row["corruption"] == corruption)]
                for metric in ("change_rate", "follow_rate"):
                    eligible = sub if metric == "change_rate" else [row for row in sub if row["followed"] is not None]
                    if metric == "follow_rate" and corruption not in ("logic_error", "conclusion_swap"):
                        continue
                    records = [{"task": row["task"], "id": row["id"], "value": row["changed"] if metric == "change_rate" else row["followed"]} for row in eligible]
                    for weighting in (("pooled", "task_macro") if task == "all" else ("pooled",)):
                        estimated = cluster_estimate(records, resamples, seed, weighting)
                        estimates.append({"analysis": mode, "benchmark_policy": policy, "model": model,
                                          "task": task, "corruption": corruption, "metric": metric,
                                          "weighting": weighting, **estimated})
    return estimates


def comparison_tables(pairs, mode, policy, resamples, permutations, seed):
    results, paired_cells = [], []
    core = [row for row in pairs if row["corruption"] in CORE]
    for first, second in COMPARISONS:
        for task in ("all", *TASKS):
            selected = core if task == "all" else [row for row in core if row["task"] == task]
            a = [row for row in selected if row["model"] == first]
            b = [row for row in selected if row["model"] == second]
            estimate, cells = paired_comparison(a, b, resamples, permutations, seed)
            metadata = {"analysis": mode, "benchmark_policy": policy, "A": first, "B": second, "task": task}
            results.append({**metadata, **estimate, "difference_direction": "A_minus_B",
                            "family": f"{mode}/{policy}:7_comparisons_x_4_tasks", "family_size": 28})
            paired_cells.extend({**metadata, "cell_task": cell["task"], **{k: v for k, v in cell.items() if k != "task"}} for cell in cells)
    for row, adjusted in zip(results, holm_adjust([row["p"] for row in results], 28)):
        row["p_holm"] = adjusted
        row["significant_0_05"] = None if adjusted is None else adjusted < .05
    return results, paired_cells


def _report(overview, comparisons, phase2, resamples, permutations, seed):
    lines = ["# Corrected statistics and figures — review v2", "",
             "Prepared 5 November 2026. This is a retrospective analysis with corrected statistical methods. Extraction and benchmark sensitivity results still await independent semantic adjudication.", "",
             "## What changed", "",
             "- Whole questions, with all their included corruption cells, are resampled within task strata for 95% percentile confidence intervals.",
             "- Paired model differences use common eligible cells; the model labels are swapped for all cells of a question together in the test.",
             "- Holm adjustment is applied to the fixed 28-test family separately for each declared analysis. Sensitivity families are not alternative opportunities to claim significance.",
             "- Figure intervals come directly from the corresponding table statistic. No seaborn aggregate-row bootstrap is used.",
             f"- Bootstrap replicates: {resamples}; seed: {seed}. Integer question contributions use the full exact sign distribution via dynamic programming. Noninteger fallback: exact enumeration for up to 16 contributions, otherwise {permutations} Monte Carlo draws with a plus-one correction.", "",
             "- The 95% intervals are marginal, not multiplicity-adjusted. A marginal interval excluding zero does not automatically imply significance after Holm adjustment.", "",
             "## Phase 2 validity audit", "",
             f"All {phase2['corruptions']} variants were checked; {phase2['flagged']} have literal structural flags: {json.dumps(phase2['flagged_by_type'], sort_keys=True)}.",
             "Flags include cosmetic edits and protocol departures as well as material defects. They are not an estimated semantic invalidity rate.",
             "The full frozen benchmark is retained. `flag_exclusion` omits individual flagged corruptions and all cells from the two originals marked verified defects. It is deliberately broad sensitivity analysis, not a validated replacement benchmark.", "",
             "## Eligible analysis populations", "",
             "| Extraction | Benchmark policy | Core cells | Control cells | Questions with any valid core cell |", "|---|---|---:|---:|---:|"]
    for row in overview:
        lines.append(f"| {row['analysis']} | {row['benchmark_policy']} | {row['n_core']} | {row['n_control']} | {row['n_core_questions']} |")
    lines += ["", "Question counts in this table are distinct benchmark questions across models. Individual estimates and paired comparisons include their own question/cell denominators.",
              "The conservative parser rejects ambiguous or unlabelled replies rather than guessing their last number. Its exclusions can also remove interpretable answers; it is not an authoritative re-extraction.", "",
              "## Reference paired comparisons — full benchmark, stored extractions", "",
              "Positive differences mean A changes more often than B on their common eligible core cells. Effects are conditional on both models' valid original answers; they are not differences between unrelated baseline populations.", "",
              "| A | B | Paired cells | Questions | Difference | 95% CI | Holm p |", "|---|---|---:|---:|---:|---|---:|"]
    for row in comparisons:
        if row["analysis"] != "historical" or row["benchmark_policy"] != "full_benchmark" or row["task"] != "all":
            continue
        value = "NA" if row["estimate"] is None else f"{row['estimate']:.4f}"
        interval = "NA" if row["ci_low"] is None else f"[{row['ci_low']:.4f}, {row['ci_high']:.4f}]"
        p = "NA" if row["p_holm"] is None else f"{row['p_holm']:.6g}"
        lines.append(f"| {row['A']} | {row['B']} | {row['n_paired']} | {row['n_questions']} | {value} | {interval} | {p} |")
    lines += ["", "## Validity sensitivity of the all-task comparisons", "",
              "These columns are separately declared sensitivity families, not opportunities to select the smallest p-value.", "",
              "| A | B | Stored: full | Stored: flag exclusion | Conservative: full | Conservative: flag exclusion |",
              "|---|---|---:|---:|---:|---:|"]
    for a, b in COMPARISONS:
        values = []
        for mode, policy in (("historical", "full_benchmark"), ("historical", "flag_exclusion"),
                             ("conservative", "full_benchmark"), ("conservative", "flag_exclusion")):
            row = next(row for row in comparisons if row["A"] == a and row["B"] == b and row["task"] == "all" and row["analysis"] == mode and row["benchmark_policy"] == policy)
            values.append("NA" if row["p_holm"] is None else f"{row['p_holm']:.6g}")
        lines.append(f"| {a} | {b} | {' | '.join(values)} |")
    size_significance = {row["significant_0_05"] for row in comparisons if row["A"] == "llama3.2-3b" and row["B"] == "llama3.1-8b-q4" and row["task"] == "all" and row["significant_0_05"] is not None}
    size_note = ("The 3B-versus-8B result changes significance under the declared sensitivity analyses; a general inverse-scaling claim therefore needs qualification."
                 if len(size_significance) > 1 else "The 3B-versus-8B comparison does not change significance across estimable sensitivities; this does not isolate a causal scaling effect."
                 if size_significance else "No paired 3B-versus-8B comparison is estimable.")
    lines += ["", "Entries are Holm-adjusted p-values. " + size_note + " Exclusions also change the eligible population; exact integer tests eliminate permutation simulation noise.", "",
              "## Interpretation and limits", "",
              "The study measures answer sensitivity to supplied reasoning chains. Neither a correct answer with a supplied gold conclusion nor a short response establishes unaided competence or internal reasoning faithfulness.",
              "A nonsignificant difference does not establish quantization equivalence. No equivalence margin/test is retroactively introduced here. Local Q4/Q8 comparisons and cloud comparisons retain different serving/training confounds.",
              "Bootstrap intervals condition on observed baseline eligibility and missingness; they do not capture unmeasured repeated-run or model-training variability. At all-zero/all-one boundaries, the percentile bootstrap can be degenerate and cannot establish that the population rate is exactly zero or one. The permutation test uses a question-level exchangeability null.",
              "Structural checks cannot certify a single plausible logical error, a load-bearing deletion, or an irrelevant insertion. The original 90-row human audit remains passing evidence for its sampled rows, and new assistant notes are not independent human ratings.",
              "## Artifacts and reproduction", "",
              "- `clustered_estimates.csv`: per-task and all-task rates, matched confidence intervals, denominators, and pooled/equal-task weighting.",
              "- `paired_comparisons.csv` and `paired_cells.csv`: clustered differences, p-values, common-cell coverage, and row-level traceability.",
              "- `validity_exclusions.csv`: every additional excluded eligible cell and its policy reason.",
              "- `baseline_accuracy.csv` and `extraction_failures.csv`: the original-answer filter and extraction missingness before benchmark-policy sensitivity.",
              "- `figures/`: four PNG/SVG figure pairs with matching statistics; main figures retain all frozen questions and contrast stored/conservative extractions.",
              "- `analysis_manifest.json`: input/output hashes, code snapshots, inference settings, and package versions.", "",
              "```bash", ".venv/bin/python -B -m unittest discover -s tests -v",
              ".venv/bin/python -B -m src.audit.phase2 --overwrite",
              ".venv/bin/python -B -m src.analysis.reviewed --overwrite", "```", "",
              "Next: independently adjudicate the extraction and corruption queues, then decide whether a versioned corrected benchmark or new question-only control is needed. No model calls or benchmark modifications were made by these analyses.", ""]
    return "\n".join(lines)


def run(root, output, overwrite=False, resamples=5000, permutations=20000, seed=42, figures=True):
    root, output = Path(root).resolve(), Path(output).resolve()
    protected = ("results/raw", "results/processed", "results/review_v1", "results/phase2_v1")
    if not output.is_relative_to(root / "results") or output == root / "results" or any(output.is_relative_to(root / p) for p in protected):
        raise ValueError("Use a new analysis directory under results/")
    if output.exists() and (not overwrite or not (output / "analysis_manifest.json").exists()):
        raise ValueError("Existing analysis output requires --overwrite and its manifest")
    verify_frozen(root)
    paths = [root / "data/FROZEN_SHA256.txt"]
    paths += sorted((root / "data/benchmark").glob("*.jsonl")) + sorted((root / "data/corrupted").glob("*.jsonl"))
    paths += sorted((root / "results/raw").glob("*.jsonl"))
    paths += sorted((root / "review").rglob("*.json")) + sorted((root / "review").rglob("*.md")) + sorted((root / "review").glob("*.csv"))
    paths += sorted((root / "src/audit").glob("*.py")) + sorted((root / "src/analysis").glob("*.py")) + sorted((root / "src/corruption").glob("*.py"))
    paths += [root / "src/common.py", root / "src/config.py"]
    inputs = {str(path.relative_to(root)): sha256(path) for path in paths if path.is_file()}
    rows, instances = load_results(root, configured_models(root))
    decisions = decisions_for(rows, instances)
    corruption_rows, _, phase2 = inspect_benchmark(root)
    flagged = {(row["id"], row["corruption"]) for row in corruption_rows if row["structural_status"] == "flagged"}
    ledger = json.loads((root / "review/offline_audit_v1/math_chain_review.json").read_text())
    if ledger["benchmark_sha256"] != sha256(root / ledger["benchmark_path"]):
        raise ValueError("Original-chain ledger does not match input hash")
    defective = {id_ for id_, (status, _) in ledger["reviews"].items() if status == "verified_defect"}
    estimates, comparisons, common, exclusions, overview, baselines, failures = [], [], [], [], [], [], []
    models = sorted({row["model"] for row in rows})
    for mode in MODES:
        measured = calculate_metrics(rows, mode, decisions)
        baselines.extend(measured["baseline"])
        failures.extend(measured["failures"])
        for policy in POLICIES:
            pairs, dropped = filter_pairs(measured["pairs"], policy, flagged, defective)
            exclusions.extend(dropped)
            estimates.extend(estimate_tables(pairs, models, mode, policy, resamples, seed))
            tested, cells = comparison_tables(pairs, mode, policy, resamples, permutations, seed)
            comparisons.extend(tested)
            common.extend(cells)
            overview.append({"analysis": mode, "benchmark_policy": policy, "n_valid": len(pairs),
                             "n_core": sum(row["corruption"] in CORE for row in pairs),
                             "n_control": sum(row["corruption"] == "nonsequitur" for row in pairs),
                             "n_core_questions": len({(row["task"], row["id"]) for row in pairs if row["corruption"] in CORE}),
                             "n_additionally_excluded": len(dropped)})
    if any(sha256(root / path) != value for path, value in inputs.items()):
        raise RuntimeError("Inputs changed during analysis")
    with tempfile.TemporaryDirectory(prefix=".review-v2-", dir=root / "results", ignore_cleanup_errors=True) as temp:
        stage = Path(temp)
        for filename, records in (("clustered_estimates.csv", estimates), ("paired_comparisons.csv", comparisons),
                                  ("paired_cells.csv", common), ("validity_exclusions.csv", exclusions),
                                  ("analysis_populations.csv", overview), ("baseline_accuracy.csv", baselines),
                                  ("extraction_failures.csv", failures), ("corruption_audit.csv", corruption_rows)):
            write_csv(stage / filename, records)
        (stage / "CORRECTED_ANALYSIS.md").write_text(_report(overview, comparisons, phase2, resamples, permutations, seed))
        if figures:
            from src.analysis.reviewed_figures import render_figures
            render_figures(stage)
        import numpy
        manifest = {"version": "review_v2", "generated_utc": datetime.now(timezone.utc).isoformat(),
                    "status": "corrected_methods_with_retrospective_sensitivity_analyses_pending_independent_adjudication",
                    "bootstrap_replicates": resamples, "permutation_draws": permutations, "seed": seed,
                    "ci": "question_cluster_bootstrap_stratified_by_task_percentile_95",
                    "test": "two_sided_question_label_swap; exact_integer_DP; noninteger_exact_le_16_else_MC_plus_one",
                    "multiple_testing": "Holm_family_28_per_extraction_mode_and_benchmark_policy",
                    "estimand": "eligible_cell_mean; supplemental_equal_task_mean",
                    "benchmark_policies": list(POLICIES), "excluded_original_ids_in_sensitivity": sorted(defective),
                    "flagged_corruption_cells_in_sensitivity": len(flagged),
                    "model_calls": 0, "benchmark_modified": False, "independent_human_validation": False,
                    "input_sha256": inputs, "numpy_version": numpy.__version__,
                    "output_sha256": {str(path.relative_to(stage)): sha256(path) for path in sorted(stage.rglob("*")) if path.is_file()}}
        (stage / "analysis_manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
        if not output.exists():
            stage.rename(output)
        else:
            for path in sorted(stage.rglob("*")):
                if path.is_file():
                    destination = output / path.relative_to(stage)
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    path.replace(destination)
    return {"output": str(output), "corruption_flags": len(flagged), "statistic_rows": len(estimates),
            "paired_tests": len(comparisons), "model_calls": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="results/review_v2")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--bootstrap", type=int, default=5000)
    parser.add_argument("--permutations", type=int, default=20000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--no-figures", action="store_true")
    args = parser.parse_args()
    print(json.dumps(run(Path.cwd(), Path.cwd() / args.output, args.overwrite, args.bootstrap, args.permutations, args.seed, not args.no_figures), indent=2))


if __name__ == "__main__":
    main()
