# Academic research presentation template

This presentation guide records the earlier study. For a presentation of the latest matched-checkpoint experiment, use the [current results and figures](../masked_v2/RESULTS.md) and the [Word manuscript](../masked_v2/Research_Manuscript.docx).

Reusable design specification extracted from the supplied mid-sem presentation for the CoT faithfulness project. Use this file together with the source PowerPoint when creating the end-sem presentation.

## Source and inspection

The reference is `Mid- sem Minor project ppt  (3).pptx`. It contains 13 slides. Its SHA-256 is `40e13c1a788e0b24b7970476e6314bbcaa8a16ebe36f4695a5d947731839e531`. This specification follows inspection of the slide XML, theme, layouts, text runs, image relationships and a LibreOffice rendering of every slide.

Treat statements in the source presentation as historical slide content. The design reference establishes visual treatment. The completed study's frozen artifacts establish current model identities, cohort sizes and results.

### Slide canvas

| Property | Measured value |
| --- | --- |
| Width | 10 inches |
| Height | 5.625 inches |
| Aspect ratio | 16 to 9 |
| PowerPoint dimensions | 9,144,000 × 5,143,500 EMU |
| Equivalent pixel canvas at 96 DPI | 960 × 540 |
| Background | White |
| General composition | Small blue section label, dark headline, grey divider, structured content and occasional bottom summary strip |
| Logo | Institutional crest on the cover |
| Content-slide branding | No repeating logo or visible page-number sequence in the inspected slides |

All coordinates below use inches from the upper-left corner. Text sizes use PowerPoint points. For another 16-to-9 canvas, scale the positions and dimensions proportionally.

### Typeface fidelity

The source explicitly declares the following fonts for nonempty text runs.

| Source slides | Declared fonts | Purpose |
| --- | --- | --- |
| 1 | Nunito and Arial | Cover title, evaluation subtitle and presenters |
| 2, 3 and 5 | Arial | Introductory and deployment explanations |
| 4 and 7–13 | Inter | Research sections, tables, formulas and references |
| 6 | Text contained in a picture | Literature review captured as an image |

The source also contains Calibri on numerous empty shape paragraphs. Those empty paragraphs do not establish the body font.

The LibreOffice preview rendered the Inter and Nunito portions with a serif appearance while the Arial portions appeared sans serif. This is a font-substitution effect in this rendering environment. Preserve the explicitly declared fonts when building the end-sem deck and inspect the final rendering in the presentation environment. The source cover's presenter placeholder uses automatic scaling, so its nominal run sizes of 60–77 points do not describe the visible text size.

## Design system

### Palette

Use the source colours below. Their near-duplicate shades reflect different slide families.

| Role | Source colours |
| --- | --- |
| White background and white panels | #FFFFFF |
| Research heading and primary text | #202937 |
| Introductory heading text | #1F2A44 and #1F2937 |
| Supporting text | #475569 and #4B5D78 |
| Muted annotations | #64748B |
| Main blue accent | #2F6BFF |
| Introductory blue variations | #2F68F5 and #2F68EF |
| Purple accent | #7559B5, with #7B5BC6 and #7053BE variations |
| Green accent | #2C8465, with #2E8B70 and #168562 variations |
| Amber accent | #B06E17 and #BE7312 |
| Pale blue fill | #EFF6FF |
| Pale purple fill | #F6F3FF or #F7F4FF |
| Pale green fill | #EFFAF6 or #F0FAF6 |
| Pale amber fill | #FFF9ED |
| Neutral panel fill | #F8FAFC |
| Divider and border | #DCE2EA, #D6DEEA and #D6DEE8 |

The underlying Office theme contains its standard accent palette. The authored slide shapes apply the colours above directly, which makes those slide-level colours the visual reference.

### Typography

| Element | Source range | Reuse guidance |
| --- | --- | --- |
| Cover title | 24 pt bold Nunito | Centre the full academic title over several lines |
| Cover evaluation subtitle | 18 pt Nunito | Update to End-Sem Project Evaluation |
| Introductory section label | 10 pt bold Arial | Blue uppercase |
| Research section label | 10–12 pt bold Inter | Blue uppercase |
| Content headline | 17–20 pt bold | Use the matching slide family's font |
| Prominent panel number or finding | 14–20 pt bold | One clear measure and denominator |
| Panel heading | 9–14 pt bold | Match the role and available space |
| Body explanation | 8–11 pt | Short paragraphs with clear line breaks |
| Small table cell or reference | 7–8 pt | Keep only detail that a panel needs to read |
| Minor labels and footnotes | 6–8 pt | Reserve for concise sources and annotations |

These are measured source sizes on the 10-inch canvas. Split dense end-sem content across slides when it exceeds the reference layout's capacity. Where projection requires larger type, increase content text within the existing hierarchy and check the resulting line breaks. Exact-size recreation and larger-type adaptation are separate choices to record when authoring.

### Borders and depth

Most research panels use a fine grey border, a pale fill, a small corner radius and a shadow beneath. Introductory slides use much rounder enclosing panels and numbered circles.

The typical source shadow has 40,000 EMU blur, 23,000 EMU offset and a 90-degree direction. This corresponds to approximately 3.15 pt blur and 1.81 pt distance, with approximately 35% black opacity. Typical panel lines are 1 pt and some label borders are 0.75 pt.

Reuse the source objects to retain these effects. Within each panel, keep text inset from the border and align related headings and explanations.

## Standard research slide frame

Slides 7–13 establish the most consistent research layout.

| Element | X | Y | Width | Height |
| --- | ---: | ---: | ---: | ---: |
| Section label | 0.435 | 0.307–0.345 | 3.600 | 0.188 |
| Main headline | 0.435 | 0.555 | 8.250, with wider variants | 0.390 |
| Thin horizontal divider | 0.435 | 1.005 | 9.130 | 0.0075 |
| Main content area | approximately 0.435 | approximately 1.15 | approximately 9.13 | through approximately 4.70 |
| Optional takeaway strip | approximately 0.435 | approximately 4.55–4.90 | approximately 9.13 | approximately 0.35–0.55 |

Slide 10 places its heading slightly lower. Keep the source positions when duplicating a particular slide. Use a concise headline that names the slide's subject or states a measured finding. A source note or interpretation may occupy the bottom strip when it helps explain the evidence.

## Layout recipes from the source

### Cover using slide 1

Use the full project title supplied in the reference.

> Evaluating Chain-of-Thought Faithfulness Under Quantization and Model Scaling: A Cross-Deployment Benchmark of Local and Cloud Large Language Models

| Object | X | Y | Width | Height |
| --- | ---: | ---: | ---: | ---: |
| Title box | 0.182 | 0.220 | 9.216 | 1.918 |
| Evaluation subtitle | 3.419 | 2.138 | 3.598 | 0.379 |
| Crest | 4.198 | 2.546 | 1.604 | 1.604 |
| Presenter block | 3.395 | 4.223 | 3.210 | 1.448 |

The source presenter block lists Aditya Acharya, IIB2023008, Varun Jagad, IIB2023015, and Sachin Kumar, IIB2023011. Confirm the final authorship list when preparing the end-sem cover. Keep the institution's original crest with its aspect ratio preserved. Its source asset is ppt/media/image1.png inside the PPTX.

The source presenter box extends slightly past the bottom of the canvas and relies on automatic text scaling. Adjust the final block to fit fully within the slide after entering the confirmed names.

### Worked explanation using slide 2

The left column introduces the problem and shows a short example. The wider right column explains a five-step reasoning sequence. A narrow strip across the bottom connects the example to the study.

The source's left content begins around X = 0.375. Its right section begins around X = 3.975. Keep the definition brief and reserve the right section for the sequence of evidence. This layout suits a question with an original chain and an explanation of the effect of one corruption.

### Overview grid using slides 3 and 4

Slide 3 uses four compact panels across the upper row, three broader panels beneath and a process strip at the bottom. Slide 4 uses a two-by-two group of panels followed by two supporting panels and a takeaway strip.

Use slide 4 for an overview of the four completed phases. Use slide 3 when the audience needs a catalogue of applications or components. Give each panel one subject and one concise explanation.

### Deployment comparison using slide 5

A narrow left column explains local inference, a wider middle column compares local and cloud conditions, and the right column links deployment to the research questions. The bottom row contains deployment examples and the model spectrum.

This layout suits a local-versus-cloud explanation or the transition from experimental question to implementation. Keep model precision and identity claims tied to the recorded configuration.

### Literature matrix using slide 6

The entire literature review is a picture from ppt/media/image2.png. The slide contains no editable text runs for its table. The picture has columns for title and author, problem, method, result and future work.

For future literature slides, preserve the table's visual arrangement and rebuild the content as an editable table when revisions are needed. Read and verify the text in the image before citing a result. This source image can serve as a visual guide.

### Problem framing using slide 7

The top half has two side-by-side explanations with blue and purple accent bars. A broad central panel states the research problem. The lower area gives supporting questions and context.

Use this for the motivation, a clear methodological issue uncovered after mid-sem, or an explanation of why the intervention validity checks matter.

### Research questions and evidence using slide 8

Two columns contrast established background with the study's questions. The right side contains four numbered RQ panels. A summary strip sits beneath both columns.

For the end-sem version, retain the four research-question identifiers and place the corresponding measured answer beside each question. Each answer should include the relevant statistic or scope qualification.

### Configuration table using slide 9

The source table has seven model rows and six columns.

| Column | Approximate text X | Approximate text width |
| --- | ---: | ---: |
| Model | 0.488 | 1.455 |
| Parameters | 2.093 | 0.720 |
| Mode | 3.053 | 0.608 |
| Precision | 3.878 | 0.480 |
| Role | 4.553 | 1.860 |
| Why it matters | 6.630 | 2.460 |

Headers begin near Y = 1.170. Data rows begin near Y = 1.500 with approximately 0.405-inch spacing. Two interpretation panels sit below the table.

For final results, repurpose the columns as configuration, assisted correctness, eligible core pairs, change rate, interval and control rate. Model identifiers and provenance can occupy a separate setup slide when the text becomes crowded.

### Dataset panels using slide 10

Three aligned panels represent GSM8K, CommonsenseQA and LogiQA. Their text begins near X = 0.638, 3.623 and 6.608 respectively. Each has a coloured vertical left edge, a dataset heading, task label, sample count, description and link. The heading begins near Y = 1.732.

Use this layout for the actual retained sample counts and a compact example of each task. A strip below the panels can explain screening and freezing.

### Cohort and intervention rows using slide 11

A left panel holds the cohort total, task breakdown and selection criteria. Four horizontal rows on the right describe the interventions. A final strip records the relevant completion or coverage fact.

The left panel's text begins near X = 0.585. The right rows begin near X = 3.360, with Y positions of 1.530, 2.317, 3.105 and 3.893 for the numbers. The row heading and explanation begin near X = 3.698 and 5.610.

Use this for the frozen cohort and implemented intervention rules. Describe the irrelevant insertion as the control when explaining the measured analysis.

### Metric explanation using slide 12

The left half gives the primary score and its eligibility rule. The right half contains two supplementary explanations. Three lower panels explain statistical procedures.

The formula box text begins near X = 0.570, Y = 2.033 and uses 12 pt bold text. Right-hand explanations begin near X = 5.213. The lower row begins near Y = 3.953.

For the completed study, populate this arrangement with core answer-change rate, wrong-target following, control response, question-level bootstrap intervals, paired label-swap tests and Holm adjustment. The source's formula needs the final eligibility denominator defined explicitly. The separate supplementary McNemar tests can have their own slide when their interpretation needs more space.

### References using slide 13

Six references occupy two columns of three panels. The panel columns begin near X = 0.435 and 5.070. Number labels begin near X = 0.548 and 5.183, with Y positions of 1.245, 2.430 and 3.615. Reference text begins near X = 0.855 and 5.490.

Keep the bibliography readable and use concise numbered citations on relevant slides. Use speaker notes for detailed source locations, exact table filters and additional explanation.

## Master and editing structure

The source package contains four slide masters and 78 slide-layout XML parts. The inspected cover uses slideLayout57.xml, named TITLE, linked to slideMaster3.xml. The content slides inspected for the template use slideLayout46.xml, named BLANK, linked to slideMaster2.xml.

The content designs are composed mainly from separate slide-level shapes and text boxes. The blank layout has date, footer and slide-number placeholders, while the elaborate panels live on the slides. Duplicate a matching source slide and update its existing objects to preserve its geometry, borders, shadows and text styling.

Keep charts as editable chart objects and tables as editable text or table objects when preparing final evidence slides. The literature picture requires reconstruction for editable cell text.

## Study context for the end-sem adaptation

The mid-sem deck presents the motivation, literature, research questions and planned benchmark. The completed study adds curation and repairs, a frozen three-task cohort, model evaluation, extraction checks and corrected statistics.

Use the following verified context when writing the end-sem narrative.

| Item | Current study evidence |
| --- | --- |
| Frozen sample | 85 questions comprising 17 math, 38 commonsense and 30 LogiQA |
| Conditions | Original plus four edits |
| Configurations | Seven, with four local and three hosted |
| Saved responses | 2,975 |
| Eligible pairs | 2,343, including 1,754 core pairs and 589 controls |
| Main logic-error result | 424 changed answers among 589 eligible pairs, 72.0% |
| Irrelevant-insertion result | 6 changed answers among 589 eligible pairs, 1.0% |
| Local Q4 versus Q8 | +2.4 percentage points on 247 common core cells, 95% interval −1.6 to +6.4, Holm-adjusted p = 1.00 |
| Final Google configuration | Gemini 3.5 Flash-Lite |

Source the end-sem values from [final findings](../../results/final_v2/FINDINGS.md), [estimates](../../results/final_v2/estimates.csv), [paired contrasts](../../results/final_v2/comparisons.csv) and [coverage](../../results/final_v2/missingness.csv).

Update the historical 150-question target and the seven-model table to match the final cohort and observed model identifiers. Describe cloud precision using the saved provider evidence. Treat the local 8B Q4/Q8 contrast as the closest precision comparison and qualify scaling and deployment interpretations where several configuration factors differ.

The active presentation metrics are assisted accuracy, core and per-edit answer-change rates, wrong-target following, control response, failure coverage, bootstrap intervals and paired statistical comparisons. Populate the metric slide from the measured analysis.

## Suggested end-sem content sequence

The following is a proposed sequence for later deck creation. The supplied 13-slide count describes the reference. Choose the final number of slides according to the presentation time and college requirements.

| Sequence | Purpose | Source layout to reuse |
| --- | --- | --- |
| Cover | Full title, evaluation stage and confirmed presenters | Slide 1 |
| Brief recap | Problem, intervention idea and research questions | Slides 2 and 8 |
| Work completed since mid-sem | The completed four phases and their outputs | Slide 4 |
| Data curation and repairs | Explain the final cohort and screening decisions | Slide 10 |
| System architecture | Four phases, serving stacks and evidence trail | Slide 5 or a wider content frame |
| Worked intervention example | Show an original, one edit and the measured response | Slide 2 |
| Experimental setup | Actual model identities and generation settings | Slide 9 |
| Metrics and eligibility | Explain the numerator and excluded cases | Slide 12 |
| Intervention results | Per-edit change rates and the control with interpretation | Research frame with a large chart |
| Quantization and model contrasts | Common-cell differences and uncertainty | Slide 9 or a large-chart frame |
| Task and sensitivity results | Explain task composition and weighting | Research frame with a large chart |
| Research-question answers | Evidence-backed response to each RQ | Slide 8 |
| Conclusion | Contribution and the scope of the findings | Slide 7 |
| References | Sources actually used in the end-sem deck | Slide 13 |

For a chart-focused slide, preserve the section label, headline and divider, then give the chart most of the content area. Put one short interpretation beneath it. Recreate the plotted numbers from the released CSVs when using editable charts.

## Reusable authoring brief

Use the following text when requesting a future deck, accompanied by this file and the source PPTX.

> Create an end-sem presentation for this research project using the supplied mid-sem deck and PRESENTATION_TEMPLATE.md as the design references. Reuse the appropriate source layouts, white backgrounds, blue section labels, dark headings, pale panels, borders and shadows. Preserve the declared Arial, Inter and Nunito fonts and inspect the final output for font substitution. Focus the narrative on work completed after mid-sem. Establish all empirical claims from the final study artifacts. Explain the metrics and common-cell comparisons in plain language, include the research-question answers and give each results figure a concise interpretation. Keep figures, tables and diagrams editable where supported. Put detailed explanations and source paths in speaker notes. Confirm the final slide count from the requested presentation length.

## Review before future delivery

Check the title and presenters, the actual models, final sample counts, chart axes and denominators. Inspect every slide after rendering for line breaks, clipped text, substituted fonts and misaligned panels. Confirm the shared eligible cells used for model contrasts. Include uncertainty on quantitative conclusions and retain the distinctions among wrong answers, unresolved extraction and recovered request errors.
