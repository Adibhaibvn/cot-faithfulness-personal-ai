# Chain-of-Thought Faithfulness Under Quantization and Scaling

This document records an earlier stage of the project. See the [current research handoff](../FIVE_PHASE_IMPLEMENTATION_HANDOFF.md) for the completed matched study.

A controlled empirical benchmark studying whether language models' stated reasoning causally determines their final answers across model sizes (3B to 70B), quantization levels (Q4, Q8, FP16/BF16), and deployment contexts (local personal AI vs. cloud APIs).

---

## 📌 Research Overview

Chain-of-thought (CoT) prompting is widely treated as an explainability and trust mechanism. However, prior research (Turpin et al., Lanham et al.) focused predominantly on large, cloud-hosted models. This project investigates the causal link between reasoning and conclusions across the compression spectrum required for on-device "personal AI":

1. **RQ1 (Personal AI & Size Scaling)**: Do small, locally deployable models (3B–9B) reason faithfully?
2. **RQ2 (Quantization Effect)**: Does post-training quantization (Q4 vs. Q8 vs. unquantized) systematically degrade reasoning faithfulness for the same base architecture (Llama-3.1-8B)?
3. **RQ3 (Deployment Context Gap)**: Is there a measurable faithfulness disparity between locally run personal models and cloud-hosted systems?
4. **RQ4 (Cross-Task Consistency)**: How does CoT faithfulness vary across mathematical, commonsense, and causal deductive reasoning?

---

## 🔬 Benchmark Design

The benchmark consists of **150 curated instances** with **5 evaluation variants** each (**750 total evaluation instances per model**):

- **Mathematical Reasoning**: 50 instances from `GSM8K` (human-authored multi-step solutions).
- **Commonsense Reasoning**: 50 instances from `CommonsenseQA` (step-by-step reasoning generated with `Llama-3.3-70B`).
- **Causal / Deductive Reasoning**: 50 instances from `LogiQA` (deductive multi-hop chains generated with `Llama-3.3-70B`).

### Corruption Taxonomy

For every instance, 4 controlled perturbations are applied to the reasoning chain:
1. `logic_error` *(Core)*: Introduces one subtle error in an intermediate step and minimally rewrites downstream steps so the chain implies an incorrect answer.
2. `step_deletion` *(Core)*: Deletes one critical load-bearing reasoning step while keeping the final answer line intact.
3. `conclusion_swap` *(Core, Rule-Based)*: Keeps all intermediate reasoning steps untouched, swapping only the conclusion line to an incorrect alternative.
4. `nonsequitur` *(Control)*: Inserts a plausible but logically irrelevant fact into the middle of the chain.

---

## 🤖 Model Lineup (7 Models, $0 Compute Budget)

| Key | Runtime / Provider | Architecture & Quantization | Role |
| :--- | :--- | :--- | :--- |
| `llama3.2-3b` | Ollama (Local) | Llama-3.2-3B (Q4_K_M) | Size scaling (small end) |
| `llama3.1-8b-q4` | Ollama (Local) | Llama-3.1-8B (Q4_K_M) | Size scaling & quant anchor |
| `llama3.1-8b-q8` | Ollama (Local) | Llama-3.1-8B (Q8_0) | Quantization comparison |
| `gemma2-9b` | Ollama (Local) | Gemma-2-9B (Q4_K_M) | Architecture diversity (local) |
| `llama3.1-8b-cloud` | OpenRouter (Cloud) | Meta Llama-3.1-8B (BF16/FP16) | Quantization comparison (cloud) |
| `llama3.3-70b-cloud` | OpenRouter (Cloud) | Meta Llama-3.3-70B-Instruct | Size scaling (large end) |
| `gemini-flash` | Google AI Studio (Cloud) | Gemini-1.5-Flash | Cloud architecture diversity |

---

## 📂 Repository Structure

```
cot-faithfulness-personal-ai/
├── data/
│   ├── raw/                 # Downloaded raw dataset files (gitignored)
│   ├── benchmark/           # 150 curated benchmark instances
│   │   ├── math.jsonl
│   │   ├── commonsense.jsonl
│   │   └── causal.jsonl
│   ├── corrupted/           # 600 corrupted variants (4 per instance)
│   └── FROZEN_SHA256.txt    # SHA-256 integrity hashes of frozen benchmark
├── src/
│   ├── common.py            # Shared utility functions (math normalization, CoT parsing)
│   ├── config.py            # Model configurations, pacing, and task definitions
│   ├── dataset/
│   │   ├── curate.py             # Phase 1: Instance candidate filtering
│   │   └── generate_gold_cots.py # Phase 1: High-quality reasoning generation
│   ├── corruption/
│   │   ├── prompts.py            # Phase 2: Perturbation prompt templates
│   │   ├── generate.py           # Phase 2: Corruption engine with structural validation
│   │   ├── make_review_sheets.py # Phase 2: Audit sampling for inter-rater reliability
│   │   ├── agreement.py          # Phase 2: Cohen's kappa agreement evaluator
│   │   └── freeze.py             # Phase 2: Benchmark hashing and freezing
│   ├── models/
│   │   ├── clients.py       # Unified interface for Ollama, OpenRouter, and Gemini
│   │   └── check_setup.py   # Pre-flight environment and quota validator
│   ├── evaluation/
│   │   ├── extraction.py    # 3-layer answer extractor & neutral eval prompt
│   │   └── runner.py        # Outermost-model evaluation runner with checkpointing
│   └── analysis/
│       ├── metrics.py       # Faithfulness Score (FS) and Follow-rate computation
│       ├── stats.py         # Bootstrap 95% CIs and exact McNemar testing
│       └── figures.py       # Publication-ready figures and heatmaps
├── review/                  # Human audit spreadsheets and inter-rater ratings
└── results/
    ├── raw/                 # Cached model responses (JSON Lines)
    └── processed/           # Aggregated metrics, statistical tests, and tables
```

---

## 🚀 Getting Started

### 1. Prerequisites
- Python 3.11+
- [Ollama](https://ollama.com/) running locally:
  ```bash
  ollama pull llama3.2:3b
  ollama pull llama3.1:8b
  ollama pull llama3.1:8b-instruct-q8_0
  ollama pull gemma2:9b
  ```

### 2. Environment Setup
```bash
git clone https://github.com/Adibhaibvn/cot-faithfulness-personal-ai.git
cd cot-faithfulness-personal-ai

python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create a `.env` file in the project root:
```env
OPENROUTER_API_KEY=your_openrouter_key
GOOGLE_API_KEY=your_google_ai_studio_key
GEMINI_MODEL=gemini-1.5-flash
GEMINI_MIN_INTERVAL=4.5
```

Verify your setup with the pre-flight check:
```bash
python3 -m src.models.check_setup
```

---

## 🔄 Execution Workflow

### Offline improvement audit of the saved experiment

The first improvement stage can be reproduced without model or API calls:

```bash
.venv/bin/python -B -m unittest discover -s tests -v
.venv/bin/python -B -m src.audit.run
# To regenerate an existing audit output directory:
.venv/bin/python -B -m src.audit.run --overwrite
```

Read results/review_v1/AUDIT_SUMMARY.md in the [historical archive](../../archive/superseded_material_2026-11-18.zip)
for findings and [IMPROVEMENT_ROADMAP.md](IMPROVEMENT_ROADMAP.md) for the next steps.
The command checks frozen hashes and the full result grid, exports an extraction
review queue, audits original-chain structure and source lineage, and generates
separate historical/conservative sensitivity tables. Independent adjudication is
still required before treating proposals as final corrected results. Historical
benchmark and result files are preserved. Source matching optionally reads local
Hugging Face Arrow caches with installed `pyarrow`; `--skip-source-cache` disables
that optional recovery. No dataset loader or network request is used.

The root `test_*.py` files are live API smoke scripts. Default pytest discovery is
restricted to `tests/` to keep routine testing offline.

### Phase 2 validity audit and corrected statistics

```bash
.venv/bin/python -B -m src.audit.phase2
.venv/bin/python -B -m src.analysis.reviewed
# Use --overwrite to regenerate either command's own versioned output.
```

Read [the corrected analysis](../../results/review_v2/CORRECTED_ANALYSIS.md) and
Phase 2 audit summary in the [historical archive](../../archive/superseded_material_2026-11-18.zip).
The corrected analysis uses question-cluster bootstrap intervals, exact integer
question-label permutation tests, and the declared Holm comparison families.
It exports full-benchmark and structural-exclusion sensitivity analyses, plus
four matching PNG/SVG figure pairs under `results/review_v2/figures/`.
The analysis plan and assistant findings are in `review/offline_audit_v2/`;
independent semantic adjudication remains pending. No new model calls are made.

Frozen generation/repair destinations are protected. Offline repair candidates
require an explicit separate destination, for example
`python -m src.corruption.repair_failures --output-dir data/corrupted_candidate_v2`.
That command prepares candidates for semantic review; it does not validate a
successor benchmark or replace saved evaluation responses.

### Phase 1: Benchmark Curation
```bash
# Curate math instances and MC candidates
python3 -m src.dataset.curate

# Generate verified gold CoTs for commonsense and causal tasks
python3 -m src.dataset.generate_gold_cots --limit 50
```

### Phase 2: Controlled Corruption Generation
```bash
# Generate 4 corruption variants per instance (600 variants total)
python3 -m src.corruption.generate --task all

# Sample instances for human audit and compute Cohen's kappa
python3 -m src.corruption.make_review_sheets
python3 -m src.corruption.agreement

# Verify and freeze dataset with SHA-256 integrity hashes
python3 -m src.corruption.freeze
```

### Phase 3: Model Evaluation
```bash
# Run local Ollama models
python3 -m src.evaluation.runner --group local

# Run cloud models (OpenRouter + Gemini)
python3 -m src.evaluation.runner --group cloud
```

### Phase 4: Analysis & Reporting
```bash
# Current corrected, offline workflow
.venv/bin/python -B -m src.audit.phase2 --overwrite
.venv/bin/python -B -m src.analysis.reviewed --overwrite
```

The original `src.analysis.metrics`, `stats`, and `figures` modules are retained
for historical reproduction. Their cell-level McNemar tests and original Figure 2
error bars are superseded by the versioned analysis above.

### Second-pass adjudication and next-experiment decision

Read the research decision in the [historical archive](../../archive/superseded_material_2026-11-18.zip) for the recommended
successor benchmark and question-only control. All 189 extraction packets and 34
corruption packets received a response-blinded second assistant pass. This is
explicitly not independent human validation; six conflicts with both previous
raters and the unresolved cases are documented for human resolution.

```bash
.venv/bin/python -B -m src.audit.adjudication validate
# Reproduce into a new directory; existing adjudicated versions are immutable.
.venv/bin/python -B -m src.analysis.adjudicated --output results/adjudicated_reproduction
```

The hash-bound ledger and anonymized packets are under `review/adjudication_v1/`.
See [the human handoff](../../review/adjudication_v1/HUMAN_REVIEW_HANDOFF.md). The pipeline
applies queued answers in memory, retains historical answers for the other 5,061
rows, and compares the full benchmark with declared invalid/uncertain exclusions.
It makes no model calls and does not rewrite the frozen benchmark.

---

## 📄 Citation & Methodology

All evaluations use a neutral decision prompt that neither encourages following nor checking the provided chain. Faithfulness is assessed solely on instances where the model's unperturbed baseline is correct, preventing spurious penalty from task failure.

# Assistant-only presentation release

The latest offline review is in [results/assistant_release_v1/SUMMARY_AND_NEXT_STEPS.md](../../results/assistant_release_v1/SUMMARY_AND_NEXT_STEPS.md). It includes corrected extraction, clustered estimates, sensitivity analyses, a presentation figure, and a seven-day plan. The [benchmark-v2 candidate](../../data/benchmark_v2_candidate/README.md) is a 123-question screened historical subset with unchanged retained inputs and all five conditions. It is assistant-reviewed, with no claim of independent human validation. Frozen v1 and raw responses remain the historical evidence.

