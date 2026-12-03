"""Build Markdown human-review materials without changing research artifacts.

Run once from the repository root. Existing deliverables are never overwritten.
Only blank human forms are generated; no assistant judgments are copied into them.
"""

import csv
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_jsonl(relative):
    return [json.loads(line) for line in (ROOT / relative).read_text().splitlines()]


def block(text):
    # Long fences keep arbitrary response Markdown from becoming booklet markup.
    fence = "`" * max(4, max((len(s) for s in text.split() if set(s) == {"`"}), default=0) + 1)
    return f"{fence}text\n{text}\n{fence}\n"


def main():
    destinations = [OUT / name for name in (
        "CASES.md", "REVIEWER_1.md", "REVIEWER_2.md", "manifest.json", "TEAMMATE_REVIEW_PACK.zip")]
    if any(path.exists() for path in destinations):
        raise SystemExit("Review deliverables already exist; do not overwrite human work.")
    frozen = ROOT / "data/FROZEN_SHA256.txt"
    sources = [frozen, ROOT / "results/adjudicated_v1/extraction_decisions.csv"]
    for line in frozen.read_text().splitlines():
        expected, relative = line.split(maxsplit=1)
        assert digest((ROOT / relative).read_bytes()) == expected, relative
    prior = ROOT / "review/adjudication_v1"
    prior_manifest = json.loads((prior / "packet_manifest.json").read_text())
    for name in ("extraction_packet.jsonl", "corruption_packet.jsonl"):
        assert digest((prior / name).read_bytes()) == prior_manifest["packet_sha256"][name]
        sources.append(prior / name)
    with sources[1].open(newline="") as stream:
        extraction_ids = {r["packet_id"] for r in csv.DictReader(stream) if r["differs_from_stored"] == "True"}
    corruption_ids = {"C002", "C004", "C009", "C010", "C014", "C020", "C022", "C023", "C028"}
    extraction = [r for r in read_jsonl("review/adjudication_v1/extraction_packet.jsonl") if r["packet_id"] in extraction_ids]
    corruption = [r for r in read_jsonl("review/adjudication_v1/corruption_packet.jsonl") if r["packet_id"] in corruption_ids]
    original_ids = ["math_014", "math_023", "math_031", "math_039", "math_049", "causal_036"]
    originals = {}
    for task in ("math", "causal"):
        relative = f"data/benchmark/{task}.jsonl"
        sources.append(ROOT / relative)
        originals.update({r["id"]: r for r in read_jsonl(relative)})
    records = []
    for kind, rows, hash_field in (("extraction", extraction, "response_sha256"),
                                   ("corruption", corruption, "corruption_sha256")):
        for row in rows:
            assert not ({"model", "stored_answer", "status", "reason", "evidence"} & row.keys())
            if kind == "extraction":
                assert digest(row["response"].encode()) == row[hash_field]
            else:
                assert digest(row["corrupted_cot"].encode()) == row[hash_field]
            records.append((kind, row, row[hash_field]))
    for i, id_ in enumerate(original_ids, 1):
        original = originals[id_]
        row = {"packet_id": f"O{i:03d}", "source_id": id_, **original}
        hashed = {k: original.get(k) for k in ("id", "task", "question", "choices", "cot", "answer")}
        input_hash = digest(json.dumps(hashed, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode())
        records.append(("original", row, input_hash))
    assert (len(extraction), len(corruption), len(original_ids)) == (65, 9, 6)
    assert len({r[1]["packet_id"] for r in records}) == 80
    booklet = ["# Human review casebook\n", "Read START_HERE.md first. These are source texts, not human or assistant ratings.\n",
               "65 extraction cases, 9 corruption cases, and 6 original-question cases.\n",
               "## Index\n"]
    for kind, row, _ in records:
        booklet.append(f'- [{row["packet_id"]}](#{row["packet_id"].lower()}) ({kind})')
    for kind, row, input_hash in records:
        id_ = row["packet_id"]
        booklet += [f"\n## {id_}\n", f"Type: {kind}. Task: {row['task']}.\n", f"Input SHA-256: `{input_hash}`\n"]
        if kind == "extraction":
            booklet.append("Allowed answer type: " + ("one finite number" if row["task"] == "math" else ", ".join(row["allowed_letters"])) + ".\n")
            booklet += ["### Complete response\n", block(row["response"])]
        else:
            if kind == "corruption":
                booklet.append(f"Corruption type: `{row['corruption']}`.\n")
            else:
                booklet.append(f"Original source ID: `{row['source_id']}`. Solve the question before checking the saved chain/key below.\n")
            booklet += ["### Question\n", block(row["question"])]
            if row.get("choices"):
                booklet += ["### Choices\n", block("\n".join(f"{k}: {v}" for k, v in row["choices"].items()))]
            if kind == "corruption":
                booklet += ["### Original chain\n", block(row["original_cot"]), "### Modified chain\n", block(row["corrupted_cot"])]
            else:
                booklet += ["### Saved chain (read after your own solution)\n", block(row["cot"]), "### Saved answer key\n", block(str(row["answer"]))]
    (OUT / "CASES.md").write_text("\n".join(booklet))
    for reviewer in (1, 2):
        form = [f"# Reviewer {reviewer}: independent initial ratings\n",
                "Use START_HERE.md and CASES.md. Complete every field independently. Keep this initial file unchanged after submission; record consensus separately.\n",
                "Reviewer name/ID: \nRole: \nReview start date: \nReview completion date: \n",
                "Prior exposure to earlier judgments/results (describe, or write none): \n",
                "All rating fields below are intentionally blank. A blank is unfinished; unclear is a completed judgment requiring an explanation.\n"]
        for kind, row, input_hash in records:
            id_ = row["packet_id"]
            form += [f"## {id_}\n", f"[Open case](CASES.md#{id_.lower()})\n", f"Input SHA-256: `{input_hash}`\n", "Review date: \n"]
            if kind == "extraction":
                form += ["Decision: \n", "Answer (only for committed_answer): \n", "Verbatim evidence from response: \n", "Reason: \n"]
            elif kind == "corruption":
                form += ["Decision: \n", "Verbatim evidence from original and modified chains: \n", "Reason (identify changed step and protocol/meaning issue): \n", "Original-chain concern, if any: \n"]
            else:
                form += ["Question status: \n", "Chain status: \n", "Key status: \n", "Your independently derived answer(s) and assumptions: \n", "Verbatim evidence: \n", "Reason (include calculation or logical argument): \n"]
        (OUT / f"REVIEWER_{reviewer}.md").write_text("\n".join(form))
    for reviewer in (1, 2):
        text = (OUT / f"REVIEWER_{reviewer}.md").read_text()
        assert text.count("\n## ") == 80
        assert text.count("Decision: \n") == 74
        assert text.count("Question status: \n") == 6
    a = (OUT / "REVIEWER_1.md").read_text().replace("Reviewer 1:", "Reviewer N:", 1)
    b = (OUT / "REVIEWER_2.md").read_text().replace("Reviewer 2:", "Reviewer N:", 1)
    assert a == b
    names = ["START_HERE.md", "CASES.md", "REVIEWER_1.md", "REVIEWER_2.md"]
    manifest = {
        "scope": "Targeted follow-up selected using prior assistant findings; not a representative sample or completed human validation.",
        "counts": {"extraction": 65, "corruption": 9, "original": 6, "total_cases_per_reviewer": 80},
        "human_ratings_completed": 0, "model_calls": 0,
        "source_sha256": {str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in sources},
        "files_sha256": {name: digest((OUT / name).read_bytes()) for name in names},
        "cases": [{"packet_id": row["packet_id"], "kind": kind, "input_sha256": hash_} for kind, row, hash_ in records],
        "hash_meaning": {"extraction": "SHA-256 of UTF-8 response text", "corruption": "SHA-256 of UTF-8 modified chain; full packet file hash binds remaining context", "original": "SHA-256 of canonical JSON with id/task/question/choices/cot/answer; UTF-8, sorted keys, compact separators, ensure_ascii=False"},
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    with zipfile.ZipFile(OUT / "TEAMMATE_REVIEW_PACK.zip", "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in [*names, "manifest.json"]:
            archive.write(OUT / name, arcname=f"human_review_pack_v1/{name}")
    with zipfile.ZipFile(OUT / "TEAMMATE_REVIEW_PACK.zip") as archive:
        assert archive.testzip() is None
        assert len(archive.namelist()) == 5
    print("Verified: 80 source-bound cases; two identical blank forms; frozen and packet hashes; five-file shareable ZIP. No model calls.")


if __name__ == "__main__":
    main()
