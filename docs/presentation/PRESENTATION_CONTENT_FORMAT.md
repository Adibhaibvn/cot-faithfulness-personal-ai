# Reusable project presentation content format

This presentation guide records the earlier study. For a presentation of the latest matched-checkpoint experiment, use the [current results and figures](../masked_v2/RESULTS.md) and the [Word manuscript](../masked_v2/Research_Manuscript.docx).

This document captures the order of topics and the role of each section in the previous-semester presentation. Use it as a content outline when preparing another academic project presentation.

## Source and scope

The reference is `Group_3_PPT (1).pptx`, a 17-slide presentation about an agentic decision intelligence system for order-to-cash risk management. The source SHA-256 is `4fe8a8d0d52acbe24921294a75198acb10f0025cc5e77244e92eed11f7e143d2`.

The sequence below comes from the actual slide order. Inspection included the text embedded in images on the literature, dataset, algorithm, contribution, limitations and conclusion slides. Project-specific claims in that presentation describe the previous project and require their own evidence if reused.

The visual design for a future presentation can follow whichever design reference the presenter supplies. The reusable material here concerns the topic sequence, the purpose of each section and the information to prepare.

## Original presentation sequence

| Source slide | Section in the supplied presentation | What that section contains |
| --- | --- | --- |
| 1 | Project title | Institution, department, project title, descriptive subtitle, team, evaluation context and repository |
| 2 | Introduction | Domain background, what the team built, the central idea and a comparison with existing approaches |
| 3 | Problem Statement | Specific shortcomings in the existing workflow and their practical consequences |
| 4 | Literature review | A comparison of papers by title, authors, year, problem, method, findings and future work |
| 5 | Dataset Overview | Dataset size, feature groups, distributions, relevant patterns and main observations |
| 6 | Proposed Framework | The major stages or layers, their responsibilities and the technologies used |
| 7 | Proposed System Architecture | How the application, model, orchestration, external tools and frontend connect |
| 8 | AI Agents Workflow | Component roles, execution order, shared information and review or correction steps |
| 9 | Proposed Novel Algorithm | Inputs, ordered computations, branches, correction behaviour and returned outputs |
| 10 | Proposed Solution | A synthesis of the implemented capabilities, deliverables and access links |
| 11 | Project Demo | A transition to a demonstration with an access link |
| 12 | Results | Headline metrics, key findings, a preview of future work and an overall achievement statement |
| 13 | Novel Contributions of This Work | Specific capabilities claimed as the project's contribution and why they matter |
| 14 | Limitations and Future Directions | Boundaries of the evaluation or implementation and corresponding improvements |
| 15 | Conclusion and Future Work | Main achievements, overall significance and further development |
| 16 | References | The bibliography supporting the methods, tools and background |
| 17 | Thank You | Questions and discussion, team details, demo and repository links |

The source includes future-work content in more than one section. For a future deck, decide which section carries the detail and use the conclusion to synthesise it briefly.

## Reusable slide outline

### 1 Project title

Establish the project identity and the people presenting it.

Prepare the full title, a short subtitle if needed, institution and department, presenter names and identifiers, evaluation stage and date. Add a repository or project link when useful.

The title should tell the panel what problem the project addresses or what research question it investigates.

### 2 Introduction

Give the audience enough background to understand the problem before introducing implementation details.

Prepare a short explanation of the domain, the central concept and its importance. Explain what the team built or studied in a few sentences. When a comparison helps, describe how a conventional approach handles the task and what the project adds.

The section should leave the audience able to explain the basic project idea in their own words.

### 3 Problem statement

Identify the specific issue that motivated the work.

Prepare a small set of concrete problems, the people or processes affected and the consequences. Explain the gap the project addresses and state the main objective. For a research study, state the research questions here or immediately afterward.

Use precise claims that the rest of the presentation can address with implementation or evidence.

### 4 Literature review

Show how earlier work informs the approach and motivates the study.

For each selected paper, record the following information.

| Field | Information to prepare |
| --- | --- |
| Paper | Title, authors and year |
| Problem | The question the paper addresses |
| Method | The approach relevant to your project |
| Evidence | The main result that matters for your work |
| Remaining gap | A boundary or open question relevant to the study |
| Connection | How your project uses or investigates that idea |

End the review by explaining how the selected work leads to your own objective. Support claims about novelty with the literature actually reviewed.

### 5 Dataset overview

Explain what the system learns from or what the experiment evaluates.

Prepare dataset names and sources, retained sample counts, input fields and target answers or labels. Explain relevant distributions, filtering, preprocessing and quality checks. Give one representative example when it helps the audience understand the task.

For multiple datasets, describe their different roles. Distinguish the source dataset's full size from the smaller sample used in the project.

### 6 Framework or methodology

Present the main stages of the work at a level the panel can follow.

For each phase, explain its input, action and output. Name the main technique or tool when it helps explain the implementation. Show how the stages collectively address the objective.

Use completed-work language for implemented stages and label proposed extensions according to their status.

### 7 System architecture

Explain how the implementation is organised.

Identify the main modules, services, model runtimes, storage and interface. Describe what moves between them and where important artifacts are saved. The architecture should let the audience connect the research method to the actual code or application.

For an experimental project, include the path from frozen input to model request, saved response, extraction and analysis.

### 8 Execution workflow

Walk through one complete use case or experimental item.

Explain the order of operations, what each component receives and produces, where decisions occur and how failures are handled. Describe parallel execution or review steps if the implementation uses them.

In the source project this section explains the agents. In another project it can explain the evaluation workflow, processing pipeline or model interaction sequence. Choose a title that names the actual workflow.

### 9 Algorithm or experimental procedure

Describe the method precisely enough for a technical audience to follow.

Prepare the required inputs, essential steps, decisions and outputs. Include an eligibility rule, stopping rule, retry condition or aggregation rule where it affects the result.

For a research benchmark, this section can describe how conditions are constructed, how responses are paired, which outcomes qualify and how the statistics are calculated. Use a novelty claim when the contribution supports it.

### 10 Implemented solution

Bring the implementation together and explain what the finished project delivers.

Summarise the working capabilities and connect them to the original problems or research questions. Identify the main outputs, such as a benchmark, evaluation runner, results dashboard or downloadable artifacts.

This section should explain the overall outcome without repeating every stage already covered in the methodology.

### 11 Project demonstration

Show one coherent interaction or evidence trail.

Prepare a starting input, the visible processing steps, the result and a short explanation of what that result demonstrates. Keep access links available. A recorded walkthrough or saved outputs can support a demonstration when live execution depends on external services.

For a research project, a useful demonstration traces one question through an intervention, model response, extraction decision and the resulting metric contribution.

### 12 Results and validation

Present the measured evidence and explain how to read it.

Prepare the primary metrics, sample counts and denominators, relevant comparisons and statistical uncertainty. For each figure or table, state the question it answers and the finding supported by the observations.

Describe excluded or unresolved outcomes when they affect the denominator. Explain the validation procedure and distinguish the measured result from the interpretation.

A detailed study can use several consecutive results slides while retaining this position in the overall sequence.

### 13 Contributions

Explain what the completed work contributes.

Identify the benchmark, method, implementation, evidence or reusable artifact that the team produced. Connect each contribution to a result or concrete deliverable.

Use specific wording such as “a paired evaluation pipeline with saved prompt and response provenance” when that describes the work. Distinguish an implementation contribution from a claim that a method is new to the research literature.

### 14 Limitations and future directions

Explain the scope of the evidence and the changes that would extend it.

Prepare the relevant data, design, model or deployment constraints and describe their effect on the conclusions. Where appropriate, connect a limitation to a practical follow-up experiment or engineering change.

Choose the items that materially affect how the panel should interpret the project.

### 15 Conclusion

Return to the original objective and state what the work established.

Summarise the principal finding or working outcome, the evidence supporting it and the overall contribution. If the source-inspired “Conclusion and Future Work” title is used, reserve the future-work portion for a short synthesis of the preceding discussion.

The final technical statement should be understandable without introducing another method, metric or result.

### 16 References

List the sources actually cited.

Include relevant research papers, dataset sources, official model or tool documentation and any externally sourced factual claims used in the presentation. Keep citation identifiers consistent with their use in earlier sections.

### 17 Questions and discussion

Close the presentation and provide a route back to the work.

Include a brief closing line, team details if needed and useful links to the repository, application or report.

## Fillable planning sheet

Complete this sheet before writing the slides.

| Section | Your project content |
| --- | --- |
| Title | [Full project title, team and evaluation context] |
| Introduction | [Essential background and central project idea] |
| Problem statement | [Specific problem, objective and research questions] |
| Literature review | [Relevant papers and the gap motivating the work] |
| Dataset overview | [Sources, samples, examples and quality checks] |
| Framework | [Main phases and the output of each phase] |
| Architecture | [Modules, services, storage and data flow] |
| Workflow | [One item or interaction through the full process] |
| Algorithm | [Inputs, steps, rules and outputs] |
| Implemented solution | [Completed capabilities and deliverables] |
| Demo | [One coherent walkthrough and access links] |
| Results | [Metrics, figures, denominators and interpretation] |
| Contributions | [What the project adds and the evidence for it] |
| Limitations and future directions | [Scope constraints and relevant extensions] |
| Conclusion | [Objective answered and central finding] |
| References | [Sources cited in the presentation] |
| Discussion | [Closing line and project links] |

## Adapting the length

The reference contains 17 slides. The topic sequence is reusable even when the allotted presentation time requires a different slide count.

For a shorter presentation, combine closely related sections such as architecture and workflow, or implemented solution and demonstration. For a study with substantial evidence, expand the results into separate slides for the primary outcome, model comparisons and sensitivity checks. Keep the overall progression understandable as the detail expands.

## Using this outline with the CoT project

The existing [presentation design specification](PRESENTATION_TEMPLATE.md) captures the mid-sem deck's appearance. This document supplies the sequence inspired by the previous-semester presentation.

For the CoT study, the framework section can follow the four completed phases. The workflow can trace one question through all conditions and saved responses. The algorithm can explain eligibility and paired analysis. The results section can expand to cover intervention effects, quantization comparisons and task sensitivity.

## Reusable request for a future presentation

> Create an academic project presentation using PRESENTATION_CONTENT_FORMAT.md as the guide to topic order. Begin with the introduction and problem, establish the literature and dataset context, explain the methodology, architecture, workflow and algorithm, then show the implemented solution, demonstration and results. Close with contributions, the scope of the conclusions, references and questions. Adapt the number of slides to the requested duration and depth. Use the separately supplied visual design reference. Explain each result in plain language and base empirical claims on the project's recorded evidence.
