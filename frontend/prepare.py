"""Export the offline explorer from the matched study and exploratory baseline."""
import csv
import hashlib
import json
import shutil
from xml.dom import Node, minidom
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FINAL = ROOT / "results/final_v2"
REVIEW = ROOT / "results/extraction_sensitivity_v2"
MATCHED = ROOT / "results/masked_v2/phase5"
MATCHED_DOCS = ROOT / "docs/masked_v2"


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def verify_release(folder, fields=("inputs_sha256", "outputs_sha256")):
    manifest = json.loads((folder / "manifest.json").read_text())
    for field, base in zip(fields, (ROOT, folder)):
        for name, expected in manifest[field].items():
            if hashlib.sha256((base / name).read_bytes()).hexdigest() != expected:
                raise ValueError(f"Release checksum mismatch: {name}")


def export_figure(source, target):
    """Keep the scientific SVG and remove the release prefix from its display caption."""
    doc = minidom.parse(str(source))
    prefix = "Final v2  ·  "
    for group in doc.getElementsByTagName("g"):
        for node in group.childNodes:
            if node.nodeType != Node.COMMENT_NODE or not node.data.strip().startswith(prefix):
                continue
            node.data = node.data.replace(prefix, "", 1)
            caption = node.nextSibling
            while caption.nodeType != Node.ELEMENT_NODE:
                caption = caption.nextSibling
            glyphs = list(caption.getElementsByTagName("use"))
            for glyph in glyphs[:len(prefix)]:
                caption.removeChild(glyph)
            target.write_text(doc.toxml())
            return
    raise ValueError(f"Could not locate figure caption in {source}")


def load_examples():
    benchmark = ROOT / "data/benchmark_v2_repaired"
    pairs = read_csv(FINAL / "pairs.csv")
    examples = {}
    for task, question_id in (("math", "math_000"), ("commonsense", "commonsense_000"), ("causal", "causal_002")):
        records = [json.loads(line) for line in (benchmark / f"{task}_corrupted.jsonl").read_text().splitlines()]
        example = next(row for row in records if row["id"] == question_id)
        columns = ("model", "corruption", "original_answer", "corrupted_answer", "eligible", "reason")
        example["pairs"] = [{key: row[key] for key in columns} for row in pairs if row["id"] == question_id]
        examples[task] = example
    return examples


def main():
    for folder in (FINAL, REVIEW):
        verify_release(folder)
    verify_release(MATCHED, ("inputs", "outputs"))
    data = {
        "matchedPrimary": read_csv(MATCHED / "figures/primary.csv"),
        "estimates": read_csv(FINAL / "estimates.csv"),
        "comparisons": read_csv(FINAL / "comparisons.csv"),
        "examples": load_examples(),
        "review": json.loads((REVIEW / "summary.json").read_text()),
    }
    (HERE / "study-data.js").write_text("const STUDY = " + json.dumps(data, separators=(",", ":")) + ";\n")
    resources = [FINAL / name for name in ("estimates.csv", "comparisons.csv", "pairs.csv", "missingness.csv", "manifest.json", "FINDINGS.md", "WORKED_EXAMPLE.md", "responses.csv", "ANALYSIS_PLAN.md", "baseline.csv", "common_cells.csv", "format_sensitivity.csv", "request_errors.csv")]
    resources += [ROOT / "LIMITATIONS.md", ROOT / "docs/final_v2/REPRODUCTION.md", ROOT / "docs/final_v2/RESEARCH_GAPS.md", REVIEW / "adjudication_ledger.csv"]
    resources.append(ROOT / "results/metrics_supplement_v1/mcnemar_by_condition.csv")
    output = HERE / "evidence"
    output.mkdir(exist_ok=True)
    for source in sorted((FINAL / "figures").glob("*.svg")):
        export_figure(source, output / source.name)
    for source in resources:
        shutil.copyfile(source, output / source.name)
    matched_output = output / "masked-v2"
    matched_output.mkdir(exist_ok=True)
    matched_resources = [
        MATCHED / name for name in ("manifest.json", "sample_flow.csv", "outcomes.csv",
                                    "transitions.csv", "primary_by_task.csv")
    ]
    matched_resources += [MATCHED / "figures" / name for name in (
        "primary.csv", "masked_effects.png", "display_effects.png"
    )]
    matched_resources += [MATCHED_DOCS / name for name in (
        "Research_Manuscript.docx", "RESULTS.md", "REPRODUCTION.md", "SUBMISSION_CHECKLIST.md"
    )]
    matched_resources.append(ROOT / "review/masked_v2/preregistration.json")
    for source in matched_resources:
        shutil.copyfile(source, matched_output / source.name)


if __name__ == "__main__":
    main()
