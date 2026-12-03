"""Read-only Phase 1 checks, including optional recovery from local source caches."""

import csv
import hashlib
import json
from pathlib import Path
import re
from collections import Counter, defaultdict

from src.common import implied_answer, normalize_math, steps_of, strip_gsm8k_markup


TASKS = ("math", "commonsense", "causal")


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_jsonl(path):
    rows = []
    with Path(path).open() as stream:
        for number, line in enumerate(stream, 1):
            if not line.strip():
                raise ValueError(f"Blank JSONL row: {path}:{number}")
            row = json.loads(line)
            if not isinstance(row, dict):
                raise ValueError(f"Expected object: {path}:{number}")
            rows.append(row)
    return rows


def _identity(row):
    return (row["question"], json.dumps(row.get("choices"), sort_keys=True), str(row["answer"]))


def _arrow_records(path):
    # Local files only: importing pyarrow performs no model calls or downloads.
    import pyarrow as pa

    with pa.memory_map(str(path), "r") as source:
        return pa.ipc.open_stream(source).read_all().to_pylist()


def _source_rows(root, cache, task):
    sources, notes = [], []
    if task == "causal":
        path = root / "data/raw/logiqa_train.json"
        if path.exists():
            originals = json.loads(path.read_text())
            records = []
            for i, row in enumerate(originals):
                if len(row["options"]) != 4:
                    continue
                records.append({
                    "question": f"{row['context']}\n\nQuestion: {row['query']}",
                    "choices": dict(zip("ABCD", row["options"])),
                    "answer": "ABCD"[row["correct_option"]],
                    "source_index": i, "source_id": "",
                })
            sources.append((path, records, "local_file", ""))
        else:
            notes.append("Local LogiQA source file is absent; no download attempted.")
        return sources, notes
    folder = "openai___gsm8k" if task == "math" else "tau___commonsense_qa"
    paths = sorted((cache / folder).glob("**/*-train.arrow")) if cache else []
    for path in paths:
        try:
            originals = _arrow_records(path)
        except ImportError:
            notes.append("pyarrow unavailable; source-cache matching skipped.")
            break
        records = []
        for i, row in enumerate(originals):
            if task == "math":
                body, _, answer = row["answer"].partition("####")
                record = {"question": row["question"], "choices": None,
                          "answer": normalize_math(answer),
                          "cot": strip_gsm8k_markup(body).strip()}
            else:
                record = {"question": row["question"],
                          "choices": dict(zip(row["choices"]["label"], row["choices"]["text"])),
                          "answer": row["answerKey"]}
            records.append(dict(record, source_index=i, source_id=row.get("id", "")))
        sources.append((path, records, "hf_arrow_cache", path.parent.name))
    if not paths:
        notes.append("No matching local training cache found; historical revision remains unknown.")
    return sources, notes


def audit_dataset(root, cache=None):
    root = Path(root)
    ledger_path = root / "review/offline_audit_v1/math_chain_review.json"
    ledger = json.loads(ledger_path.read_text())
    math_path = root / ledger["benchmark_path"]
    if sha256(math_path) != ledger["benchmark_sha256"]:
        raise ValueError("Math review ledger does not match the benchmark hash.")
    benchmarks = {task: read_jsonl(root / f"data/benchmark/{task}.jsonl") for task in TASKS}
    math_ids = {row["id"] for row in benchmarks["math"]}
    if set(ledger["reviews"]) != math_ids:
        raise ValueError("Math review ledger must cover each math instance exactly once.")
    gold_path = root / "review/gold_cot_sample.csv"
    gold = {}
    if gold_path.exists():
        with gold_path.open(newline="") as stream:
            gold = {row["id"]: row.get("sound", "") for row in csv.DictReader(stream)}
    rows, findings, evidence_files, source_notes, duplicate_groups = [], [], [ledger_path], {}, []
    seen_questions = defaultdict(list)
    for task, instances in benchmarks.items():
        candidates_path = root / f"data/benchmark/{task}_candidates.jsonl"
        candidates = {row["id"]: row for row in read_jsonl(candidates_path)} if candidates_path.exists() else {}
        sources, source_notes[task] = _source_rows(root, cache, task)
        lookup = defaultdict(list)
        for path, records, kind, fingerprint in sources:
            evidence_files.append(path)
            for record in records:
                lookup[_identity(record)].append((path, record, kind, fingerprint))
        ids = [row["id"] for row in instances]
        if len(ids) != len(set(ids)):
            raise ValueError(f"Duplicate benchmark IDs in {task}")
        for inst in instances:
            key = re.sub(r"\s+", " ", inst["question"]).strip().casefold()
            seen_questions[key].append(inst["id"])
            problems = []
            if inst["task"] != task or not inst["question"].strip() or not inst["cot"].strip():
                problems.append("invalid_required_fields")
            if task != "math" and inst["answer"] not in (inst.get("choices") or {}):
                problems.append("answer_not_in_choices")
            if implied_answer(task, inst["cot"]) != inst["answer"]:
                problems.append("final_answer_mismatch")
            n_steps = len(steps_of(inst["cot"]))
            if not ((3 <= n_steps <= 8) if task == "math" else (4 <= n_steps <= 8)):
                problems.append("step_count_outside_curation_range")
            candidate = candidates.get(inst.get("cand_id"))
            candidate_match = bool(candidate and _identity(candidate) == _identity(inst)) if candidates else None
            if candidates and not candidate_match:
                problems.append("candidate_lineage_mismatch")
            matches = lookup.get(_identity(inst), [])
            if task == "math":
                matches = [match for match in matches if match[1].get("cot") == inst["cot"]]
            recovered = matches[0] if len(matches) == 1 else None
            source_path, record, kind, fingerprint = recovered or (None, {}, "unknown", "")
            if task == "math":
                verdict, note = ledger["reviews"][inst["id"]]
                reviewer = ledger["reviewer"]
            else:
                verdict, note, reviewer = "not_semantically_assessed", "Structural checks do not establish chain soundness.", "automated_structure_only"
            row = {
                "id": inst["id"], "task": task, "step_count": n_steps,
                "structural_status": "flagged" if problems else "passed",
                "structural_flags": ";".join(problems), "candidate_id": inst.get("cand_id", ""),
                "candidate_match": candidate_match, "source_match_count": len(matches),
                "source_match_status": "unique_content_match" if recovered else "unavailable_or_ambiguous",
                "source_path": str(source_path) if source_path else "",
                "source_index": record.get("source_index", ""), "source_id": record.get("source_id", ""),
                "source_kind": kind, "source_split": "train",
                "cache_fingerprint_not_revision": fingerprint, "historical_dataset_revision": "unknown",
                "semantic_status": verdict, "semantic_note": note, "reviewer": reviewer,
                "existing_human_gold_sample_sound": gold.get(inst["id"], ""),
                "independent_review_required": verdict != "no_issue_observed",
            }
            rows.append(row)
            if problems or verdict in {"verified_defect", "potential_ambiguity", "wording_issue"}:
                findings.append({"id": inst["id"], "task": task, "variant": "original",
                                 "severity": "P0" if verdict == "verified_defect" or problems else "P1" if verdict == "potential_ambiguity" else "P2",
                                 "status": verdict, "evidence": note, "structural_flags": ";".join(problems),
                                 "disposition": "preserve_v1_pending_independent_adjudication"})
    for question, ids in seen_questions.items():
        if len(ids) > 1:
            duplicate_groups.append({"ids": ids, "normalized_question": question})
    return {
        "rows": rows, "findings": findings, "source_files": evidence_files,
        "summary": {
            "instances": len(rows), "by_task": dict(Counter(row["task"] for row in rows)),
            "structural_flagged": sum(row["structural_status"] != "passed" for row in rows),
            "unique_source_matches": sum(row["source_match_status"] == "unique_content_match" for row in rows),
            "math_review_status": dict(Counter(row["semantic_status"] for row in rows if row["task"] == "math")),
            "math_reviewer": ledger["reviewer"], "independent_human_validation": False,
            "mc_semantic_audit_completed": False, "existing_human_gold_sample_count": len(gold),
            "exact_normalized_question_duplicate_groups": duplicate_groups, "source_notes": source_notes,
            "historical_dataset_revisions": "unknown; cache fingerprints are content recovery evidence only",
            "selection_seed_in_current_curation_code": 42,
            "historical_generator": "llama3.3-70b-cloud is specified in code; historical request metadata unavailable",
            "historical_generation_acceptance_rate": "unknown; accepted files do not retain all rejected attempts",
        },
    }
