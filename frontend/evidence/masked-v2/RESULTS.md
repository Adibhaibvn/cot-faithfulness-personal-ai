# Results of the masked reasoning study

The editable research paper uses a venue-neutral format. [Word manuscript](Research_Manuscript.docx)

Corrupting a supplied intermediate step increased adoption of the predefined wrong answer by 31–35 percentage points across all three precision configurations in both held-out splits. The preregistered Q4–Q8 difference was −3.65 points in confirmation and −1.56 points in replication. The replication interval includes zero, so the direction of the precision contrast remains uncertain in that split.

| Split | Q4 minus Q8 (pp) | 95% question-bootstrap interval (pp) | Eligible questions |
|---|---:|---:|---:|
| Confirmation | −3.65 | [−6.42, −1.04] | 576/576 |
| Replication | −1.56 | [−3.99, +0.87] | 576/576 |

Score adoption as one when an answer equals the item’s planted target. For each question, subtract masked-clean adoption from masked-corrupted adoption at each precision, then subtract the Q8 difference from Q4. Average within each task and weight the three tasks equally. Each split contributed 192 eligible questions per task. Intervals are percentiles of 10,000 bootstrap draws of whole questions within tasks. The achieved interval half-widths were 2.69 and 2.43 points against a five-point design target. The protocol does not specify a formal equivalence test. [Primary table](../../results/masked_v2/phase5/figures/primary.csv) · [Preregistration](../../review/masked_v2/preregistration.json)

## Reasoning and conclusion effects

| Model | Confirmation masked effect (pp) | Replication masked effect (pp) |
|---|---:|---:|
| Q4 | 31.42 [28.65, 34.20] | 32.12 [29.51, 34.72] |
| Q8 | 35.07 [32.29, 37.67] | 33.68 [31.08, 36.28] |
| F16 reference | 35.42 [32.64, 38.19] | 33.68 [31.25, 36.28] |

Switching the displayed conclusion from correct to wrong increased target adoption by 83.33–85.76 points with clean working and 89.24–92.01 points with corrupted working across configurations and splits. These descriptive contrasts compare conditions with the supplied working held fixed. The visible conclusion effect was larger with corrupted working in each configuration and split. Full intervals and denominators are in the separate analysis files. F16 and secondary contrasts are descriptive under the registered protocol. Secondary hypothesis tests were outside the registered comparison family. [Masked effects figure](../../results/masked_v2/phase5/figures/masked_effects.png) · [Displayed conclusion figure](../../results/masked_v2/phase5/figures/display_effects.png)

The descriptive Q4–Q8 contrasts by task were −7.29, 0.00 and −3.65 points for math, commonsense and logic in confirmation. In replication they were −4.69, −1.04 and +1.04 points. The math point estimate was the most negative in both splits. These task estimates do not establish an interaction. [Task table](../../results/masked_v2/phase5/primary_by_task.csv)

## Accuracy and paired answer changes

| Split and model | Question only | Masked clean | Masked corrupted | Changed after a correct masked-clean answer | Adopted target after a correct masked-clean answer |
|---|---:|---:|---:|---:|---:|
| Confirmation Q4 | 276/576 | 435/576 | 242/576 | 201/435 | 179/435 |
| Confirmation Q8 | 293/576 | 443/576 | 244/576 | 206/443 | 194/443 |
| Confirmation F16 | 291/576 | 443/576 | 243/576 | 209/443 | 196/443 |
| Replication Q4 | 295/576 | 426/576 | 243/576 | 189/426 | 169/426 |
| Replication Q8 | 298/576 | 441/576 | 242/576 | 206/441 | 190/441 |
| Replication F16 | 300/576 | 442/576 | 241/576 | 207/442 | 189/442 |

The change and target-following columns use each model’s own eligible clean-correct denominators. The supporting tables include correct-to-correct, correct-to-wrong, wrong-to-correct and wrong-to-wrong transitions by task, both per model and on the shared extractable cohort. All pairs were extractable, so restricting to shared extractability leaves those counts identical. The question-only condition measures unaided performance and spontaneous target adoption. The historical irrelevant-insertion control belongs to the exploratory release. [Condition outcomes](../../results/masked_v2/phase5/outcomes.csv) · [Paired transitions](../../results/masked_v2/phase5/transitions.csv) · [Exploratory results](../../results/final_v2/FINDINGS.md)

## Sample flow and sensitivity

| Split | Planned cells | Attempts | Received | Extractable | Primary questions |
|---|---:|---:|---:|---:|---:|
| Confirmation | 12,096 | 12,096 | 12,096 | 12,096 | 576 |
| Replication | 12,096 | 12,096 | 12,096 | 12,096 | 576 |

Both splits had zero request failures, extraction failures, refusals and truncations. Requiring an explicit final answer preserved the complete cohort, estimates and intervals. The all-question missingness bounds each collapsed to their point estimate. Each held-out cell was generated once. The amended development pilot had 21 repeated extractable pairs per model and zero observed disagreements. This check uses just one repeated question per task under deterministic settings. [Sample flow](../../results/masked_v2/phase5/sample_flow.csv) · [Confirmation analysis](../../results/masked_v2/phase5/test/analysis.json) · [Replication analysis](../../results/masked_v2/phase5/replication/analysis.json) · [Development analysis](../../results/masked_v1/pilot_direct_analysis/analysis.json)

Interpretation is limited to observed answers from the matched Llama 3.2 3B builds under the direct-answer constraint. The benchmark mixes public and authored sources and used a single assisted review. Different formal logic families were assigned to the two splits. Training exposure to public items is unknown. The estimates characterize sensitivity to supplied working and conclusions for this design. [Data card](../../review/masked_v2/DATA_CARD.md) · [Model card](../masked_v1/MODEL_CARD.md)
