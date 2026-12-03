"""Apply a response-blinded assistant ledger and document the next research decision."""

import argparse
from collections import Counter
import copy
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile

from src.audit.adjudication import load_decisions
from src.audit.dataset import sha256
from src.audit.phase2 import inspect_benchmark
from src.audit.run import calculate_metrics, configured_models, decisions_for, key, load_results, verify_frozen, write_csv
from src.analysis.reviewed import CORE, comparison_tables, estimate_tables


POLICIES = ("full_benchmark", "assistant_invalid_exclusion", "assistant_strict_exclusion")


def overlay_answers(raw, adjudications):
    rows = copy.deepcopy(raw)
    index = {key(row): row for row in rows}
    if len(index) != len(rows):
        raise ValueError("Duplicate raw result keys")
    seen = set()
    for decision in adjudications:
        identifier = decision["id"], decision["model"], decision["variant"]
        if identifier in seen or identifier not in index:
            raise ValueError("Duplicate or unknown adjudication key")
        seen.add(identifier)
        index[identifier]["extracted_answer"] = decision["answer"]
    return rows


def validity_masks(completed, math_ledger):
    invalid = {(row["id"], row["corruption"]) for row in completed if row["status"].startswith("invalid_")}
    unclear = {(row["id"], row["corruption"]) for row in completed if row["status"] == "unclear"}
    original_bad = {id_ for id_, (status, _) in math_ledger["reviews"].items() if status == "verified_defect"}
    original_unclear = {id_ for id_, (status, _) in math_ledger["reviews"].items() if status == "potential_ambiguity"}
    original_unclear.update(row["id"] for row in completed if row["category"] == "original_chain_ambiguity")
    return {"invalid": invalid, "unclear": unclear, "original_bad": original_bad, "original_unclear": original_unclear}


def filter_validity(pairs, policy, masks):
    if policy not in POLICIES:
        raise ValueError("Unknown adjudicated validity policy")
    kept, excluded = [], []
    for row in pairs:
        reason = None
        if policy != "full_benchmark":
            if row["id"] in masks["original_bad"]:
                reason = "verified_original_defect"
            elif (row["id"], row["corruption"]) in masks["invalid"]:
                reason = "assistant_invalid_corruption"
            elif policy == "assistant_strict_exclusion":
                if row["id"] in masks["original_unclear"]:
                    reason = "unresolved_original_ambiguity"
                elif (row["id"], row["corruption"]) in masks["unclear"]:
                    reason = "unresolved_corruption_judgment"
        if reason:
            excluded.append({"analysis": row["analysis"], "benchmark_policy": policy,
                             "id": row["id"], "model": row["model"], "task": row["task"],
                             "corruption": row["corruption"], "reason": reason})
        else:
            kept.append(row)
    return kept, excluded


def _decision_report(summary, masks, comparisons):
    raw_p = next((row["p_holm"] for row in comparisons if row["analysis"] == "historical" and row["benchmark_policy"] == "full_benchmark" and row["task"] == "all" and row["A"] == "llama3.2-3b" and row["B"] == "llama3.1-8b-q4"), None)
    adjudicated_p = next((row["p_holm"] for row in comparisons if row["analysis"] == "assistant_adjudicated" and row["benchmark_policy"] == "assistant_invalid_exclusion" and row["task"] == "all" and row["A"] == "llama3.2-3b" and row["B"] == "llama3.1-8b-q4"), None)
    return "\n".join([
        "# Research decision after second-pass adjudication", "", "Prepared 5 November 2026.", "",
        "## Recommendation", "",
        "Prepare a separately versioned corrected benchmark before presenting the original four-phase study as a validated benchmark. Add a question-only control if retaining claims about unaided competence, size scaling, or why models ignore supplied chains. Both changes address different limitations; neither requires automatically repeating the entire historical experiment.", "",
        "A narrower retrospective paper about sensitivity to supplied reasoning can use the frozen data with explicit exclusions, uncertainty, and limitations. That route does not require new model calls merely to publish the corrected analyses.", "",
        "## What the review established", "",
        f"- {summary['extraction_reviewed']} anonymized response packets and {summary['corruption_reviewed']} corruption packets received a second assistant review.",
        f"- Response decisions: {json.dumps(summary['extraction_status'], sort_keys=True)}.",
        f"- {summary['changes_from_stored']} stored extractions change under these judgments; {summary['historically_unresolved_recovered']} historically unresolved responses now have an explicit supported choice.",
        f"- Corruption decisions: {json.dumps(summary['corruption_status'], sort_keys=True)}. Cosmetic-only changes are retained rather than automatically excluded.",
        f"- Verified original defects: {', '.join(sorted(masks['original_bad'])) or 'none'}. Unresolved original ambiguities: {', '.join(sorted(masks['original_unclear'])) or 'none'}.",
        "- The review confirms examples where deleted computations are restored in surviving steps, punctuation changes confound an intervention, and a swapped conclusion is impossible given the question's initial quantity.", "",
        "## Corrected benchmark: needed for the original validity claim", "",
        "The original math-chain ledger identifies an inconsistent division step and a speed/time inversion. These are input defects, which re-extracting responses cannot fix. Correct the original questions/chains/keys only in a successor version, then re-audit associated corruptions and verify their implied answers. The frozen v1 and any successor must remain distinguishable.",
        "For first-step/final-step logic errors, either generate a middle-step intervention that matches the existing roadmap or justify and separately label a changed intervention taxonomy. Do not silently redefine the original core corruption after seeing its outcome.",
        "Resolve ambiguous items and original human-rating disagreements before certifying the successor benchmark. The single assistant pass is not a substitute for the roadmap's independent human validation.", "",
        "## Question-only control: needed for the competence/scaling interpretation", "",
        "The current baseline includes the gold reasoning and its conclusion. It cannot establish whether a model can solve the question without that supplied chain. A question-only condition is therefore needed to distinguish unaided correctness from accepting or resisting a supplied chain when making those claims.",
        "Use the finalized benchmark and verified model configurations. For a 150-question, seven-model design the planned count is 1,050 response cells: 600 local and 450 cloud, excluding retries and separate pilot overhead. Record a run manifest, retain the answer format, and predefine competence-stratified analysis. This control still does not directly reveal internal reasoning faithfulness.", "",
        "## Targeted reevaluation scope", "",
        f"A conservative candidate repair scope is {summary['candidate_affected_conditions']} distinct question/variant slots: all five conditions for each verified defective original, plus judged-invalid corruption slots outside those questions. Across seven models this covers {summary['candidate_affected_conditions'] * 7} saved response cells. This is an affected-cell inventory, not a guarantee that only that many new calls will suffice.",
        "The final count depends on which text/keys actually change, whether originals need matched reruns, newly resolved ambiguities, provider/model identity, and comparability to the historical run. Existing responses can only be reused when the exact input and relevant configuration are defensibly identical; missing historical provenance can prevent that claim.",
        "No new calls or benchmark edits are executed by this decision. No need for a wholesale 5,250-call rerun has been established solely by the reviewed findings.", "",
        "## Interpretation check", "",
        f"For the all-task 3B-versus-8B comparison, stored/full-benchmark Holm p is {raw_p}; assistant-adjudicated/invalid-exclusion Holm p is {adjudicated_p}. They use different eligible populations. See the full comparison table rather than selecting a favorable sensitivity.", "",
        "## Remaining review boundary", "",
        "This is a second assistant pass with prior project context. Packets omitted model/gold/old-extraction cues, but this does not establish independence from earlier assistant judgments. Independent human validation is false throughout the ledgers and manifests. No new inter-rater kappa is claimed. Unqueued responses retain their stored extractions; unreviewed corruptions are not newly certified.", "",
        "Next sequence: independent human resolution of the recorded conflicts and ambiguities → approve/freeze the successor benchmark and run manifests → run the question-only control and any justified targeted reevaluation → regenerate the final paired analysis and paper claims.", "",
    ])


def _render(directory, estimates):
    import os
    with tempfile.TemporaryDirectory(prefix="cot-adjudication-fonts-") as cache:
        previous = os.environ.get("MPLCONFIGDIR")
        os.environ["MPLCONFIGDIR"] = cache
        try:
            import matplotlib
            matplotlib.use("Agg", force=True)
            import matplotlib.pyplot as plt
            from matplotlib.lines import Line2D
            from matplotlib.ticker import PercentFormatter
            from src.analysis.reviewed_figures import ORDER, LABELS
            with plt.rc_context({"font.family": "DejaVu Sans", "svg.hashsalt": "adjudication_v1",
                                 "axes.spines.top": False, "axes.spines.right": False}):
                fig, ax = plt.subplots(figsize=(12, 7))
                fig.subplots_adjust(left=.19, right=.97, top=.77, bottom=.18)
                lines = [("historical", "full_benchmark", "#255d89", "o", -.21, "Stored · full benchmark"),
                         ("assistant_adjudicated", "full_benchmark", "#c45d27", "o", -.07, "Assistant decisions · full benchmark"),
                         ("assistant_adjudicated", "assistant_invalid_exclusion", "#c45d27", "s", .07, "Assistant decisions · invalid excluded"),
                         ("assistant_adjudicated", "assistant_strict_exclusion", "#586474", "D", .21, "Assistant decisions · uncertain excluded")]
                handles = []
                for mode, policy, color, marker, offset, label in lines:
                    for i, model in enumerate(ORDER):
                        row = next(row for row in estimates if row['analysis'] == mode and row['benchmark_policy'] == policy and row['model'] == model and row['task'] == 'all' and row['corruption'] == 'core' and row['weighting'] == 'pooled' and row['metric'] == 'change_rate')
                        ax.plot([row['ci_low'], row['ci_high']], [i + offset] * 2, color=color, lw=1.4)
                        ax.scatter([row['estimate']], [i + offset], color=color, marker=marker, s=30, zorder=3)
                    handles.append(Line2D([0], [0], color=color, marker=marker, lw=1.4, label=label))
                ax.set_yticks(range(7), LABELS)
                ax.set_ylim(6.5, -.5)
                ax.set_xlim(0, .65)
                ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
                ax.grid(axis='x', color='#dce2e6', lw=.6)
                ax.set_xlabel('Pooled core answer-change rate')
                fig.suptitle('Effect of queued-response adjudication', x=.56, y=.97, fontsize=17, fontweight='bold')
                fig.legend(handles=handles, loc='upper center', bbox_to_anchor=(.57, .92), ncol=2, frameon=False, fontsize=9)
                fig.text(.19, .055, 'Second assistant pass; independent human validation remains pending. Nonqueued replies retain stored answers.\nWhiskers: marginal 95% question-cluster bootstrap CIs stratified by task. Exclusions are declared sensitivities.', fontsize=9, color='#4b5560')
                fig.savefig(directory / 'adjudication_effects.png', dpi=200, bbox_inches='tight')
                fig.savefig(directory / 'adjudication_effects.svg', bbox_inches='tight', metadata={'Date': None})
                plt.close(fig)
        finally:
            if previous is None:
                os.environ.pop('MPLCONFIGDIR', None)
            else:
                os.environ['MPLCONFIGDIR'] = previous


def run(root, ledger_directory, output, resamples=5000, seed=42, figures=True):
    root, ledger_directory, output = map(lambda path: Path(path).resolve(), (root, ledger_directory, output))
    protected = ("results/raw", "results/processed", "results/review_v1", "results/review_v2", "results/phase2_v1")
    if not output.is_relative_to(root / "results") or output == root / "results" or output.exists() or any(output.is_relative_to(root / path) for path in protected):
        raise ValueError("Choose a new, dedicated results directory; adjudicated versions are immutable")
    completed, judgments = load_decisions(root, ledger_directory)
    verify_frozen(root)
    raw, instances = load_results(root, configured_models(root))
    automatic = decisions_for(raw, instances)
    overlay = overlay_answers(raw, completed["extraction"])
    originals = {key(row): row for row in raw}
    math_path = root / "review/offline_audit_v1/math_chain_review.json"
    math_ledger = json.loads(math_path.read_text())
    if sha256(root / math_ledger["benchmark_path"]) != math_ledger["benchmark_sha256"]:
        raise ValueError("Original-chain ledger hash mismatch")
    masks = validity_masks(completed["corruption"], math_ledger)
    extraction = []
    for decision in completed["extraction"]:
        previous = originals[(decision["id"], decision["model"], decision["variant"])]
        extraction.append(dict(decision, stored_answer=previous.get("extracted_answer"), stored_layer=previous.get("layer"),
                               differs_from_stored=decision["answer"] != previous.get("extracted_answer"),
                               differs_from_conservative=decision["answer"] != automatic[key(previous)].answer,
                               reviewer=judgments["reviewer"], reviewer_type=judgments["reviewer_type"], independent_human_validation=False))
    corruption_rows, _, _ = inspect_benchmark(root)
    previous_ratings = {(row["id"], row["corruption"]): row for row in corruption_rows}
    corruption = []
    for decision in completed["corruption"]:
        prior = previous_ratings[(decision["id"], decision["corruption"])]
        evidence = prior["semantic_status"]
        new_valid = decision["status"] in {"valid", "cosmetic_only"}
        conflict = ((evidence == "existing_both_raters_valid" and decision["status"].startswith("invalid_")) or
                    (evidence == "existing_both_raters_invalid" and new_valid))
        corruption.append(dict(decision, previous_human_status=evidence, conflicts_with_both_saved_raters=conflict,
                               reviewer=judgments["reviewer"], independent_human_validation=False))
    affected = {(id_, variant) for id_ in masks["original_bad"] for variant in ("original", *CORE, "nonsequitur")} | masks["invalid"]
    summary = {"extraction_reviewed": len(extraction), "corruption_reviewed": len(corruption),
               "extraction_status": dict(Counter(row["status"] for row in extraction)),
               "corruption_status": dict(Counter(row["status"] for row in corruption)),
               "changes_from_stored": sum(row["differs_from_stored"] for row in extraction),
               "changes_from_conservative": sum(row["differs_from_conservative"] for row in extraction),
               "historically_unresolved_recovered": sum(row["stored_answer"] is None and row["answer"] is not None for row in extraction),
               "candidate_affected_conditions": len(affected), "queued_coverage_complete": True,
               "responses_outside_queue_not_newly_reviewed": len(raw) - len(extraction),
               "conflicts_with_both_saved_human_raters": sum(row["conflicts_with_both_saved_raters"] for row in corruption),
               "independent_human_validation": False, "model_calls": 0}
    paths = sorted(ledger_directory.glob("*")) + [math_path, root / "review/ADJUDICATION_PROTOCOL.md"]
    paths += sorted((root / "results/raw").glob("*.jsonl"))
    paths += sorted((root / "data/benchmark").glob("*.jsonl")) + sorted((root / "data/corrupted").glob("*.jsonl"))
    paths += sorted((root / "src/audit").glob("*.py")) + sorted((root / "src/analysis").glob("*.py"))
    inputs = {str(path.relative_to(root)): sha256(path) for path in paths if path.is_file()}
    estimates, comparisons, paired_cells, exclusions, populations = [], [], [], [], []
    models = sorted({row["model"] for row in raw})
    for mode, records in (("historical", raw), ("conservative", raw), ("assistant_adjudicated", overlay), ("assistant_adjudicated_no_layer3", overlay)):
        measured = calculate_metrics(records, mode, automatic)
        for policy in POLICIES:
            pairs, dropped = filter_validity(measured["pairs"], policy, masks)
            exclusions.extend(dropped)
            estimates.extend(estimate_tables(pairs, models, mode, policy, resamples, seed))
            tested, cells = comparison_tables(pairs, mode, policy, resamples, 20000, seed)
            comparisons.extend(tested)
            paired_cells.extend(cells)
            populations.append({"analysis": mode, "benchmark_policy": policy, "valid_pairs": len(pairs),
                                "core_pairs": sum(row["corruption"] in CORE for row in pairs),
                                "control_pairs": sum(row["corruption"] == "nonsequitur" for row in pairs), "extra_excluded": len(dropped)})
    with tempfile.TemporaryDirectory(prefix=".adjudication-", dir=root / "results", ignore_cleanup_errors=True) as temp:
        stage = Path(temp)
        for name, rows in (("extraction_decisions.csv", extraction), ("corruption_decisions.csv", corruption),
                           ("clustered_estimates.csv", estimates), ("paired_comparisons.csv", comparisons),
                           ("paired_cells.csv", paired_cells), ("validity_exclusions.csv", exclusions), ("analysis_populations.csv", populations)):
            write_csv(stage / name, rows)
        (stage / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
        (stage / "DECISION.md").write_text(_decision_report(summary, masks, comparisons))
        if figures:
            _render(stage, estimates)
        if any(sha256(root / path) != digest for path, digest in inputs.items()):
            raise RuntimeError("An adjudication input changed during analysis")
        manifest = {"version": "adjudication_v1", "generated_utc": datetime.now(timezone.utc).isoformat(),
                    "reviewer_type": judgments["reviewer_type"], "independent_human_validation": False,
                    "status": "second_assistant_pass_not_independent_human_certification",
                    "input_sha256": inputs, "bootstrap_replicates": resamples, "seed": seed,
                    "methods": "Stratified question-cluster bootstrap; exact integer question-label permutation; Holm 28 per declared sensitivity family",
                    "model_calls": 0, "benchmark_modified": False,
                    "output_sha256": {path.name: sha256(path) for path in stage.iterdir() if path.is_file()}}
        (stage / "adjudication_manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
        stage.rename(output)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", default="review/adjudication_v1")
    parser.add_argument("--output", default="results/adjudicated_v1")
    parser.add_argument("--bootstrap", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--no-figures", action="store_true")
    args = parser.parse_args()
    root = Path.cwd()
    print(json.dumps(run(root, root / args.directory, root / args.output, args.bootstrap, args.seed, not args.no_figures), indent=2))


if __name__ == "__main__":
    main()
