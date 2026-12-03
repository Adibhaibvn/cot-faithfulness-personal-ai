# Presentation and defense notes

This document covers the exploratory baseline. The matched-checkpoint study and its replication are available in the [follow-up results](../masked_v2/RESULTS.md).

**Opening, about 30 seconds.** We gave seven model configurations the same questions and changed the reasoning supplied with them. We measured how often a model changed its answer after it had answered correctly with the original chain. Across three core interventions, Llama 3.1 8B Q4 changed 32.4% of eligible answers and Q8 changed 30.5%. On cases eligible for both, the difference was 2.4 percentage points, with a 95% interval from −1.6 to +6.4. The data leave the direction of the quantization effect uncertain.

**For a five-minute talk**, use the meal-and-tip example for the first minute. Show how a logic error propagates to 114 and how a missing answer changes a denominator. Spend two minutes on the intervention and paired-model figures, one minute on task balance and the control, and one minute on limits and future experiments. [Worked example](../../results/final_v2/WORKED_EXAMPLE.md)

| Figure | Point to explain in one sentence | Question to anticipate |
|---|---|---|
| [Interventions](../../results/final_v2/figures/01_interventions.png) | On local Q4, logic errors changed 65/85 answers and the irrelevant control changed 1/85. | Why can deletion have little effect? The correct conclusion is still visible. |
| [Tasks](../../results/final_v2/figures/02_tasks.png) | Sensitivity varies across math, commonsense and LogiQA, and the task pattern depends on the model. | Why avoid a universal task ranking? Each task uses different source material and math has only 17 items. |
| [Sensitivity](../../results/final_v2/figures/03_sensitivity.png) | Equal weighting increases the influence of the smaller math stratum and changes some estimates. | Which number is primary? The pooled eligible-cell mean was specified in advance of final recomputation. |
| [Paired contrasts](../../results/final_v2/figures/04_common_cell_contrasts.png) | Three pooled contrasts survive correction and the local Q4/Q8 interval spans zero. | Why do the two model rates give a different subtraction? The paired estimate uses only their common eligible conditions. |

**What can we say about internal faithfulness?** These observations show how supplied text changes answers. An answer may follow the last line or depend on an intermediate step. A masked-conclusion intervention would help distinguish those behaviors. A question-only baseline would measure unaided competence. A repeated-trial study would address serving variability.

**Why do we need the error and extraction ledgers?** A request error describes an attempt. The Flash-Lite 503 was retried successfully, so all 2,975 cells have saved responses. Twenty-six saved responses lacked extractable answers. Treating them as answer changes would bias the outcome.

**What should I rehearse?** Explain one question from source register to figure without reading the slides. Show how the same percentage can have different denominators. Explain why an interval containing zero leaves equivalence unresolved and why a cloud-versus-local difference cannot establish an effect of deployment alone.
