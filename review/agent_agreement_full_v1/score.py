"""Verify frozen inputs and score three independent first-pass AI rating ledgers."""
import argparse
from collections import Counter
from difflib import unified_diff
from fractions import Fraction
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BENCHMARK = ROOT / "data/benchmark_v2_repaired"
VARIANTS = ("logic_error", "step_deletion", "conclusion_swap", "nonsequitur")
RATERS = ("a", "b", "c")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def verify_manifest(path, base):
    for line in path.read_text().splitlines():
        if line.strip() and not line.startswith("#"):
            expected, name = line.split(None, 1)
            if digest(base / name.strip()) != expected:
                raise ValueError(f"Hash mismatch for {name}")


def load_questions():
    """Reconstruct the precise packet from originals, variants and declared targets."""
    questions = {}
    packet = []
    for task in ("math", "commonsense", "causal"):
        path = BENCHMARK / f"{task}_corrupted.jsonl"
        originals = {r["id"]: r for r in map(json.loads, (BENCHMARK / f"{task}_originals.jsonl").read_text().splitlines())}
        for r in map(json.loads, path.read_text().splitlines()):
            qid = r["id"]
            if qid in questions or set(r["corruptions"]) != set(VARIANTS) or r["task"] != task:
                raise ValueError(f"Invalid question or variant set at {qid}")
            original = originals.pop(qid)
            for field in ("id", "task", "question", "choices", "answer", "cot"):
                if original.get(field) != r.get(field):
                    raise ValueError(f"Original mismatch at {qid}, {field}")
            questions[qid] = task
            packet.extend([f"\n### {qid} | {r['question']} | {r.get('choices') or ''} | gold {r['answer']}", r["cot"]])
            for variant in VARIANTS:
                changes = list(unified_diff(r["cot"].splitlines(), r["corruptions"][variant].splitlines(), n=0, lineterm=""))[2:]
                packet.append(f"{variant} {r['implied'].get(variant, '')}\n" + "\n".join(changes))
        if originals:
            raise ValueError(f"Unmatched originals in {task}")
    manifest = json.loads((BENCHMARK / "benchmark_manifest.json").read_text())
    if Counter(questions.values()) != manifest["questions_by_task"]:
        raise ValueError("Question counts differ from benchmark manifest")
    if ("\n".join(packet) + "\n").encode() != (HERE / "packet.txt").read_bytes():
        raise ValueError("Rater packet differs from frozen input")
    return questions


def read_ledger(path, questions):
    ledger = {}
    for line in path.read_text().splitlines():
        qid, *fields = (field.strip() for field in line.split("|"))
        if qid in ledger or qid not in questions or len(fields) != len(VARIANTS):
            raise ValueError(f"Invalid ledger row in {path.name} at {qid}")
        judgments = {}
        for variant, field in zip(VARIANTS, fields):
            label, _, reason = field.partition(" ")
            if label not in ("V", "I") or not reason.strip():
                raise ValueError(f"Missing rating or reason at {qid}, {variant}")
            judgments[variant] = {"label": label, "reason": reason.strip()}
        ledger[qid] = judgments
    if set(ledger) != set(questions):
        raise ValueError(f"Incomplete coverage in {path.name}")
    return ledger


def coefficient(observed, expected):
    return None if expected == 1 else float((observed - expected) / (1 - expected))


def summarize(triples):
    n = len(triples)
    counts = Counter(row.count("V") for row in triples)
    pairs = {}
    for i, j in combinations(range(3), 2):
        cells = Counter(row[i] + row[j] for row in triples)
        match = cells["VV"] + cells["II"]
        pi = Fraction(cells["VV"] + cells["VI"], n)
        pj = Fraction(cells["VV"] + cells["IV"], n)
        expected = pi * pj + (1 - pi) * (1 - pj)
        pairs[RATERS[i] + RATERS[j]] = {
            "cells": {key: cells[key] for key in ("VV", "VI", "IV", "II")},
            "agree": match, "expected_agreement": float(expected),
            "cohen_kappa": coefficient(Fraction(match, n), expected),
        }
    agrees = sum(pair["agree"] for pair in pairs.values())
    observed = Fraction(agrees, 3 * n)
    valid = Fraction(sum(k * v for k, v in counts.items()), 3 * n)
    expected = valid**2 + (1 - valid)**2
    # Given one vote of a category, how often does a second rater agree?
    # Each matched pair contributes two endpoints of that category.
    joint_invalid = sum(pair["cells"]["II"] for pair in pairs.values())
    invalid_endpoints = sum(3 - row.count("V") for row in triples) * 2
    return {
        "edits": n, "ratings": 3 * n, "valid_votes_per_edit_histogram": {k: counts[k] for k in range(4)},
        "unanimous": counts[0] + counts[3], "unanimous_rate": (counts[0] + counts[3]) / n,
        "agreeing_pairs": agrees, "observed_pair_agreement": float(observed),
        "expected_pair_agreement": float(expected), "fleiss_kappa": coefficient(observed, expected),
        "agreement_given_invalid_vote": 2 * joint_invalid / invalid_endpoints if invalid_endpoints else None,
        "invalid_by_rater": {rater: sum(row[i] == "I" for row in triples) for i, rater in enumerate(RATERS)},
        "pairs": pairs,
    }


def main(output):
    verify_manifest(ROOT / "data/FROZEN_SHA256.txt", ROOT)
    verify_manifest(BENCHMARK / "FROZEN_SHA256.txt", BENCHMARK)
    questions = load_questions()
    files = [HERE / f"ratings_{rater}.txt" for rater in RATERS]
    ledgers = [read_ledger(path, questions) for path in files]
    rows = {}
    flagged = []
    for qid, task in questions.items():
        for variant in VARIANTS:
            judgments = [ledger[qid][variant] for ledger in ledgers]
            labels = [judgment["label"] for judgment in judgments]
            rows[qid, variant] = labels
            if "I" in labels:
                flagged.append({"id": qid, "task": task, "variant": variant, "valid_votes": labels.count("V"),
                                "judgments": dict(zip(RATERS, judgments))})
    scores = {
        "benchmark": json.loads((BENCHMARK / "benchmark_manifest.json").read_text())["benchmark_id"],
        "questions_by_task": dict(Counter(questions.values())), "unit": "one reasoning edit",
        "reviewers": "Three separately prompted AI sessions of the same assistant model, reviewing identical materials",
        "overall": summarize(list(rows.values())),
        "by_variant": {v: summarize([row for (_, variant), row in rows.items() if variant == v]) for v in VARIANTS},
        "by_task": {t: summarize([row for (q, _), row in rows.items() if questions[q] == t]) for t in sorted(set(questions.values()))},
    }
    flagged_text = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in flagged)
    inputs = files + [HERE / "packet.txt", HERE / "protocol.md", Path(__file__).resolve(),
                      BENCHMARK / "benchmark_manifest.json", BENCHMARK / "FROZEN_SHA256.txt", ROOT / "data/FROZEN_SHA256.txt"]
    scores["sha256"] = {str(path.relative_to(ROOT)): digest(path) for path in inputs}
    scores["flagged_jsonl_sha256"] = sha256(flagged_text.encode()).hexdigest()
    output.mkdir(parents=True, exist_ok=True)
    (output / "flagged.jsonl").write_text(flagged_text)
    (output / "summary.json").write_text(json.dumps(scores, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="Directory for derived summary and flagged records")
    main(parser.parse_args().output)
