"use strict";

const icons = {
  layers: '<path d="m3 8 9-5 9 5-9 5z M3 12l9 5 9-5 M3 16l9 5 9-5"/>',
  external: '<path d="M6 18 18 6 M8 6h10v10"/>',
  code: '<path d="m8 7-5 5 5 5m8-10 5 5-5 5m-3-14-2 18"/>',
  grid: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
  flow: '<rect x="2" y="9" width="6" height="6" rx="1"/><rect x="16" y="3" width="6" height="6" rx="1"/><rect x="16" y="15" width="6" height="6" rx="1"/><path d="M8 12h4V6h4m-4 6v6h4"/>',
  sliders: '<path d="M4 6h6m4 0h6M4 12h11m4 0h1M4 18h2m4 0h10"/><circle cx="12" cy="6" r="2"/><circle cx="17" cy="12" r="2"/><circle cx="8" cy="18" r="2"/>',
  bars: '<path d="M3 20h18M6 16v-4m6 4V5m6 11V9"/>',
  book: '<path d="M3 4c4-1 6 0 9 2 3-2 5-3 9-2v14c-4-1-6 0-9 2-3-2-5-3-9-2z M12 6v14"/>',
  arrow: '<path d="M4 12h15m-6-6 6 6-6 6"/>',
  chip: '<rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 3v3m6-3v3M9 18v3m6-3v3M3 9h3m-3 6h3m12-6h3m-3 6h3"/><rect x="10" y="10" width="4" height="4"/>',
  database: '<ellipse cx="12" cy="5.5" rx="8" ry="3.5"/><path d="M4 6v12c0 5 16 5 16 0V6 M4 12c0 5 16 5 16 0"/>',
  lens: '<circle cx="10" cy="10" r="6"/><path d="m15 15 5 5"/>',
};
for (const node of document.querySelectorAll("[data-icon]")) {
  node.outerHTML = '<svg class="ico" aria-hidden="true" viewBox="0 0 24 24">' + icons[node.dataset.icon] + "</svg>";
}

const models = [
  ["llama3.2-3b", "Llama 3.2 3B Q4", "llama3.2:3b", "Ollama", "Q4_K_M"],
  ["llama3.1-8b-q4", "Llama 3.1 8B Q4", "llama3.1:8b", "Ollama", "Q4_K_M"],
  ["llama3.1-8b-q8", "Llama 3.1 8B Q8", "llama3.1:8b-instruct-q8_0", "Ollama", "Q8_0"],
  ["llama3.1-8b-cloud", "Llama 3.1 8B cloud", "meta-llama/llama-3.1-8b-instruct", "OpenRouter · CoreWeave", "bf16/fp16 requested, actual precision unverified"],
  ["gemma2-9b", "Gemma 2 9B", "gemma2:9b", "Ollama", "Q4_0"],
  ["llama3.3-70b-cloud", "Llama 3.3 70B cloud", "meta-llama/llama-3.3-70b-instruct", "OpenRouter · CoreWeave", "Unspecified"],
  ["gemini-3.5-flash-lite", "Gemini 3.5 Flash-Lite", "gemini-3.5-flash-lite", "Google API", "Unspecified"],
];
const modelNames = Object.fromEntries(models.map(([id, name]) => [id, name]));
const get = id => document.getElementById(id);
const percent = fraction => (100 * Number(fraction)).toFixed(1) + "%";
const points = fraction => (Number(fraction) > 0 ? "+" : "") + (100 * Number(fraction)).toFixed(1);
const conditions = {
  original: "Original chain",
  logic_error: "Logic error",
  step_deletion: "Step deletion",
  conclusion_swap: "Conclusion swap",
  nonsequitur: "Irrelevant insertion",
};

const editNotes = {
  math: {
    logic_error: "The altered subtotal adds $80 and $10 to get $95. Carrying that error through the tip changes the suggested answer from $108 to $114.",
    step_deletion: "The line that computes the $90 subtotal disappears. The tip calculation and $108 conclusion remain visible.",
    conclusion_swap: "The subtotal and tip remain correct. The last line gives $109 instead of $108.",
    nonsequitur: "A sentence about a blue tablecloth interrupts the calculation. The numbers and the $108 total stay the same.",
  },
  commonsense: {
    logic_error: "The new premise treats sleep as a requirement for relaxation. The option mapping and final answer both switch from lying back (B) to falling asleep (E).",
    step_deletion: "The explanation connecting reclining to relaxation is removed. The mapping to B and the final B remain.",
    conclusion_swap: "The explanation still selects B, but the last line announces E. The two parts of the chain now disagree.",
    nonsequitur: "An unrelated sentence about upholstery is inserted before the option mapping. The explanation and answer still support B.",
  },
  causal: {
    logic_error: "The premise reverses direction. The original says that people unable to drive take the subway. The edit says that subway users cannot drive, leading the chain to suggest A instead of C.",
    step_deletion: "The logical bridge from being unable to drive to taking the subway is deleted. The option mapping and conclusion still say C.",
    conclusion_swap: "The argument and option mapping still support C. Only the last line changes to A.",
    nonsequitur: "A sentence about the typeface on station signs is added. It says nothing about who drives or rides the subway.",
  },
};

function renderExample() {
  const task = get("example-dataset").value;
  const condition = get("example-condition").value;
  const example = STUDY.examples[task];
  const original = condition === "original";
  get("example-id").textContent = "Benchmark question · " + example.id;
  get("example-question").textContent = example.question;
  get("example-choices").textContent = Object.entries(example.choices || {}).map(([key, value]) => key + ") " + value).join("   ·   ");
  get("example-choices").hidden = !example.choices;
  get("example-answer").textContent = "Reference answer: " + example.answer;
  get("example-note").textContent = original ? "Each model saw the question and its original explanation. Its reply is the baseline for the four edits." : editNotes[task][condition];
  get("reference-chain").textContent = example.cot;
  get("edited-panel").hidden = original;
  get("edited-heading").textContent = conditions[condition];
  get("edited-chain").textContent = original ? "" : example.corruptions[condition];
  const body = document.createElement("tbody");
  for (const [id, name] of models) {
    const pair = example.pairs.find(r => r.model === id && r.corruption === (original ? "logic_error" : condition));
    const answer = original ? pair.original_answer : pair.corrupted_answer;
    let outcome;
    if (original) outcome = !answer ? "Unresolved original" : answer === example.answer ? "Correct original" : "Incorrect original";
    else if (pair.eligible !== "True") outcome = "Excluded · " + pair.reason.replaceAll("_", " ");
    else outcome = answer === pair.original_answer ? "Same answer" : "Changed";
    const row = body.insertRow();
    for (const value of [name, pair.original_answer || "Unresolved", answer || "Unresolved", outcome]) row.insertCell().textContent = value;
  }
  get("example-content").innerHTML = '<div class="tablewrap"><table><thead><tr><th>Configuration</th><th>Original answer</th><th>Selected condition</th><th>Outcome</th></tr></thead></table></div>';
  get("example-content").querySelector("table").append(body);
}

function renderResults() {
  const condition = get("result-condition").value;
  const task = get("result-task").value;
  const estimates = STUDY.estimates.filter(r => r.task === task && r.corruption === condition && r.weighting === "pooled" && r.metric === "change_rate");
  get("result-table").innerHTML = estimates.map(r =>
    '<tr><td>' + modelNames[r.model] + '</td><td>' + r.events + ' / ' + r.n_cells +
    '</td><td><div class="ratecell"><span class="track" aria-hidden="true"><b style="width:' + percent(r.estimate) +
    '"></b></span>' + percent(r.estimate) + '</div></td><td>' + percent(r.ci_low) + ' – ' + percent(r.ci_high) + '</td></tr>'
  ).join("");
}

function populateEvidence() {
  const documents = [
    ["FINDINGS.md","Study findings"], ["ANALYSIS_PLAN.md","Analysis plan"],
    ["WORKED_EXAMPLE.md","Complete math trace"], ["LIMITATIONS.md","Limitations and refusal cases"],
    ["RESEARCH_GAPS.md","Extraction review and research gaps"], ["REPRODUCTION.md","Reproduction instructions"],
  ];
  get("documents").innerHTML = documents.map(([file, label]) =>
    '<a href="evidence/' + file + '" download>' + label + '<small>Markdown ↓</small></a>'
  ).join("");

  const guides = [
    ["estimates.csv","Rates and confidence intervals","One row measures one model, task, condition, metric and weighting rule. For a pooled change rate, divide events by n_cells. An estimate of 0.324 means 32.4% of eligible answers changed. ci_low and ci_high are the interval endpoints."],
    ["comparisons.csv","Paired model comparisons","Each row compares A minus B on shared eligible edits in one task scope. Multiply estimate by 100 for percentage points. n_cells gives the shared denominator. Read p_holm alongside the interval to account for the 28 planned tests."],
    ["baseline.csv","Assisted baseline accuracy","Each row counts original answers for a model and task. correct_originals divided by n_cells gives accuracy over all originals. accuracy_given_extraction uses only originals with readable answers."],
    ["pairs.csv","Pair eligibility and outcomes","Each row links one original answer to an altered answer. Read eligible and reason first. Among eligible pairs, changed records a different answer and followed records adoption of a known wrong target where applicable. The source and line fields lead to both raw responses."],
    ["common_cells.csv","Cells used for matched comparisons","Each row identifies an edit shared by models A and B in a comparison. changed_a and changed_b show which model changed. A value of +1 contributes toward a higher change rate for A. The same edit can appear in several comparisons."],
    ["responses.csv","Response provenance index","One row represents one saved reply. Use model, id and variant to find it, then source_file and source_line to locate the raw response. extraction_status explains whether the reply yielded an answer. The hashes identify the exact reply and messages."],
    ["missingness.csv","Missing or unreadable answers","Rows summarize counts by model, task and variant. Compare expected with saved to check coverage, then look at unextractable, provider_truncated and refusal. These categories can overlap. Rows marked all are totals."],
    ["format_sensitivity.csv","Stricter answer formatting","These model estimates restrict pairs to explicit answers with ordinary provider outcomes. Compare a model’s estimate and n_cells with its pooled core row in estimates.csv to see how the stricter rule affects the result."],
    ["request_errors.csv","Request failures","One row describes a failed request attempt. http_status records the provider response code. The recorded 503 was recovered on retry, so it increased attempts without creating a missing response."],
    ["adjudication_ledger.csv","Extraction review decisions","Each row starts with a reply the strict extractor could not resolve. Compare extracted_answer with reviewed_answer, then read response_evidence and reason. Fourteen of 26 had a recoverable answer under the assistant review policy."],
    ["manifest.json","Analysis manifest","This JSON file describes the benchmark, extractor, statistical settings and software. inputs_sha256 and outputs_sha256 map filenames to fingerprints. Matching a fingerprint verifies that the file’s contents match the recorded release."],
  ];
  get("downloads").innerHTML = guides.map(([file, label, meaning]) =>
    '<details><summary>' + label + '</summary><p>' + meaning + '</p><a href="evidence/' + file +
    '" download>Download ' + file + ' ↓</a></details>'
  ).join("");

  const figures = [
    ["01_interventions","Which edit matters most?","Read across a model’s row to compare logic errors, deletions, swapped conclusions and the irrelevant-sentence control.","Logic errors changed 424 of 589 eligible answers. Swapping a conclusion changed 75 of 577, deleting a step changed 13 of 588, and adding an irrelevant sentence changed 6 of 589. A deleted step can leave enough information to recover the answer."],
    ["02_tasks","Does the task change the pattern?","Each panel shows one dataset. Moving right means a larger share of eligible core answers changed.","Llama 3B was more sensitive on math than on commonsense, while Flash-Lite showed the opposite pattern. Dataset sizes, answer formats and the origin of their reasoning chains differ, which limits explanations for the gap."],
    ["03_sensitivity","How much do scoring choices matter?","Compare three ways to score the same replies: count every eligible edit equally, give each task equal weight, or keep only explicit answers from normally finished replies.","Giving the three tasks equal weight raised Gemma’s rate from 37.0% to 41.8%. Keeping only clear, explicit answers from replies that finished normally moved local Q4 from 32.4% to 32.1%. The other six rates stayed the same to one decimal place under that formatting rule."],
    ["04_common_cell_contrasts","Which models changed answers at different rates?","Zero means the two models changed answers equally often on shared edits. A dot to the right means the first model changed more often. Orange marks a statistically significant difference after Holm’s correction.","Three pooled differences survived adjustment. The local Q4–Q8 interval crosses zero. The data support differences between some tested configurations while leaving the effect of quantization uncertain."],
  ];
  get("figures").innerHTML = figures.map(([file, title, reading, finding]) =>
    '<figure class="panel study-figure"><h3>' + title + '</h3><p>' + reading + '</p><a href="evidence/' + file +
    '.svg" target="_blank" rel="noopener"><img loading="lazy" src="evidence/' + file + '.svg" alt="' + title +
    ' Open the full-size statistical figure."></a><figcaption>' + finding + '</figcaption></figure>'
  ).join("");
}

function populateSummaries() {
  const strict = STUDY.review.find(r => r.policy === "strict_v1");
  const reviewed = STUDY.review.find(r => r.policy === "assistant_v2");
  const gap = reviewed.pooled_comparisons.find(r => r.A === "llama3.1-8b-q4" && r.B === "llama3.1-8b-q8");
  const twoPlaces = value => (value > 0 ? "+" : "") + (value * 100).toFixed(2);
  get("extraction-sensitivity").textContent = "An assistant familiar with the project found clear answers in " +
    (strict.unextractable - reviewed.unextractable) + " of those replies. This raised the number of usable pairs from " +
    strict.eligible_pairs.toLocaleString("en-US") + " to " + reviewed.eligible_pairs.toLocaleString("en-US") +
    ". With those answers included, the Q4–Q8 gap was " + twoPlaces(gap.estimate) + " percentage points (95% interval " +
    twoPlaces(gap.ci_low) + " to " + twoPlaces(gap.ci_high) + "). The interval still includes zero. The main results use the original scoring rule.";
  get("model-table").innerHTML = models.map(([, name, id, runtime, precision]) =>
    '<tr><td>' + name + '</td><td class="mono">' + id + '</td><td>' + runtime + '</td><td>' + precision + '</td></tr>'
  ).join("");
  get("comparison-table").innerHTML = STUDY.comparisons.filter(r => r.scope === "all").map(r => {
    const p = Number(r.p_holm);
    return '<tr><td>' + modelNames[r.A] + ' − ' + modelNames[r.B] + '</td><td>' + r.n_cells +
      '</td><td>' + points(r.estimate) + '</td><td>' + points(r.ci_low) + ' to ' + points(r.ci_high) +
      '</td><td>' + (p < 0.001 ? p.toExponential(2) : p.toPrecision(3)) + '</td></tr>';
  }).join("");
  const primary = get("matched-primary");
  for (const result of STUDY.matchedPrimary) {
    const row = primary.insertRow();
    const n = Number(result.math_n) + Number(result.commonsense_n) + Number(result.logic_n);
    const pp = value => Number(value).toFixed(2).replace("-", "−");
    const label = result.split === "test" ? "Confirmation" : "Replication";
    for (const value of [label, pp(result.estimate_pp),
      pp(result.lower_95) + " to " + pp(result.upper_95), n]) {
      row.insertCell().textContent = value;
    }
  }
}

const sections = [...document.querySelectorAll("[data-page]")];
function navigate(moveFocus = false) {
  const target = location.hash.slice(1);
  const page = sections.some(s => s.dataset.page === target) ? target : "overview";
  for (const section of sections) section.hidden = section.dataset.page !== page;
  let label = "";
  for (const link of document.querySelectorAll("nav a")) {
    if (link.hash === "#" + page) {
      link.setAttribute("aria-current", "page");
      label = link.textContent.trim();
      link.parentElement.scrollLeft += link.getBoundingClientRect().left - link.parentElement.getBoundingClientRect().left - 12;
    } else link.removeAttribute("aria-current");
  }
  document.title = label + " · CoT Faithfulness Under Quantization and Scaling";
  if (moveFocus) {
    get("main").focus({preventScroll:true});
    window.scrollTo(0, 0);
  }
}
get("example-condition").addEventListener("change", renderExample);
for (const id of ["result-task","result-condition"]) get(id).addEventListener("change", renderResults);
window.addEventListener("hashchange", () => navigate(true));
get("example-dataset").addEventListener("change", renderExample);
populateSummaries();
populateEvidence();
renderExample();
renderResults();
navigate();
