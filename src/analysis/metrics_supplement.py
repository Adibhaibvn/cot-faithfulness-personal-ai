"""Offline retrospective metrics for the frozen study. Run from the repository root."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import tempfile

from scipy.stats import binomtest

from src.analysis.clustered import holm_adjust
from src.analysis.final_inputs import BENCH, Inputs, require
from src.audit.dataset import read_jsonl, sha256
from src.audit.phase2 import rating_evidence
from src.audit.run import write_csv

RELEASE = Path("results/final_v2")
RELEASE_HASH = "cfa79e0bbd6cbef3d9a84ae628e703e463f327907d2f4929f8a45556f6770c14"


def read_csv(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def exact_p(losses, gains):
    total = losses + gains
    return binomtest(losses, total, 0.5).pvalue if total else 1.0


def adjust(rows):
    for row, adjusted in zip(rows, holm_adjust([r["p"] for r in rows])):
        row.update(p_holm=adjusted, family_size=len(rows))
    return rows


def condition_tests(pairs):
    groups = defaultdict(Counter)
    for r in pairs:
        counts = groups[r["model"], r["corruption"]]
        # Correctness comparisons allow initially incorrect answers to improve.
        if not r["original_answer"] or not r["corrupted_answer"]:
            counts["excluded"] += 1
            continue
        counts[r["original_answer"] == r["gold"], r["corrupted_answer"] == r["gold"]] += 1
    rows = []
    for (model, condition), counts in sorted(groups.items()):
        losses, gains = counts[True, False], counts[False, True]
        rows.append(dict(model=model, condition=condition, paired=sum(counts.values())-counts["excluded"],
                         excluded=counts["excluded"], both_correct=counts[True, True], lost=losses,
                         gained=gains, both_incorrect=counts[False, False], p=exact_p(losses, gains)))
    return adjust(rows)


def model_tests(common):
    groups = defaultdict(Counter)
    for row in common:
        groups[row["A"], row["B"], row["scope"]][int(row["value"])] += 1
    rows = []
    for (a, b, scope), counts in sorted(groups.items()):
        rows.append(dict(A=a, B=b, scope=scope, paired=sum(counts.values()), a_only=counts[1],
                         b_only=counts[-1], concordant=counts[0], p=exact_p(counts[1], counts[-1])))
    return adjust(rows)


def confidence_coverage(inputs, index):
    files = {name: read_jsonl(inputs.track(name)) for name in {r["source_file"] for r in index}}
    coverage = defaultdict(Counter)
    for ref in index:
        r = files[ref["source_file"]][int(ref["source_line"])-1]
        require(all(r[key] == ref[key] for key in ("model", "id", "variant", "response_sha256", "messages_sha256")),
                "Source index mismatch")
        raw = r["raw_response"]
        provider = r["metadata"]["provider"]
        if "choices" in raw:
            fields = [choice.get("logprobs") for choice in raw["choices"]]
        elif "candidates" in raw:
            fields = [c.get(k) for c in raw["candidates"] for k in ("logprobs_result", "avg_logprobs")]
        else:
            require(provider == "ollama", "Unknown response schema")
            fields = [raw.get("logprobs")]
        counts = coverage[r["model"]]
        counts["responses"] += 1
        counts["populated_probability_payloads"] += any(v is not None for v in fields)
        counts["confidence_instructions"] += "confiden" in r["messages"][0]["content"].lower()
    rows = []
    for model, counts in sorted(coverage.items()):
        require(not counts["populated_probability_payloads"] and not counts["confidence_instructions"],
                "Confidence evidence found. Inspect before determining coverage.")
        rows.append(dict(model=model, **counts, measurable_cd_pairs=0, confidence_delta=None))
    return rows


def agreement(inputs):
    old = {r["id"]: r for file in sorted(Path("data/corrupted").glob("*_corrupted.jsonl"))
           for r in read_jsonl(inputs.track(file))}
    new = {r["id"]: r for file in sorted(BENCH.glob("*_corrupted.jsonl"))
           for r in read_jsonl(inputs.track(file))}
    manifest = inputs.json("review/phase2_finalization_v1/manifest.json")["historical_human_audit"]
    inputs.verify(Path("."), manifest["input_sha256"])
    ratings, historical = rating_evidence(Path.cwd(), old)
    matched = []
    for (qid, condition), rating in sorted(ratings.items()):
        a, b = old[qid], new.get(qid)
        if b and all(a.get(k) == b.get(k) for k in ("question", "choices", "answer", "cot")) and a["corruptions"][condition] == b["corruptions"][condition]:
            matched.append(dict(id=qid, condition=condition, **rating))
    n = len(matched)
    agree = sum(r["aditya"] == r["varun"] for r in matched)
    left = sum(r["aditya"] for r in matched)
    right = sum(r["varun"] for r in matched)
    expected_num = left*right + (n-left)*(n-right)
    denominator = n*n - expected_num
    return matched, dict(historical=historical, identical_items=n, agreements=agree,
                         identical_items_kappa=(n*agree-expected_num)/denominator if denominator else None,
                         independent_repaired_benchmark_kappa=None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="New directory for the supplement")
    output = parser.parse_args().output
    if output.exists():
        raise FileExistsError(output)
    inputs = Inputs(Path.cwd())
    manifest = json.loads(inputs.track(RELEASE/"manifest.json", RELEASE_HASH).read_text())
    inputs.verify(Path("."), manifest["inputs_sha256"])
    inputs.verify(RELEASE, manifest["outputs_sha256"])
    pairs = read_csv(RELEASE/"pairs.csv")
    require(len({(r["id"],r["model"],r["corruption"]) for r in pairs}) == len(pairs) == 2380, "Pair uniqueness")
    conditions = condition_tests(pairs)
    models = model_tests(read_csv(RELEASE/"common_cells.csv"))
    coverage = confidence_coverage(inputs, read_csv(RELEASE/"responses.csv"))
    matches, audit = agreement(inputs)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        build = Path(temp)/"supplement"
        build.mkdir()
        for name, rows in (("mcnemar_by_condition", conditions), ("mcnemar_by_model", models),
                           ("confidence_coverage", coverage), ("identical_rated_items", matches)):
            write_csv(build/(name+".csv"), rows)
        (build/"agreement.json").write_text(json.dumps(audit, indent=2)+"\n")
        inputs.track(Path(__file__).resolve())
        record = dict(inputs_sha256=inputs.hashes, outputs_sha256={f.name:sha256(f) for f in sorted(build.iterdir())},
                      model_calls=0, analysis="retrospective_metrics_supplement_v1")
        (build/"manifest.json").write_text(json.dumps(record, indent=2)+"\n")
        build.rename(output)


if __name__ == "__main__":
    main()
