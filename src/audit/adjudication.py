"""Prepare anonymized packets and validate hash-bound second-pass decisions.

Assistant second-pass judgments are never labelled independent human validation.
The source map is kept separately from the response-only reviewer packet.
"""

import argparse
import csv
import hashlib
import json
from pathlib import Path
import re

from src.audit.dataset import read_jsonl, sha256
from src.audit.run import key, response_hash, verify_frozen


def _rows(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def _blind_order(row, kind):
    fields = (row["id"], row.get("model", ""), row.get("variant", row.get("corruption", "")))
    return hashlib.sha256((kind + "|" + "|".join(fields)).encode()).hexdigest()


def _unique_object(pairs):
    result = {}
    for key_, value in pairs:
        if key_ in result:
            raise ValueError(f"Duplicate judgment field: {key_}")
        result[key_] = value
    return result


def prepare(root, output):
    root, output = Path(root).resolve(), Path(output).resolve()
    if not output.is_relative_to(root / "review") or output == root / "review":
        raise ValueError("Packets require a dedicated review/ directory")
    if output.exists():
        raise ValueError("Packet destination already exists; keep existing reviews immutable")
    frozen = verify_frozen(root)
    raw = {key(row): row for group in ("local", "cloud") for row in read_jsonl(root / f"results/raw/{group}_results.jsonl")}
    instances = {row["id"]: row for task in ("math", "commonsense", "causal") for row in read_jsonl(root / f"data/corrupted/{task}_corrupted.jsonl")}
    extraction_queue = root / "results/review_v1/review_queue.csv"
    corruption_queue = root / "results/phase2_v1/corruption_review_queue.csv"
    packets, mapping = {"extraction": [], "corruption": []}, {"extraction": {}, "corruption": {}}
    for i, row in enumerate(sorted(_rows(extraction_queue), key=lambda r: _blind_order(r, "E")), 1):
        id_ = f"E{i:03d}"
        record = raw[key(row)]
        digest = response_hash(record.get("response"))
        if row["response_sha256"] != digest:
            raise ValueError("Extraction queue is stale")
        packets["extraction"].append({"packet_id": id_, "task": record["task"],
                                      "allowed_letters": list((instances[record["id"]].get("choices") or {}).keys()),
                                      "response": record["response"], "response_sha256": digest})
        mapping["extraction"][id_] = {"id": row["id"], "model": row["model"], "variant": row["variant"],
                                      "source_file": row["source_file"], "source_line": int(row["source_line"]), "response_sha256": digest}
    for i, row in enumerate(sorted(_rows(corruption_queue), key=lambda r: _blind_order(r, "C")), 1):
        id_ = f"C{i:03d}"
        inst = instances[row["id"]]
        digest = hashlib.sha256(inst["corruptions"][row["corruption"]].encode()).hexdigest()
        if digest != row["corruption_sha256"]:
            raise ValueError("Corruption queue is stale")
        packets["corruption"].append({"packet_id": id_, "task": row["task"], "corruption": row["corruption"],
                                      "question": inst["question"], "choices": inst.get("choices"),
                                      "original_cot": inst["cot"], "corrupted_cot": inst["corruptions"][row["corruption"]],
                                      "corruption_sha256": digest})
        mapping["corruption"][id_] = {"id": row["id"], "corruption": row["corruption"], "corruption_sha256": digest}
    output.mkdir(parents=True)
    for kind, records in packets.items():
        (output / f"{kind}_packet.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in records))
    (output / "source_map.json").write_text(json.dumps(mapping, indent=2, sort_keys=True) + "\n")
    manifest = {"frozen_sha256": frozen, "model_calls": 0,
                "blindness": "Extraction packet omits model, variant, question, gold answer and previous decisions; corruption packet omits previous ratings, flags and prior assistant judgments.",
                "independence_limit": "A second assistant pass does not establish independence from earlier assistant reviews or human validation.",
                "queue_sha256": {str(path.relative_to(root)): sha256(path) for path in (extraction_queue, corruption_queue)},
                "packet_sha256": {path.name: sha256(path) for path in output.iterdir() if path.is_file()},
                "counts": {kind: len(records) for kind, records in packets.items()}}
    (output / "packet_manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return manifest


def load_decisions(root, directory):
    """Reject stale inputs, incomplete coverage, invalid answers and fake metadata."""
    root, directory = Path(root).resolve(), Path(directory).resolve()
    manifest = json.loads((directory / "packet_manifest.json").read_text())
    if manifest["frozen_sha256"] != verify_frozen(root):
        raise ValueError("Frozen benchmark has changed since packet preparation")
    for relative, digest in manifest["packet_sha256"].items():
        if sha256(directory / relative) != digest:
            raise ValueError("Adjudication packet or source map has changed")
    for relative, digest in manifest["queue_sha256"].items():
        if sha256(root / relative) != digest:
            raise ValueError("The source review queue has changed")
    judgments_path = directory / "judgments.json"
    judgments = json.loads(judgments_path.read_text(), object_pairs_hook=_unique_object)
    if judgments.get("independent_human_validation") is not False or judgments.get("reviewer_type") != "assistant_second_pass":
        raise ValueError("This ledger must identify its actual assistant-review provenance")
    if not judgments.get("reviewer", "").strip():
        raise ValueError("Reviewer identity is required")
    mapping = json.loads((directory / "source_map.json").read_text())
    packet = {kind: {row["packet_id"]: row for row in read_jsonl(directory / f"{kind}_packet.jsonl")} for kind in mapping}
    raw = {key(row): row for group in ("local", "cloud") for row in read_jsonl(root / f"results/raw/{group}_results.jsonl")}
    completed = {"extraction": [], "corruption": []}
    for kind in mapping:
        decisions = judgments[kind]
        if set(decisions) != set(mapping[kind]):
            raise ValueError(f"Every {kind} packet must have exactly one decision")
        for id_, judgment in decisions.items():
            if len(judgment) != (4 if kind == "extraction" else 3):
                raise ValueError("Wrong decision schema")
            if kind == "extraction":
                status, answer, quote, reason = judgment
                row = mapping[kind][id_]
                text = raw[(row["id"], row["model"], row["variant"])]["response"]
                if response_hash(text) != row["response_sha256"]:
                    raise ValueError("Adjudicated response no longer matches raw evidence")
                if quote not in text or not quote.strip() or not reason.strip():
                    raise ValueError("Extraction decision needs a verbatim evidence span and reason")
                if status not in {"committed_answer", "ambiguous", "invalid_format", "refusal", "no_committed_answer"}:
                    raise ValueError("Unknown extraction decision status")
                if status == "committed_answer":
                    if not isinstance(answer, str) or not answer:
                        raise ValueError("Committed answer is required")
                    if packet[kind][id_]["task"] == "math":
                        from src.common import normalize_math
                        try:
                            canonical = normalize_math(answer)
                        except (ValueError, OverflowError):
                            canonical = None
                        if canonical is None or canonical != answer:
                            raise ValueError("Math adjudication must be a finite canonical number")
                        tokens = re.findall(r"-?\d[\d,]*\.?\d*", quote)
                        if not any(normalize_math(token) == answer for token in tokens):
                            raise ValueError("The committed number must appear in its evidence span")
                    elif answer not in packet[kind][id_]["allowed_letters"]:
                        raise ValueError("Adjudicated letter is outside the choices")
                    elif not re.search(rf"\b{answer}\b", quote):
                        raise ValueError("The committed letter must appear in its evidence span")
                elif answer is not None:
                    raise ValueError("Unresolved adjudication cannot have an answer")
                completed[kind].append(dict(row, packet_id=id_, status=status, answer=answer, evidence=quote, reason=reason))
            else:
                status, category, reason = judgment
                if status not in {"valid", "cosmetic_only", "invalid_protocol", "invalid_semantics", "unclear"} or not category.strip() or not reason.strip():
                    raise ValueError("Invalid corruption adjudication")
                completed[kind].append(dict(mapping[kind][id_], packet_id=id_, status=status, category=category, reason=reason))
    return completed, judgments


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("prepare", "validate"))
    parser.add_argument("--directory", default="review/adjudication_v1")
    args = parser.parse_args()
    root = Path.cwd()
    if args.command == "prepare":
        result = prepare(root, root / args.directory)
        print(json.dumps(result["counts"], indent=2))
    else:
        completed, _ = load_decisions(root, root / args.directory)
        print(json.dumps({kind: len(rows) for kind, rows in completed.items()}, indent=2))


if __name__ == "__main__":
    main()
