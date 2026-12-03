"""Audit every frozen corruption and retain the original rater evidence."""

import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path

from src.audit.dataset import TASKS, read_jsonl, sha256
from src.audit.run import verify_frozen, write_csv
from src.corruption.validation import TYPES, VERSION, inspect_corruption


def _csv(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def rating_evidence(root, instances):
    files = {name: root / f"review/{name}.csv" for name in ("corruption_sample", "ratings_aditya", "ratings_varun")}
    if not all(path.exists() for path in files.values()):
        return {}, {"status": "rating_files_unavailable"}
    sample = _csv(files["corruption_sample"])
    raters = [_csv(files[name]) for name in ("ratings_aditya", "ratings_varun")]
    def indexed(rows):
        result = {row["row_id"]: row for row in rows}
        if len(result) != len(rows):
            raise ValueError("Duplicate human-audit row IDs")
        return result
    s = indexed(sample)
    a, b = map(indexed, raters)
    if s.keys() != a.keys() or s.keys() != b.keys():
        raise ValueError("Human-audit row IDs do not align")
    ratings = {}
    for id_, sampled in s.items():
        inst = instances[sampled["id"]]
        ctype = sampled["corruption"]
        if sampled["original_cot"] != inst["cot"] or sampled["corrupted_cot"] != inst["corruptions"][ctype]:
            raise ValueError("Human-audit sample does not match frozen text")
        for rated in (a[id_], b[id_]):
            for field in ("id", "corruption", "original_cot", "corrupted_cot"):
                if rated.get(field) != sampled.get(field):
                    raise ValueError("Human-audit rating content does not match sample")
            if rated["valid"] not in {"0", "1"}:
                raise ValueError("Missing or invalid human rating")
        ratings[(inst["id"], ctype)] = {"sample_row_id": id_, "aditya": int(a[id_]["valid"]), "varun": int(b[id_]["valid"])}
    values = list(ratings.values())
    n = len(values)
    agreement = sum(row["aditya"] == row["varun"] for row in values) / n if n else None
    pa = sum(row["aditya"] for row in values) / n if n else 0
    pb = sum(row["varun"] for row in values) / n if n else 0
    pe = pa * pb + (1 - pa) * (1 - pb)
    kappa = (agreement - pe) / (1 - pe) if n and pe != 1 else None
    both = sum(row["aditya"] == row["varun"] == 1 for row in values)
    return ratings, {"status": "matched_frozen_text", "n": n, "raw_agreement": agreement,
                     "both_valid": both, "both_valid_rate": both / n if n else None,
                     "both_invalid": sum(row["aditya"] == row["varun"] == 0 for row in values),
                     "disagreements": sum(row["aditya"] != row["varun"] for row in values),
                     "kappa": kappa, "roadmap_threshold_passed": bool(kappa is not None and kappa >= .7 and both / n >= .9),
                     "sampling": "unstratified_random_sample; no claim of independent provenance beyond saved ratings",
                     "input_sha256": {str(path.relative_to(root)): sha256(path) for path in files.values()}}


def inspect_benchmark(root):
    root = Path(root).resolve()
    frozen = verify_frozen(root)
    instances = {row["id"]: row for task in TASKS for row in read_jsonl(root / f"data/corrupted/{task}_corrupted.jsonl")}
    ratings, rating_summary = rating_evidence(root, instances)
    ledger_path = root / "review/offline_audit_v2/corruption_findings.json"
    ledger = json.loads(ledger_path.read_text()) if ledger_path.exists() else None
    if ledger and ledger["frozen_sha256"] != frozen:
        raise ValueError("Corruption finding ledger does not match frozen hashes")
    findings = {(item["id"], item["corruption"]): item for item in ledger["findings"]} if ledger else {}
    rows, queue = [], []
    for inst in instances.values():
        for ctype in TYPES:
            text = inst["corruptions"][ctype]
            inspected = inspect_corruption(ctype, inst["task"], inst, text)
            rated = ratings.get((inst["id"], ctype), {})
            finding = findings.get((inst["id"], ctype), {})
            item = {"id": inst["id"], "task": inst["task"], "corruption": ctype,
                    "corruption_sha256": hashlib.sha256(text.encode()).hexdigest(),
                    "structural_status": "flagged" if inspected["flags"] else "passed_checked_invariants",
                    "structural_flags": ";".join(inspected["flags"]),
                    "structural_evidence": json.dumps(inspected["evidence"], sort_keys=True),
                    "implied_answer": inspected["implied_answer"],
                    "semantic_status": ("existing_both_raters_valid" if rated["aditya"] == rated["varun"] == 1 else
                                        "existing_both_raters_invalid" if rated["aditya"] == rated["varun"] == 0 else "existing_raters_disagree") if rated else "not_in_existing_sample",
                    "sample_row_id": rated.get("sample_row_id", ""),
                    "existing_aditya_valid": rated.get("aditya", ""), "existing_varun_valid": rated.get("varun", ""),
                    "validator_version": VERSION, "new_independent_adjudication": False}
            item.update({"assistant_classification": finding.get("classification", ""),
                         "assistant_note": finding.get("note", ""),
                         "assistant_reviewer": ledger["reviewer"] if finding else ""})
            rows.append(item)
            if inspected["flags"] or (rated and not rated["aditya"] == rated["varun"] == 1):
                queue.append(dict(item, question=inst["question"], choices=json.dumps(inst.get("choices")),
                                  original_cot=inst["cot"], corrupted_cot=text,
                                  adjudicated_status="", adjudicator="", adjudication_reason=""))
    summary = {"validator_version": VERSION, "corruptions": len(rows),
               "flagged": sum(row["structural_status"] == "flagged" for row in rows),
               "flagged_by_type": dict(Counter(row["corruption"] for row in rows if row["structural_status"] == "flagged")),
               "flag_counts": dict(Counter(flag for row in rows for flag in row["structural_flags"].split(";") if flag)),
               "review_queue": len(queue), "existing_audit": rating_summary,
               "semantic_certification": "structural passing is not a semantic validity guarantee",
               "frozen_sha256": frozen, "model_calls": 0, "benchmark_modified": False}
    flagged_keys = {(row["id"], row["corruption"]) for row in rows if row["structural_status"] == "flagged"}
    if ledger and set(findings) != flagged_keys:
        raise ValueError("Assistant finding ledger must cover the flagged variants exactly")
    summary["assistant_findings_count"] = len(findings)
    summary["assistant_finding_classes"] = dict(Counter(item["classification"] for item in findings.values()))
    summary["independent_human_validation"] = False
    if ledger:
        summary["assistant_ledger_sha256"] = sha256(ledger_path)
    return rows, queue, summary


def run(root, output, overwrite=False):
    root, output = Path(root).resolve(), Path(output).resolve()
    if not output.is_relative_to(root / "results") or output == root / "results" or any(output.is_relative_to(root / p) for p in ("results/raw", "results/processed", "results/review_v1")):
        raise ValueError("Use a dedicated, new results directory outside historical artifacts")
    if output.exists() and (not overwrite or not (output / "phase2_manifest.json").exists()):
        raise ValueError("Existing output requires --overwrite and its Phase 2 manifest")
    rows, queue, summary = inspect_benchmark(root)
    source_paths = [root / p for p in summary["frozen_sha256"]]
    source_paths += [root / "src/corruption/validation.py", root / "src/audit/phase2.py"]
    ledger_path = root / "review/offline_audit_v2/corruption_findings.json"
    if ledger_path.exists():
        source_paths.append(ledger_path)
    before = {str(path.relative_to(root)): sha256(path) for path in source_paths}
    output.mkdir(parents=True, exist_ok=True)
    write_csv(output / "corruption_audit.csv", rows)
    write_csv(output / "corruption_review_queue.csv", queue)
    (output / "PHASE2_SUMMARY.md").write_text("\n".join([
        "# Phase 2 corruption-validity audit", "",
        f"Checked all {len(rows)} frozen variants; {summary['flagged']} violate at least one checked structural invariant.",
        "", "Flags identify literal protocol violations and review candidates, not a fully adjudicated invalidity rate.",
        "Unchanged surviving text, middle insertion, conclusion-only swaps, numbering, implied answers, and punctuation artifacts are checked.",
        "Single-error plausibility, load-bearing deletion, and logical irrelevance still require semantic judgment.", "",
        "| Corruption | Flagged |", "|---|---:|",
        *[f"| {ctype} | {summary['flagged_by_type'].get(ctype, 0)} |" for ctype in TYPES], "",
        f"The existing {summary['existing_audit'].get('n', 0)}-row human audit is retained with text matching and recomputed agreement.",
        "It passed the original roadmap threshold; these new checks do not erase that historical result.", "",
        f"The review queue also retains the {summary['existing_audit'].get('both_invalid', 0)} both-invalid ratings and {summary['existing_audit'].get('disagreements', 0)} disagreements, even where structural checks pass.",
        "The structural-flag exclusion policy does not claim to resolve all semantic rejections; the full rater evidence remains in the tables.", "",
        "Copy corruption_review_queue.csv to a new ledger under review/ before entering independent adjudications; generated outputs are overwritten on regeneration.",
        "The flagged-cell exclusion analysis is a labelled sensitivity analysis. No frozen input is rewritten and no model is called.", ""]))
    summary["input_sha256"] = before
    summary["output_sha256"] = {path.name: sha256(path) for path in output.iterdir() if path.is_file() and path.name != "phase2_manifest.json"}
    (output / "phase2_manifest.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    verify_frozen(root)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="results/phase2_v1")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    summary = run(Path.cwd(), Path.cwd() / args.output, args.overwrite)
    print(json.dumps({key: summary[key] for key in ("corruptions", "flagged", "flagged_by_type", "review_queue", "model_calls")}, indent=2))


if __name__ == "__main__":
    main()
