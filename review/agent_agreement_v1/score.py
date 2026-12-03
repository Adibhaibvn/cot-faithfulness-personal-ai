"""Print first-pass, unweighted binary agreement for the fixed AI review packet."""
from collections import Counter
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def records(filename):
    rows = [json.loads(line) for line in (ROOT / filename).read_text().splitlines()]
    indexed = {row["case_id"]: row for row in rows}
    if len(indexed) != len(rows):
        raise ValueError(f"Duplicate case in {filename}")
    return indexed


def score():
    packet = records("packet.jsonl")
    first = records("rater_a.jsonl")
    second = records("rater_b.jsonl")
    if not (len(packet) == 36 and packet.keys() == first.keys() == second.keys()):
        raise ValueError("The packet and the two rating sheets must cover the same 36 questions")
    labels = ("valid", "invalid")
    counts = Counter()
    disagreements = []
    for case in packet:
        for record in (first[case], second[case]):
            if record["rating"] not in labels or not record["reason"].strip():
                raise ValueError(f"Incomplete decision for {case}")
        a, b = first[case]["rating"], second[case]["rating"]
        counts[a, b] += 1
        if a != b:
            disagreements.append(dict(case_id=case, edit_type=packet[case]["edit_type"], A=a, B=b))
    n = len(packet)
    observed = sum(counts[x, x] for x in labels)
    expected_num = sum(sum(counts[x, y] for y in labels) * sum(counts[y, x] for y in labels)
                       for x in labels)
    denominator = n*n - expected_num
    files = ("protocol.md", "packet.jsonl", "rater_a.jsonl", "rater_b.jsonl", "score.py")
    return dict(raters="two fresh sessions of the same assistant model", independent_human_review=False,
                items=n, equal_task_and_edit_weight=True,
                contingency={x: {y: counts[x, y] for y in labels} for x in labels},
                agreements=observed, raw_agreement=observed/n, expected_agreement=expected_num/(n*n),
                cohen_kappa=(observed*n - expected_num)/denominator if denominator else None,
                disagreements=disagreements,
                sha256={name: hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in files})


if __name__ == "__main__":
    print(json.dumps(score(), indent=2))
