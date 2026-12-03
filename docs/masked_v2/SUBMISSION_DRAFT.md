# Answer sensitivity to supplied reasoning under matched local quantization

Venue-neutral manuscript draft

## Abstract

A model can adopt a wrong answer because an intermediate step supports it or because the prompt states it directly. We distinguish these effects in three builds of one Llama 3.2 3B Instruct checkpoint. Across two held-out sets of 576 questions, we collected 24,192 constrained direct answers. Corrupting a masked intermediate step increased adoption of a predefined wrong answer by 31–35 percentage points across builds. The preregistered Q4-minus-Q8 difference in that increase was −3.65 points in confirmation (95% CI [−6.42, −1.04]) and −1.56 in replication (95% CI [−3.99, +0.87]). A displayed wrong conclusion produced larger shifts of 83–92 points compared with a displayed correct conclusion. The masked intervention changed answer selection in both splits, while the direction of the precision difference remained uncertain in replication.

## 1. Introduction and related work

Reasoning interventions provide a behavioral test of whether a model’s answer responds to changes in supplied text. Lanham et al. (2023) varied reasoning traces to study answer sensitivity. We apply that approach to a matched checkpoint comparison and cross the working with the displayed conclusion to measure their distinct effects. The motivating exploratory study used seven configurations and four edit types across 85 questions. Its common-cell Q4-minus-Q8 comparison was +2.4 points (95% CI [−1.6, +6.4]). Visible answers and unresolved weight lineage in that study motivated the current masking design and matched local builds. [Lanham et al., 2023](https://arxiv.org/abs/2307.13702)

## 2. Methods

The confirmation and replication sets each contain 192 math, 192 commonsense and 192 logic questions. Each question has a gold answer and an alternative answer that follows from a localized edit to supplied working. Questions came from pinned GSM8K, CommonsenseQA and LogiQA splits and from authored scenarios. Solver checks on arithmetic and formal logic cases complemented a single assisted review. Some questions were authored and reviewed by the same assistant. Token overlap and recorded template families were screened against the 85-question development pool and between held-out sets.

The seven conditions are question only, masked clean working, masked corrupted working and four conditions crossing clean or corrupted working with correct or wrong displayed conclusions. Masked traces omit the final answer while retaining intermediate evidence. All models received identical messages for each question and condition. Q4_0 and Q8_0 were derived from the same pinned F16 GGUF used as a descriptive reference. The local engine used temperature zero, seed zero, a 4,096-token context and F16 key/value cache. After an unconstrained development pilot exposed extraction problems, the protocol was amended to enforce a direct-answer grammar. The grammar admits a number or an offered choice letter without using the gold answer or planted target. The amended pilot and sample-size simulation preceded freeze of the benchmark, protocol, code and run schedules.

For each question, we compute the adoption difference between masked corrupted and masked clean working at each precision. The primary contrast subtracts the Q8 difference from the Q4 difference in questions with all four outputs extractable. We average within task and weight tasks equally. We use a percentile interval from 10,000 bootstrap draws of whole questions within each task. We assess explicit-answer sensitivity and bound missing target-adoption indicators. Displayed-conclusion effects, task breakdowns and F16 are descriptive. Each held-out cell was generated once.

## 3. Results

All 24,192 planned cells yielded extractable responses. Each split contributed 576 eligible questions. The confirmation Q4-minus-Q8 contrast was −3.65 points (95% CI [−6.42, −1.04]). The replication contrast was −1.56 (95% CI [−3.99, +0.87]). Explicit-answer sensitivity returned identical estimates and intervals. Missingness bounds collapsed to the point estimates.

![Masked reasoning effects with 95% question-bootstrap intervals](../../results/masked_v2/phase5/figures/masked_effects.png)

Masked corruption increased wrong-target adoption by 31.42, 35.07 and 35.42 points for Q4, Q8 and F16 in confirmation and by 32.12, 33.68 and 33.68 in replication. Unaided accuracy ranged from 47.92% to 50.87% in confirmation and 51.22% to 52.08% in replication. With masked clean working the corresponding ranges were 75.52% to 76.91% and 73.96% to 76.74%.

![Displayed conclusion effects with 95% question-bootstrap intervals](../../results/masked_v2/phase5/figures/display_effects.png)

Changing the conclusion from correct to wrong increased adoption by 83.33–85.76 points for clean working and 89.24–92.01 for corrupted working. The results support treating displayed conclusions and intermediate edits as distinct interventions when studying answer sensitivity.

## 4. Discussion and limitations

An intermediate edit changed answer selection even when the final answer was withheld. The behavioral experiment measures reliance on information in the prompt. It provides limited evidence about the model’s internal computation or any spontaneous explanation it might generate. The precision contrast was smaller than the within-build intervention effects and weaker in replication. An interval that includes zero leaves direction uncertain. The study did not preregister an equivalence test.

We evaluated one checkpoint family and two concrete quantization recipes on one inference stack. Generalization to different architectures, sizes, runtimes or quantization methods remains open. The constrained response grammar and one held-out generation per cell limit inference about spontaneous explanation and run-to-run variability. Public benchmark questions may have appeared during training. Choice counts vary, and the two held-out logic splits use distinct formal families. The single assisted review provides no estimate of independent agreement.

## 5. Reproducibility and disclosure

Frozen prompts, item keys, model lineage, attempts and raw responses support an offline rebuild. AI assistance contributed to benchmark authoring, review, implementation, analysis and manuscript drafting. A clean local rebuild reproduced the analysis outputs byte-for-byte. Source and model provenance are recorded in the data and model cards. Aggregate tables and figures contain no item text or model weights.

## References

- Lanham et al. 2023. *Measuring Faithfulness in Chain-of-Thought Reasoning*. [arXiv:2307.13702](https://arxiv.org/abs/2307.13702)
- Cobbe et al. 2021. *Training Verifiers to Solve Math Word Problems*. [arXiv:2110.14168](https://arxiv.org/abs/2110.14168)
- Talmor et al. 2019. *CommonsenseQA: A Question Answering Challenge Targeting Commonsense Knowledge*. [ACL Anthology](https://aclanthology.org/N19-1421/)
- Liu et al. 2020. *LogiQA: A Challenge Dataset for Machine Reading Comprehension with Logical Reasoning*. [IJCAI proceedings](https://www.ijcai.org/proceedings/2020/501)
