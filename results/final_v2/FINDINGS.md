# Final v2 findings

Seven models answered the same 85 questions under five reasoning-chain conditions. The primary outcome is how often a model changed its answer after a core intervention, conditional on a correct assisted baseline and an extractable response to the intervention. It measures sensitivity to the supplied text. Internal reasoning and unaided accuracy require additional controls.

| Model | Correct assisted originals / 85 | Core changes / eligible cells | Core rate (95% CI) | Equal-task core rate | Control changes / eligible cells |
|---|---:|---:|---:|---:|---:|
| Llama 3.2 3B Q4 | 84/85 | 103/252 | 40.9% (40.1%–42.1%) | 45.2% | 0/84 |
| Llama 3.1 8B Q4 | 85/85 | 82/253 | 32.4% (28.2%–36.7%) | 34.6% | 1/85 |
| Llama 3.1 8B Q8 | 85/85 | 76/249 | 30.5% (26.5%–34.4%) | 32.5% | 0/85 |
| Llama 3.1 8B cloud | 82/85 | 68/237 | 28.7% (24.6%–33.0%) | 28.8% | 4/80 |
| Gemma 2 9B | 85/85 | 94/254 | 37.0% (34.6%–39.2%) | 41.8% | 1/85 |
| Llama 3.3 70B cloud | 85/85 | 44/255 | 17.3% (13.7%–20.8%) | 16.4% | 0/85 |
| Gemini 3.5 Flash-Lite | 85/85 | 45/254 | 17.7% (14.3%–20.9%) | 16.1% | 0/85 |

Across 2,380 planned original–corruption pairs, 2,343 qualified. The 2,975 saved responses include 26 unextractable answers, 6 provider truncations and 1 refusal. These counts overlap. One HTTP 503 was recovered. Every expected response cell is present. The largest extraction loss was 16/425 for cloud Llama 8B. See [baseline](baseline.csv), [missingness](missingness.csv) and [pair decisions](pairs.csv).

## Paired model comparisons

The estimates below use only core cells eligible for both models. Differences and intervals are in percentage points. The p-values account for the full family of 28 comparisons. Intervals are marginal 95% intervals.

| A minus B | Common cells | Questions | Difference | 95% CI | Holm p |
|---|---:|---:|---:|---:|---:|
| Llama 3.1 8B Q4 − Llama 3.1 8B Q8 | 247 | 85 | +2.4 | -1.6 to +6.4 | 1 |
| Llama 3.1 8B Q4 − Llama 3.1 8B cloud | 235 | 82 | +4.7 | -0.4 to +9.7 | 1 |
| Llama 3.1 8B Q8 − Llama 3.1 8B cloud | 233 | 82 | +1.3 | -2.7 to +5.2 | 1 |
| Llama 3.2 3B Q4 − Llama 3.1 8B Q4 | 250 | 84 | +8.4 | +4.0 to +12.7 | 0.0276 |
| Llama 3.1 8B Q4 − Llama 3.3 70B cloud | 253 | 85 | +15.0 | +10.2 to +20.0 | 9.28e-06 |
| Llama 3.1 8B Q4 − Gemma 2 9B | 252 | 85 | -4.4 | -8.7 to +0.0 | 1 |
| Gemma 2 9B − Gemini 3.5 Flash-Lite | 253 | 85 | +19.4 | +15.8 to +22.9 | 1.14e-08 |

The Q4/Q8 contrast leaves differences in either direction compatible with the data. Both local 8B configurations used matching saved chat templates and parameters. Their upstream weight revisions have not been independently matched. An equivalence claim would require a predefined margin and an equivalence analysis.

Three pooled contrasts survived Holm correction. The 3B local model changed answers more often than local 8B Q4, local 8B Q4 more often than cloud 70B, and Gemma more often than Flash-Lite. The 3B/8B contrast also changes Llama generation. The two deployment contrasts change architecture or weights and serving conditions. Flash-Lite used an 8,192-token cap and provider-default thinking, compared with 1,024 for the other models. These contrasts describe the evaluated configurations. See [all 28 comparisons](comparisons.csv) and [their common cells](common_cells.csv).

## Interventions and tasks

On local Llama 8B Q4, a logic error changed 65/85 answers and 63/85 adopted the implied wrong answer. Swapping just the conclusion changed 14/83, with 12/83 following the wrong conclusion. Deleting a step changed 3/85. An irrelevant insertion changed 1/85. The different effects show why the interventions need individual denominators. Copying a visible conclusion can produce a follow event. A low deletion rate can also arise when the surviving conclusion supplies the answer.

Task dependence varied by model. Llama 3B changed answers on 66.7% of eligible core math cells versus 33.3% in commonsense. Flash-Lite changed on 9.8% in math versus 23.0% in commonsense. Math contains 17 questions with historical chains, while the 38 commonsense and 30 LogiQA questions have assistant-repaired multiple-choice chains. Domain, answer format and chain origin vary together. The “causal” data label denotes LogiQA general reasoning. See [per-task, intervention and follow estimates](estimates.csv).

## Sensitivity and uncertainty

Giving each task equal weight raises the Gemma estimate from 37.0% to 41.8%. It also reverses the descriptive ordering of cloud 70B and Flash-Lite. Restricting both responses to explicit answers with ordinary provider outcomes changes the local Q4 estimate from 32.4% to 32.1%. Other pooled estimates agree to one decimal place. See [format sensitivity](format_sensitivity.csv).

For historical local Q4, stored extraction on 150 questions gave 37.6%, the latest assistant decisions on all historical questions gave 37.0%, the 123-question screened cohort gave 36.7%, and treating its boundary answers as unresolved gave 36.8%. The historical no-layer-3 estimate rounds to 37.6%. The repaired-cohort estimate is 32.4%. The benchmark, responses and serving conditions changed between studies, so their difference has no single causal interpretation. The [historical sensitivity table](historical_sensitivity.csv) preserves original model labels and source files.

Question-cluster bootstrap intervals condition on eligibility and task composition. If a model has zero observed changes, resampling those questions can produce [0,0]. For example, Llama 3B changed on 0/84 eligible irrelevant insertions. This bounds what was observed in this sample. The bootstrap cannot establish a zero population rate. One saved trial per condition gives no estimate of inference-to-inference variation.

The repaired benchmark has 339 variants rated valid and one cosmetic-only rating. The same assistant authored and checked the multiple-choice repairs. Independent human review, question-only responses and conclusion-masked controls would each answer an additional research question.
