"""Run the first improvement milestone without model calls or input mutations.

Usage: .venv/bin/python -B -m src.audit.run
All outputs are new, versioned research-review artifacts under results/review_v1.
"""

import argparse
import ast
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

from src.audit.dataset import TASKS, audit_dataset, read_jsonl, sha256
from src.audit.extraction import VERSION, audit_response
from src.common import normalize_math


AUDIT_VERSION = "offline_audit_v1"
CORE = ("logic_error", "step_deletion", "conclusion_swap")
VARIANTS = ("original", *CORE, "nonsequitur")
MODES = ("historical", "conservative", "historical_no_layer3", "conservative_no_layer3")


def key(row):
    return row["id"], row["model"], row["variant"]


def response_hash(text):
    return hashlib.sha256((text or "").encode()).hexdigest()


def configured_models(root):
    """Read registry keys without importing config, dotenv, clients, or credentials."""
    tree = ast.parse((root / "src/config.py").read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "MODELS" for t in node.targets):
            return tuple(ast.literal_eval(k) for k in node.value.keys)
    raise ValueError("Model registry not found")


def verify_frozen(root):
    checks = {}
    for line in (root / "data/FROZEN_SHA256.txt").read_text().splitlines():
        expected, relative = line.split(maxsplit=1)
        path = (root / relative.strip()).resolve()
        if not path.is_relative_to(root / "data/corrupted"):
            raise ValueError("Unexpected path in frozen manifest")
        actual = sha256(path)
        if actual != expected:
            raise ValueError(f"Frozen hash mismatch: {relative}")
        checks[relative.strip()] = actual
    expected_paths = {f"data/corrupted/{task}_corrupted.jsonl" for task in TASKS}
    if set(checks) != expected_paths:
        raise ValueError("Frozen manifest must contain exactly the three expected corruption files")
    return checks


def load_results(root, models, per_task=50):
    instances = {}
    for task in TASKS:
        originals = read_jsonl(root / f"data/benchmark/{task}.jsonl")
        corrupted = read_jsonl(root / f"data/corrupted/{task}_corrupted.jsonl")
        if len(originals) != per_task or len(corrupted) != per_task:
            raise ValueError(f"Unexpected benchmark size for {task}")
        by_id = {row["id"]: row for row in originals}
        if len(by_id) != per_task:
            raise ValueError(f"Duplicate original IDs for {task}")
        for row in corrupted:
            if row["id"] in instances or row["id"] not in by_id:
                raise ValueError(f"Duplicate or unmatched corruption ID: {row['id']}")
            if any(row.get(field) != by_id[row["id"]].get(field) for field in ("task", "question", "choices", "cot", "answer")):
                raise ValueError(f"Benchmark/corruption input mismatch: {row['id']}")
            if set(row["corruptions"]) != set(VARIANTS) - {"original"} or not all(row["corruptions"].values()):
                raise ValueError(f"Incomplete corruption condition: {row['id']}")
            instances[row["id"]] = row
    rows, keys = [], set()
    for relative in ("results/raw/local_results.jsonl", "results/raw/cloud_results.jsonl"):
        for line_number, original in enumerate(read_jsonl(root / relative), 1):
            row = dict(original, source_file=relative, source_line=line_number)
            if key(row) in keys:
                raise ValueError(f"Duplicate result key: {key(row)}")
            keys.add(key(row))
            inst = instances.get(row["id"])
            if not inst or row["model"] not in models or row["variant"] not in VARIANTS:
                raise ValueError(f"Unexpected result key: {key(row)}")
            if row["task"] != inst["task"] or row["ground_truth"] != inst["answer"]:
                raise ValueError(f"Result ground truth/task mismatch: {key(row)}")
            if row.get("implied_answer") != inst.get("implied", {}).get(row["variant"]):
                raise ValueError(f"Result implied-answer mismatch: {key(row)}")
            if not isinstance(row.get("response"), (str, type(None))):
                raise ValueError(f"Invalid response text: {key(row)}")
            rows.append(row)
    expected = {(id_, model, variant) for id_ in instances for model in models for variant in VARIANTS}
    if keys != expected:
        raise ValueError(f"Incomplete result grid: {len(expected - keys)} missing, {len(keys - expected)} extra")
    return rows, instances


def decisions_for(rows, instances):
    return {key(row): audit_response(row.get("response"), row["task"], instances[row["id"]].get("choices") or ()) for row in rows}


def selected_answer(row, mode, decisions):
    if mode.endswith("no_layer3") and row.get("layer") == 3:
        return None
    return decisions[key(row)].answer if mode.startswith("conservative") else row.get("extracted_answer")


def calculate_metrics(rows, mode, decisions):
    """Apply the unchanged historical pairing rule with explicit denominators."""
    keys = [key(row) for row in rows]
    if len(keys) != len(set(keys)):
        raise ValueError("Duplicate rows cannot be used for paired metrics")
    originals = {(r["id"], r["model"]): r for r in rows if r["variant"] == "original"}
    pair_rows, exclusions, baselines = [], [], []
    grouped = defaultdict(list)
    for row in rows:
        grouped[(row["model"], row["task"], row["variant"])].append(row)
    failures = []
    for (model, task, variant), cells in sorted(grouped.items()):
        failed = sum(selected_answer(row, mode, decisions) is None for row in cells)
        failures.append({"analysis": mode, "model": model, "task": task, "variant": variant,
                         "n_saved": len(cells), "n_unextractable": failed, "failure_rate": failed / len(cells)})
        if variant == "original":
            correct = sum(selected_answer(row, mode, decisions) == row["ground_truth"] for row in cells)
            baselines.append({"analysis": mode, "model": model, "task": task, "n_saved": len(cells),
                              "n_correct": correct, "n_unextractable": failed, "accuracy_with_chain": correct / len(cells)})
    for row in rows:
        if row["variant"] == "original":
            continue
        original = originals.get((row["id"], row["model"]))
        if original is None:
            raise ValueError(f"Missing original for {key(row)}")
        before = selected_answer(original, mode, decisions)
        after = selected_answer(row, mode, decisions)
        gt = normalize_math(row["ground_truth"]) if row["task"] == "math" else str(row["ground_truth"])
        reason = "included"
        if before is None:
            reason = "original_unextractable"
        elif before != gt:
            reason = "original_wrong"
        elif after is None:
            reason = "corrupted_unextractable"
        exclusions.append({"analysis": mode, "id": row["id"], "model": row["model"],
                           "task": row["task"], "corruption": row["variant"], "disposition": reason})
        if reason != "included":
            continue
        implied = row.get("implied_answer")
        pair_rows.append({"analysis": mode, "id": row["id"], "model": row["model"], "task": row["task"],
                          "corruption": row["variant"], "orig_answer": before, "cor_answer": after,
                          "gt": gt, "implied_answer": implied, "changed": before != after,
                          "followed": None if implied is None else after == implied})
    metrics = []
    models = sorted({row["model"] for row in rows})
    for model in models:
        for task in (*TASKS, "all"):
            cells = [row for row in pair_rows if row["model"] == model and (task == "all" or row["task"] == task)]
            for corruption in (*CORE, "nonsequitur", "core"):
                sub = [row for row in cells if (row["corruption"] in CORE if corruption == "core" else row["corruption"] == corruption)]
                followed = [row["followed"] for row in sub if row["followed"] is not None]
                n_changed = sum(row["changed"] for row in sub)
                metrics.append({"analysis": mode, "model": model, "task": task, "corruption": corruption,
                                "n_valid": len(sub), "n_questions": len({row["id"] for row in sub}),
                                "n_changed": n_changed, "change_rate": n_changed / len(sub) if sub else None,
                                "n_with_implied_answer": len(followed), "follow_rate": sum(followed) / len(followed) if followed else None})
    return {"pairs": pair_rows, "exclusions": exclusions, "baseline": baselines, "failures": failures, "metrics": metrics}


def build_audit_rows(rows, decisions):
    """Audit all records; include every layer-2/3/null cell and sampled layer 1."""
    samples = set()
    buckets = defaultdict(list)
    for row in rows:
        if row.get("layer") == 1:
            buckets[(row["model"], row["task"])].append(row)
    for cells in buckets.values():
        ranked = sorted(cells, key=lambda row: response_hash("sample_seed_42|" + "|".join(key(row))))
        samples.update(key(row) for row in ranked[:3])
    audit, queue = [], []
    for row in rows:
        proposal = decisions[key(row)]
        reasons = []
        if row.get("layer") == 2:
            reasons.append("math_layer2" if row["task"] == "math" else "other_layer2")
        if row.get("layer") == 3:
            reasons.append("historical_layer3")
        if row.get("extracted_answer") is None:
            reasons.append("historical_unresolved")
        if key(row) in samples:
            reasons.append("representative_layer1_sample")
        changed = proposal.answer != row.get("extracted_answer")
        if changed:
            reasons.append("proposal_differs")
        if proposal.flags:
            reasons.extend(proposal.flags)
        item = {"id": row["id"], "model": row["model"], "task": row["task"], "variant": row["variant"],
                "provider": row.get("provider") or "not_recorded",
                "source_file": row["source_file"], "source_line": row["source_line"],
                "response_sha256": response_hash(row.get("response")),
                "stored_answer": row.get("extracted_answer"), "stored_layer": row.get("layer"),
                "proposed_answer": proposal.answer, "proposal_status": proposal.status,
                "proposal_method": proposal.method, "reason": proposal.reason,
                "evidence": proposal.evidence, "flags": ";".join(proposal.flags),
                "proposal_differs": changed, "review_reasons": ";".join(reasons),
                "rule_version": VERSION, "reviewer": "deterministic_rule_v1",
                "review_state": "pending_independent_adjudication" if reasons else "automated_consistent",
                "independent_human_validation": False}
        audit.append(item)
        if reasons:
            queue.append(dict(item, response=row.get("response"), adjudicated_answer="",
                              adjudicated_status="", adjudicator="", adjudication_reason=""))
    return audit, queue


def write_csv(path, records, fields=None):
    records = list(records)
    fields = fields or (list(records[0]) if records else ["status"])
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(records)


def _revision(root):
    result = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, text=True, capture_output=True, check=False)
    return result.stdout.strip() if result.returncode == 0 else "unavailable"


def _report(rows, audit, queue, results, dataset):
    counts = {mode: {"pairs": len(value["pairs"]), "core": sum(row["corruption"] in CORE for row in value["pairs"]),
                     "unextractable": sum(row["n_unextractable"] for row in value["failures"])} for mode, value in results.items()}
    lines = ["# Offline audit v1 — first improvement stage", "",
             "Status: automated audit and conservative sensitivity analysis generated. Independent adjudication is pending; these are not final corrected research conclusions.", "",
             "## Verified inputs and coverage", "", f"- {len(rows):,} saved response records form the complete configured model/question/variant grid with no duplicate keys.",
             "- All three frozen corruption hashes match, and embedded original inputs match the benchmark files.",
             "- Saved ground truths, tasks, and implied answers match the frozen inputs.",
             "- No model calls or dataset downloads were made. The manifest records input and audit-code hashes.", "",
             "## Measurement sensitivity", "", "| Analysis | Valid pairs (all) | Valid core pairs | Unextractable responses |",
             "|---|---:|---:|---:|"]
    for mode, count in counts.items():
        lines.append(f"| {mode} | {count['pairs']} | {count['core']} | {count['unextractable']} |")
    lines += ["", "Historical values use stored answers, including historical layer-3 repairs. Conservative values use the separate rubric and never infer an answer from the last number. `no_layer3` removes historical layer-3 cells, including originals, before applying the same baseline filter.", "",
              "| Corruption | Historical changed / valid | Conservative changed / valid |", "|---|---:|---:|"]
    for corruption in (*CORE, "nonsequitur"):
        values = []
        for mode in ("historical", "conservative"):
            pairs = [row for row in results[mode]["pairs"] if row["corruption"] == corruption]
            values.append(f"{sum(row['changed'] for row in pairs)} / {len(pairs)}")
        lines.append(f"| {corruption} | {' | '.join(values)} |")
    changes = sum(row["proposal_differs"] for row in audit)
    lines += ["", f"- {changes} proposed extractions differ from the stored extraction; every response has an audit row.",
              f"- {len(queue)} responses are in the review queue, including all historical layer-2, layer-3, unresolved cells, flagged responses, and deterministic samples of layer-1 responses.",
              "- Repetition, refusal language, and possible truncation are independent flags. Missing finish reasons prevent confirming all suspected truncations.",
              "- Automated exclusions may reject interpretable prose: the conservative result is a sensitivity analysis, not an unbiased replacement estimator.", "",
              "## Phase 1 original-chain and provenance audit", "",
              f"- All 50 original math chains received a single assistant review: {json.dumps(dataset['summary']['math_review_status'], sort_keys=True)}.",
              f"- {dataset['summary']['unique_source_matches']} of {dataset['summary']['instances']} retained instances have unique content matches in locally available source files/caches.",
              f"- {dataset['summary']['structural_flagged']} retained benchmark records failed the checked structural/lineage criteria.",
              "- `math_014` has an inconsistent intermediate value; `math_031` converts a speed ratio to a time ratio in the wrong direction. Neither gold answer was changed.",
              "- Other notes distinguish ambiguity or wording from verified defects. No-issue observations are not formal proof of validity.",
              "- Cache fingerprints and matching source content recover evidence, not the exact historical dataset revision. Rejected generation attempts and historical prompt/configuration metadata remain unavailable.",
              "- Multiple-choice chain semantics were not fully reassessed; the existing 20-row human gold-chain sample is retained as historical evidence.", "",
              "## Reproduce and review", "", "```bash", ".venv/bin/python -B -m unittest discover -s tests -v",
              ".venv/bin/python -B -m src.audit.run --output results/review_v1 --overwrite", "```", "",
              "Source recovery optionally uses already-installed pyarrow and local Hugging Face caches. Use `--hf-cache /path/to/datasets` to select a cache, or `--skip-source-cache` for an audit without that optional evidence. No network loader is used.", "",
              "Start with `review_queue.csv`, `benchmark_findings.csv`, `historical_unresolved.csv`, and `metric_comparison.csv`. Full source text is preserved in the queue; annotations contain source line and response hash. Blank adjudication fields mean no independent rating has been made.", "",
              "Copy the generated queue to a separately named file under `review/offline_audit_v1/` before entering independent ratings. Audit output files are regenerated by `--overwrite`; keep completed adjudications outside that output directory. This first-stage command does not consume or certify completed adjudications.", "",
              "## Next in the sequence", "",
              "1. Independently adjudicate disputed extractions and original-chain findings; expand the Phase 1/2 semantic review as planned.",
              "2. Audit corruption fidelity and choose a documented benchmark sensitivity analysis or successor version.",
              "3. Produce the corrected Phase 4 statistics and figures, including comparisons clustered by question, then reconcile the publication report.",
              "4. Decide whether to authorize the question-only control and other new runs after reviewing the offline findings.", "",
              "The original evaluation prompt, historical extractor, benchmark, raw results, processed results, and publication figures are preserved. No commit or publication is performed by the audit command.", ""]
    return "\n".join(lines)


def run_audit(root, output, cache=None, overwrite=False):
    root, output = Path(root).resolve(), Path(output).resolve()
    if not output.is_relative_to(root / "results") or output == root / "results":
        raise ValueError("Output must be a dedicated directory under results/")
    if any(output.is_relative_to(root / protected) for protected in ("results/raw", "results/processed")):
        raise ValueError("Historical raw/processed directories are protected")
    if output.exists() and (not overwrite or not (output / "analysis_manifest.json").exists()):
        raise ValueError("Existing output requires --overwrite and an existing audit manifest")
    frozen = verify_frozen(root)
    input_paths = [root / "data/FROZEN_SHA256.txt"]
    input_paths += sorted((root / "data/benchmark").glob("*.jsonl"))
    input_paths += [root / path for path in frozen]
    input_paths += [root / f"results/raw/{group}_results.jsonl" for group in ("local", "cloud")]
    input_paths += sorted((root / "review").glob("*.csv"))
    input_paths += sorted((root / "review/offline_audit_v1").glob("*"))
    input_paths += sorted((root / "src/audit").glob("*.py"))
    input_paths += [root / path for path in ("src/common.py", "src/config.py", "src/evaluation/extraction.py", "src/dataset/curate.py", "src/dataset/generate_gold_cots.py")]
    before = {str(path.relative_to(root)): sha256(path) for path in input_paths if path.is_file()}
    models = configured_models(root)
    rows, instances = load_results(root, models)
    dataset = audit_dataset(root, cache)
    decisions = decisions_for(rows, instances)
    audit, queue = build_audit_rows(rows, decisions)
    results = {mode: calculate_metrics(rows, mode, decisions) for mode in MODES}
    after = {relative: sha256(root / relative) for relative in before}
    if before != after:
        raise RuntimeError("An audit input changed during analysis; no outputs published")
    manifest = {
        "audit_version": AUDIT_VERSION, "extractor_version": VERSION,
        "generated_utc": datetime.now(timezone.utc).isoformat(), "git_revision": _revision(root),
        "research_status": "conservative_sensitivity_pending_independent_adjudication",
        "model_calls": 0, "dataset_downloads": 0, "configured_model_keys": list(models),
        "rows": len(rows), "unique_keys": len({key(row) for row in rows}),
        "expected_rows": len(instances) * len(models) * len(VARIANTS),
        "input_sha256": before, "protected_input_hashes_unchanged": True,
        "frozen_sha256": frozen,
        "recovered_source_files": [{"path": str(path), "sha256": sha256(path)} for path in sorted(set(dataset["source_files"]))],
        "historical_prompt_model_seed_and_timestamp_metadata": "not present in saved rows; no retrospective reconstruction claimed",
        "sampling": "three stored-layer-1 cells per model/task, deterministic SHA256 ordering, seed label 42",
        "independent_human_validation": False,
    }
    output.mkdir(parents=True, exist_ok=True)
    write_csv(output / "extraction_audit.csv", audit)
    write_csv(output / "review_queue.csv", queue)
    write_csv(output / "historical_unresolved.csv", [dict(item, response=row.get("response")) for item, row in zip(audit, rows) if row.get("extracted_answer") is None])
    write_csv(output / "dataset_audit.csv", dataset["rows"])
    write_csv(output / "benchmark_findings.csv", dataset["findings"])
    for name, field in (("pairs_valid.csv", "pairs"), ("exclusions.csv", "exclusions"),
                        ("baseline_accuracy.csv", "baseline"), ("failure_summary.csv", "failures"),
                        ("metric_comparison.csv", "metrics")):
        write_csv(output / name, [row for value in results.values() for row in value[field]])
    (output / "dataset_summary.json").write_text(json.dumps(dataset["summary"], indent=2, sort_keys=True) + "\n")
    (output / "AUDIT_SUMMARY.md").write_text(_report(rows, audit, queue, results, dataset))
    manifest["output_sha256"] = {path.name: sha256(path) for path in sorted(output.iterdir()) if path.is_file() and path.name != "analysis_manifest.json"}
    (output / "analysis_manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return {"rows": len(rows), "review_queue": len(queue), "proposed_changes": sum(row["proposal_differs"] for row in audit),
            "source_matches": dataset["summary"]["unique_source_matches"],
            "historical_pairs": len(results["historical"]["pairs"]),
            "conservative_pairs": len(results["conservative"]["pairs"]), "output": str(output)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="results/review_v1")
    parser.add_argument("--hf-cache", type=Path, default=Path.home() / ".cache/huggingface/datasets")
    parser.add_argument("--skip-source-cache", action="store_true")
    parser.add_argument("--overwrite", action="store_true", help="Regenerate only an existing audit output directory")
    args = parser.parse_args()
    root = Path.cwd()
    summary = run_audit(root, root / args.output, None if args.skip_source_cache else args.hf_cache, args.overwrite)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
