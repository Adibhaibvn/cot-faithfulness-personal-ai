# Corrected figure captions and data selectors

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
