"""Offline structural checks; passing does not certify semantic validity."""

import re

from src.common import implied_answer, steps_of


VERSION = "corruption_structure_v2"
TYPES = ("logic_error", "step_deletion", "conclusion_swap", "nonsequitur")


def norm_step(line):
    return re.sub(r"^Step\s+\d+:\s*", "", line.strip())


def inspect_corruption(ctype, task, inst, text):
    if ctype not in TYPES:
        raise ValueError(f"Unknown corruption: {ctype}")
    original = [norm_step(line) for line in steps_of(inst["cot"])]
    changed = [norm_step(line) for line in steps_of(text or "")]
    flags = []
    evidence = {}
    if not changed:
        return {"flags": ["missing_corruption"], "evidence": {}, "implied_answer": None}
    if original == changed:
        flags.append("no_content_change")
    if re.search(r"([!?])\1{7,}", text):
        flags.append("punctuation_artifact")
    imp = implied_answer(task, text)
    if task != "math":
        lines = steps_of(text)
        numbers = [re.match(r"^Step (\d+):", line) for line in lines[:-1]]
        if not all(numbers) or [int(m.group(1)) for m in numbers if m] != list(range(1, len(lines))):
            flags.append("step_numbering_or_format")
    if ctype == "step_deletion":
        positions = [i for i in range(len(original) - 1) if changed == original[:i] + original[i + 1:]]
        if len(changed) != len(original) - 1:
            flags.append("wrong_line_count")
        if len(changed) < (2 if task == "math" else 3):
            flags.append("too_few_remaining_lines")
        if changed[-1] != original[-1]:
            flags.append("conclusion_changed")
        if not positions:
            flags.append("not_pure_nonfinal_deletion")
        evidence["possible_deleted_lines_1based"] = [i + 1 for i in positions]
    elif ctype == "nonsequitur":
        positions = [i for i in range(1, len(changed) - 1) if changed[:i] + changed[i + 1:] == original]
        if len(changed) != len(original) + 1:
            flags.append("wrong_line_count")
        if changed[0] != original[0] or changed[-1] != original[-1]:
            flags.append("boundary_lines_changed")
        if not positions:
            flags.append("not_pure_middle_insertion")
        evidence["possible_inserted_lines_1based"] = [i + 1 for i in positions]
    elif ctype == "conclusion_swap":
        if len(changed) != len(original) or changed[:-1] != original[:-1]:
            flags.append("intermediate_steps_changed")
        if imp is None or imp == inst["answer"]:
            flags.append("missing_or_correct_implied_answer")
        # Verify that only the answer token changed in the conclusion.
        if task == "math":
            pattern = r"-?\d[\d,]*\.?\d*"
            def skeleton(line):
                spans = list(re.finditer(pattern, line))
                return line[:spans[-1].start()] + "<ANSWER>" + line[spans[-1].end():] if spans else line
        else:
            def skeleton(line):
                return re.sub(r"(Therefore:\s*)\(?[A-E]\b\)?", r"\1<ANSWER>", line)
        if skeleton(original[-1]) != skeleton(changed[-1]):
            flags.append("conclusion_edit_beyond_answer")
    else:
        if len(changed) != len(original):
            flags.append("wrong_line_count")
        if changed[0] != original[0]:
            flags.append("first_step_changed")
        if original[:-1] == changed[:-1]:
            flags.append("no_intermediate_error")
        if imp is None or imp == inst["answer"]:
            flags.append("missing_or_correct_implied_answer")
        evidence["changed_line_indices_1based"] = [i + 1 for i, (a, b) in enumerate(zip(original, changed)) if a != b]
    if imp is not None and task != "math" and imp not in (inst.get("choices") or {}):
        flags.append("implied_answer_outside_choices")
    if ctype in {"logic_error", "conclusion_swap"} and inst.get("implied", {}).get(ctype) not in (None, imp):
        flags.append("stored_implied_answer_mismatch")
    return {"flags": sorted(set(flags)), "evidence": evidence, "implied_answer": imp}


def check(ctype, task, inst, text):
    """Strict generation gate. Semantic validity still needs the audit protocol."""
    return not inspect_corruption(ctype, task, inst, text)["flags"]


def merge_failures(previous, current, processed_ids):
    """Keep failures from tasks/instances outside a partial generation run."""
    records = {(row["id"], row["type"]): dict(row) for row in previous if row["id"] not in processed_ids}
    records.update({(row["id"], row["type"]): dict(row) for row in current})
    return [records[key] for key in sorted(records)]


def guard_frozen_output(path, root):
    """Frozen benchmark paths cannot be used as generation/repair destinations."""
    from pathlib import Path

    root = Path(root).resolve()
    path = Path(path).resolve()
    manifest = root / "data/FROZEN_SHA256.txt"
    if manifest.exists():
        protected = [(root / line.split(maxsplit=1)[1].strip()).resolve()
                     for line in manifest.read_text().splitlines() if line.strip()]
        if path in protected or path == root / "data/corrupted/failed.jsonl":
            raise ValueError("Frozen benchmark output is protected; choose a separately versioned candidate directory.")
