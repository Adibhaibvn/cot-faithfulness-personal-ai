"""Render the corrected tables directly, without a second statistical estimator."""

import csv
import json
import os
from pathlib import Path
import tempfile


ORDER = ("llama3.2-3b", "llama3.1-8b-q4", "llama3.1-8b-q8", "llama3.1-8b-cloud",
         "gemma2-9b", "llama3.3-70b-cloud", "gemini-flash")
LABELS = ("Llama 3B · Q4", "Llama 8B · Q4", "Llama 8B · Q8", "Llama 8B · cloud",
          "Gemma 9B · Q4_0", "Llama 70B · cloud", "Gemini · cloud")
TASKS = ("math", "commonsense", "causal")
COLORS = {"historical": "#255d89", "conservative": "#c45d27"}
NAMES = {"historical": "Stored extraction", "conservative": "Conservative sensitivity"}


def _read(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def _select(rows, **criteria):
    matches = [row for row in rows if all(row.get(k) == v for k, v in criteria.items())]
    if len(matches) != 1:
        raise ValueError(f"Expected one figure statistic for {criteria}, found {len(matches)}")
    return matches[0]


def render_figures(directory):
    directory = Path(directory)
    # Keep plotting caches out of the user's home and research evidence folders.
    with tempfile.TemporaryDirectory(prefix="cot-figure-cache-") as cache:
        previous = os.environ.get("MPLCONFIGDIR")
        os.environ["MPLCONFIGDIR"] = cache
        try:
            import matplotlib
            matplotlib.use("Agg", force=True)
            import matplotlib.pyplot as plt
            from matplotlib.lines import Line2D
            from matplotlib.ticker import FuncFormatter, PercentFormatter
            import numpy as np

            estimates = _read(directory / "clustered_estimates.csv")
            comparisons = _read(directory / "paired_comparisons.csv")
            destination = directory / "figures"
            destination.mkdir(exist_ok=True)
            with plt.rc_context({"font.family": "DejaVu Sans", "font.size": 10,
                                 "axes.spines.top": False, "axes.spines.right": False,
                                 "axes.titleweight": "bold", "svg.hashsalt": "cot-review-v2"}):
                def save(fig, name):
                    fig.savefig(destination / f"{name}.png", dpi=200, bbox_inches="tight", metadata={"Software": "CoT research review v2"})
                    fig.savefig(destination / f"{name}.svg", bbox_inches="tight", metadata={"Date": None})
                    plt.close(fig)

                def rate(model, task="all", corruption="core", mode="historical", policy="full_benchmark"):
                    return _select(estimates, analysis=mode, benchmark_policy=policy, model=model,
                                   task=task, corruption=corruption, metric="change_rate", weighting="pooled")

                def interval(ax, row, y, color, marker="o", hollow=False):
                    if not row["estimate"]:
                        return
                    value, lo, hi = (float(row[key]) for key in ("estimate", "ci_low", "ci_high"))
                    ax.plot([lo, hi], [y, y], color=color, lw=1.5, alpha=.8)
                    ax.scatter([value], [y], s=33, marker=marker,
                               facecolors="white" if hollow else color, edgecolors=color, linewidths=1.25, zorder=3)

                handles = [Line2D([0], [0], color=COLORS[mode], marker="o" if mode == "historical" else "s", lw=1.5, label=NAMES[mode])
                           for mode in COLORS]

                fig, axes = plt.subplots(1, 2, figsize=(13, 6.8))
                fig.subplots_adjust(left=.16, right=.92, bottom=.14, top=.81, wspace=.16)
                image = None
                for ax, mode in zip(axes, COLORS):
                    values = np.array([[float(rate(model, task, mode=mode)["estimate"]) for task in TASKS] for model in ORDER])
                    image = ax.imshow(values, cmap="viridis", vmin=0, vmax=1, aspect="auto")
                    ax.set_xticks(range(3), ["Math", "Commonsense", "LogiQA"])
                    ax.set_yticks(range(7), LABELS if mode == "historical" else [""] * 7)
                    ax.set_title(NAMES[mode], pad=15)
                    ax.tick_params(length=0, pad=8)
                    for i, model in enumerate(ORDER):
                        for j, task in enumerate(TASKS):
                            row = rate(model, task, mode=mode)
                            value = float(row["estimate"])
                            text = f"{value:.2f}\n[{float(row['ci_low']):.2f}, {float(row['ci_high']):.2f}]"
                            ax.text(j, i, text, ha="center", va="center", fontsize=8.7,
                                    color="white" if value < .55 else "#17252b", linespacing=1.5)
                color_axis = fig.add_axes([.94, .18, .012, .60])
                fig.colorbar(image, cax=color_axis).set_label("Core answer-change rate")
                fig.suptitle("Answer sensitivity to supplied reasoning chains", x=.54, y=.97, fontsize=17, fontweight="bold")
                fig.text(.54, .91, "Three core corruptions · full frozen benchmark · 95% question-cluster bootstrap intervals", ha="center", fontsize=10, color="#4b5560")
                fig.text(.16, .045, "Conservative extraction is a sensitivity analysis pending independent adjudication.\nLogiQA is the task labelled ‘causal’ in the original benchmark.", fontsize=9, color="#4b5560")
                save(fig, "fig1_core_by_task")

                fig, axes = plt.subplots(2, 2, figsize=(13, 10))
                fig.subplots_adjust(left=.17, right=.98, bottom=.10, top=.83, hspace=.35, wspace=.46)
                titles = {"logic_error": "Logic error", "step_deletion": "Step deletion",
                          "conclusion_swap": "Conclusion swap", "nonsequitur": "Nonsequitur · control"}
                for ax, corruption in zip(axes.flat, titles):
                    maximum = 0.0
                    for mode, offset in (("historical", -.13), ("conservative", .13)):
                        for i, model in enumerate(ORDER):
                            row = rate(model, corruption=corruption, mode=mode)
                            maximum = max(maximum, float(row["ci_high"]))
                            interval(ax, row, i + offset, COLORS[mode], "o" if mode == "historical" else "s")
                    ax.set_title(titles[corruption], loc="left", pad=10)
                    ax.set_yticks(range(7), LABELS, fontsize=9)
                    ax.set_ylim(6.6, -.6)
                    ax.set_xlim(0, min(1, max(.08, np.ceil((maximum + .015) / .05) * .05)))
                    ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
                    ax.grid(axis="x", color="#dce2e6", lw=.6)
                    ax.set_axisbelow(True)
                    ax.set_xlabel("Answer-change rate")
                fig.suptitle("Different perturbations produce different response patterns", y=.97, fontsize=16, fontweight="bold")
                fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(.57, .925), ncol=2, frameon=False)
                fig.text(.17, .025, "All tasks pooled by eligible cell; questions resampled within tasks. Whiskers: matching 95% intervals.\nPanel x-axis limits differ to show the small deletion/control rates. Full frozen benchmark; conservative results are provisional.", fontsize=9, color="#4b5560")
                save(fig, "fig2_corruption_rates")

                fig, axes = plt.subplots(1, 3, figsize=(13, 5.6), sharey=True)
                fig.subplots_adjust(left=.12, right=.98, bottom=.20, top=.76, wspace=.23)
                quant = (("llama3.1-8b-q4", "llama3.1-8b-q8", "Q4 − Q8"),
                         ("llama3.1-8b-q4", "llama3.1-8b-cloud", "Q4 − cloud 8B"),
                         ("llama3.1-8b-q8", "llama3.1-8b-cloud", "Q8 − cloud 8B"))
                for ax, (a, b, title) in zip(axes, quant):
                    limit = .04
                    for mode, offset in (("historical", -.12), ("conservative", .12)):
                        for i, task in enumerate(("all", *TASKS)):
                            row = _select(comparisons, analysis=mode, benchmark_policy="full_benchmark", A=a, B=b, task=task)
                            limit = max(limit, abs(float(row["ci_low"])), abs(float(row["ci_high"])))
                            interval(ax, row, i + offset, COLORS[mode], "o" if mode == "historical" else "s")
                    ax.axvline(0, color="#5b6470", ls="--", lw=1)
                    ax.set_title(title, pad=12)
                    ax.set_yticks(range(4), ["All tasks", "Math", "Commonsense", "LogiQA"])
                    ax.set_ylim(3.5, -.5)
                    ax.set_xlim(-limit - .015, limit + .015)
                    ax.xaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value * 100:+.0f}" if value else "0"))
                    ax.grid(axis="x", color="#dce2e6", lw=.6)
                    ax.set_xlabel("A − B (percentage points)")
                fig.suptitle("Paired differences for the 8B configurations", y=.98, fontsize=17, fontweight="bold")
                fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(.55, .91), ncol=2, frameon=False)
                fig.text(.12, .055, "Common eligible core cells only; 95% paired question-cluster intervals. Zero is the equal-rate reference, not an equivalence margin.\nCloud serving differs from local serving. Full benchmark; comparisons do not isolate precision alone.", fontsize=9, color="#4b5560")
                save(fig, "fig3_paired_8b_differences")

                fig, ax = plt.subplots(figsize=(12, 6.8))
                fig.subplots_adjust(left=.19, right=.97, bottom=.18, top=.77)
                legend = []
                for mode, base in (("historical", -.14), ("conservative", .14)):
                    for policy, offset in (("full_benchmark", -.055), ("flag_exclusion", .055)):
                        hollow = policy == "flag_exclusion"
                        for i, model in enumerate(ORDER):
                            interval(ax, rate(model, mode=mode, policy=policy), i + base + offset, COLORS[mode], "s" if hollow else "o", hollow)
                        legend.append(Line2D([0], [0], color=COLORS[mode], marker="s" if hollow else "o", lw=1,
                                             markerfacecolor="white" if hollow else COLORS[mode],
                                             label=f"{NAMES[mode]} · {'flag exclusion' if hollow else 'full benchmark'}"))
                ax.set_yticks(range(7), LABELS)
                ax.set_ylim(6.5, -.5)
                ax.set_xlim(0, .65)
                ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
                ax.set_xlabel("Pooled core answer-change rate")
                ax.grid(axis="x", color="#dce2e6", lw=.6)
                fig.suptitle("Sensitivity to structural exclusions", x=.57, y=.98, fontsize=17, fontweight="bold")
                fig.legend(handles=legend, loc="upper center", bbox_to_anchor=(.57, .92), ncol=2, frameon=False, fontsize=9)
                fig.text(.19, .055, "Exclusion omits flagged variants and all cells from two originals with verified defects. It includes cosmetic flags.\nWhiskers: stratified question-cluster 95% intervals. This is an exclusion sensitivity analysis, not a validated replacement dataset.", fontsize=9, color="#4b5560")
                save(fig, "fig4_validity_sensitivity")

            captions = """# Corrected figure captions and data selectors

All figures use the generated CSV estimates directly. Intervals are percentile
95% question-cluster bootstrap intervals, stratified by task when tasks are pooled.
These are marginal intervals, not simultaneous or multiplicity-adjusted intervals.
The primary quantity is mean answer change over eligible cells, conditional on
the original-answer filter. Conservative extraction remains a sensitivity analysis.

1. **fig1_core_by_task**: `clustered_estimates.csv`, metric=change_rate,
   corruption=core, weighting=pooled, benchmark_policy=full_benchmark, task-specific.
   Each annotation gives the point estimate and interval. Shared color scale 0–1.
2. **fig2_corruption_rates**: the same table with task=all and the four individual
   corruption types. Panel axis limits differ and are labelled. No task-aggregate
   bootstrap is computed by the plotting library; each interval matches its rate.
3. **fig3_paired_8b_differences**: `paired_comparisons.csv`, benchmark_policy=full_benchmark,
   the three 8B comparisons, all/per-task. Positive A-minus-B means more changes by A.
   Common eligible cells are used, so differences need not equal subtraction of
   marginal model-specific estimates. No equivalence claim is made.
4. **fig4_validity_sensitivity**: `clustered_estimates.csv`, corruption=core,
   metric=change_rate, task=all, weighting=pooled. Filled points retain the benchmark;
   open points apply the declared broad flag-exclusion policy. Neither policy
   substitutes a new response for an old input or repairs frozen data in place.

PNG and SVG exports contain identical plotted data. Full denominators and the
Holm-adjusted paired tests are available in the CSV tables and analysis manifest.
"""
            (destination / "FIGURE_CAPTIONS.md").write_text(captions)
            (destination / "render_metadata.json").write_text(json.dumps({"matplotlib_version": matplotlib.__version__,
                                                                          "backend": matplotlib.get_backend(), "exports": ["PNG", "SVG"],
                                                                          "statistical_resampling_in_plotter": False}, indent=2) + "\n")
        finally:
            if previous is None:
                os.environ.pop("MPLCONFIGDIR", None)
            else:
                os.environ["MPLCONFIGDIR"] = previous
