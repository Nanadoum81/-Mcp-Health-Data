"""Build the "Ask the data" page: scripts/build_ask.py -> ask.html

The dashboard shows computed findings; this page lets a visitor ask
their own questions and get answers counted LIVE in the browser from
the real dataset:

  1. Prevalence by factor  — pick a factor, see diabetes prevalence
     for every group of that factor.
  2. Compare two groups    — pick a factor and two groups, see both
     prevalences and the relative risk, with the same "reading"
     sentence the MCP tool returns.
  3. Risk profile          — pick any combination of profile
     attributes, see how many dataset records match and what share
     of them have diabetes (an empirical lookup over real records —
     not a prediction, not medical advice).

How it stays honest and self-contained:

- The full 100,000-record dataset is embedded in the page in a
  compact coded form: for each record, one character per factor
  (the index of that record's group within the factor's label list,
  computed with the dataset module's own ``group_label``) plus one
  character for the outcome. Every analysis this page offers works
  on factor groups, so the coded form is lossless for these tools —
  and every answer is counted from those embedded records by the
  JavaScript engine in the page, in the visitor's browser. No
  server, no network calls, no precomputed answers.
- The JavaScript engine mirrors the Python analysis functions in
  ``datasets/health_diabetes_recent.py`` function for function,
  including Python's round-half-even rounding, so the page and the
  MCP tools return the same numbers (verified by the node-based
  cross-check described in the README).
- No external libraries, no CDN, no web fonts: vanilla JS and a
  system font stack only. The page loads zero external resources.

Run:
    python3 scripts/build_ask.py
Then open ask.html in a browser.
"""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from datasets.health_diabetes_recent import (  # noqa: E402
    FACTORS,
    factor_labels,
    group_label,
    load_rows,
    overview,
)

OUT_PATH = os.path.join(ROOT, "ask.html")

# Factor order in the embedded record string. One character per
# factor (group index), then one character for the outcome.
FACTOR_ORDER = [
    "age_band", "bmi_category", "hba1c_band", "glucose_band",
    "smoking_history", "gender", "hypertension", "heart_disease",
]

FACTOR_PLAIN = {
    "age_band": "Age group",
    "bmi_category": "Body weight (BMI)",
    "hba1c_band": "HbA1c (long-term blood sugar)",
    "glucose_band": "Blood glucose level",
    "smoking_history": "Smoking history",
    "gender": "Gender",
    "hypertension": "High blood pressure",
    "heart_disease": "Heart disease",
}

# Profile factors offered in section 3, in display order. The two
# binary factors are presented as Any / Yes / No in the UI and mapped
# to their group labels by the page script.
PROFILE_FACTORS = [
    "age_band", "bmi_category", "gender", "smoking_history",
    "hypertension", "heart_disease",
]
BINARY_PROFILE_LABELS = {
    "hypertension": ("High blood pressure", "No high blood pressure"),
    "heart_disease": ("Heart disease", "No heart disease"),
}


def encode_records(rows):
    """Encode every record as len(FACTOR_ORDER)+1 characters."""
    label_index = {
        factor: {label: i for i, label in enumerate(factor_labels(factor))}
        for factor in FACTOR_ORDER
    }
    chars = []
    for row in rows:
        if row["diabetes"] is None:
            continue
        for factor in FACTOR_ORDER:
            label = group_label(factor, row)
            chars.append(str(label_index[factor][label]))
        chars.append("1" if row["diabetes"] == 1.0 else "0")
    return "".join(chars)


def build_meta(rows, columns, missing):
    ov = overview(rows, columns, missing)
    return {
        "total": ov["rows"],
        "with_diabetes": ov["records_with_diabetes"],
        "baseline_pct": ov["overall_prevalence_pct"],
        "record_width": len(FACTOR_ORDER) + 1,
        "outcome_index": len(FACTOR_ORDER),
        "factors": [
            {
                "key": factor,
                "plain": FACTOR_PLAIN[factor],
                "labels": factor_labels(factor),
            }
            for factor in FACTOR_ORDER
        ],
        "profile_factors": PROFILE_FACTORS,
        "binary_profile_labels": BINARY_PROFILE_LABELS,
        "disclaimer": ov["disclaimer"],
    }


ENGINE_JS = r"""
// ------------------------------------------------------------------
// Ask-the-data engine: a function-for-function mirror of the Python
// analysis in datasets/health_diabetes_recent.py. Every answer is
// counted live from the embedded records in ASK_DATA.
// ------------------------------------------------------------------
"use strict";

const ASK_N = ASK_META.total;
const ASK_W = ASK_META.record_width;
const ASK_OUTCOME = ASK_META.outcome_index;

// Python's round() is round-half-even; Math.round is round-half-up.
// Mirror Python so this page and the MCP tools agree exactly.
function roundHE(x, digits) {
  const m = Math.pow(10, digits);
  const y = x * m;
  const f = Math.floor(y);
  const diff = y - f;
  let r;
  if (diff > 0.5) r = f + 1;
  else if (diff < 0.5) r = f;
  else r = (f % 2 === 0) ? f : f + 1;
  return r / m;
}

// Format like Python's f"{value:g}" for the magnitudes used here.
function fmtPct(v) {
  return String(parseFloat(v.toFixed(2)));
}

// Format like Python's str(round(x, 3)) for the relative-risk reading.
function fmtRR(v) {
  if (v === null) return "null";
  const s = String(parseFloat(v.toFixed(3)));
  return s.indexOf(".") === -1 ? s + ".0" : s;
}

function codeAt(recordIdx, factorIdx) {
  return ASK_DATA.charCodeAt(recordIdx * ASK_W + factorIdx) - 48;
}

function outcomeAt(recordIdx) {
  return ASK_DATA.charCodeAt(recordIdx * ASK_W + ASK_OUTCOME) - 48;
}

// Mirror of _prevalence(): (records, with_diabetes, prevalence %).
function prevalenceOf(records, withDiabetes) {
  const pct = records ? roundHE(100.0 * withDiabetes / records, 2) : 0.0;
  return { records: records, with_diabetes: withDiabetes, prevalence_pct: pct };
}

// Mirror of prevalence_by().
function prevalenceBy(factorIdx) {
  const labels = ASK_META.factors[factorIdx].labels;
  const counts = labels.map(() => ({ records: 0, withD: 0 }));
  for (let i = 0; i < ASK_N; i++) {
    const c = codeAt(i, factorIdx);
    counts[c].records += 1;
    if (outcomeAt(i) === 1) counts[c].withD += 1;
  }
  return labels.map((label, j) => {
    const p = prevalenceOf(counts[j].records, counts[j].withD);
    return { group: label, records: p.records,
             with_diabetes: p.with_diabetes, prevalence_pct: p.prevalence_pct };
  });
}

// Mirror of compare_groups().
function compareGroups(factorIdx, valueA, valueB) {
  const groups = prevalenceBy(factorIdx);
  const a = groups.find(g => g.group === valueA);
  const b = groups.find(g => g.group === valueB);
  const rr = b.prevalence_pct ? roundHE(a.prevalence_pct / b.prevalence_pct, 3) : null;
  return {
    factor: ASK_META.factors[factorIdx].key,
    group_a: a, group_b: b,
    relative_risk_a_vs_b: rr,
    reading: "Diabetes prevalence in '" + valueA + "' is " + fmtRR(rr) +
             "x the prevalence in '" + valueB + "' in this dataset."
  };
}

// Mirror of risk_profile(). filters: {factorKey: groupLabel}.
function riskProfile(filters) {
  const pairs = Object.keys(filters).map(key => {
    const fIdx = ASK_META.factors.findIndex(f => f.key === key);
    return [fIdx, ASK_META.factors[fIdx].labels.indexOf(filters[key])];
  });
  let matched = 0, withD = 0, baseWith = 0;
  for (let i = 0; i < ASK_N; i++) {
    const o = outcomeAt(i);
    if (o === 1) baseWith += 1;
    let ok = true;
    for (const [fIdx, code] of pairs) {
      if (codeAt(i, fIdx) !== code) { ok = false; break; }
    }
    if (ok) { matched += 1; if (o === 1) withD += 1; }
  }
  const share = prevalenceOf(matched, withD);
  const baseline = prevalenceOf(ASK_N, baseWith);
  return {
    profile: filters,
    matching_records: matched,
    with_diabetes: withD,
    share_with_diabetes_pct: share.prevalence_pct,
    baseline_all_records_pct: baseline.prevalence_pct
  };
}
"""

UI_JS = r"""
// ------------------------------------------------------------------
// Page wiring: dropdowns -> engine -> rendered results.
// ------------------------------------------------------------------
"use strict";

function el(id) { return document.getElementById(id); }

function fillSelect(select, items, anyLabel) {
  select.innerHTML = "";
  if (anyLabel !== null) {
    const opt = document.createElement("option");
    opt.value = ""; opt.textContent = anyLabel;
    select.appendChild(opt);
  }
  for (const item of items) {
    const opt = document.createElement("option");
    opt.value = item.value; opt.textContent = item.label;
    select.appendChild(opt);
  }
}

function factorItems() {
  return ASK_META.factors.map((f, i) => ({ value: String(i), label: f.plain }));
}

function barRow(group, isMax) {
  const pctText = fmtPct(group.prevalence_pct) + "%";
  const width = window.__askMax > 0
    ? (group.prevalence_pct / window.__askMax) * 100 : 0;
  return '<div class="bar-row">' +
    '<div class="bar-label">' + group.group + '</div>' +
    '<div class="bar-track"><div class="bar-fill' + (isMax ? " max" : "") +
      '" style="width:' + width.toFixed(1) + '%"></div></div>' +
    '<div class="bar-value">' + pctText + '</div>' +
    '<div class="bar-count">' + group.records.toLocaleString("en-US") +
      ' records &middot; ' + group.with_diabetes.toLocaleString("en-US") +
      ' with diabetes</div></div>';
}

function renderPrevalence() {
  const fIdx = parseInt(el("prev-factor").value, 10);
  const groups = prevalenceBy(fIdx);
  window.__askMax = Math.max.apply(null, groups.map(g => g.prevalence_pct));
  const maxVal = window.__askMax;
  el("prev-results").innerHTML = groups.map(g =>
    barRow(g, g.prevalence_pct === maxVal && maxVal > 0)).join("");
}

function renderCompare() {
  const fIdx = parseInt(el("cmp-factor").value, 10);
  const a = el("cmp-a").value, b = el("cmp-b").value;
  const box = el("cmp-results");
  if (a === b) {
    box.innerHTML = '<p class="hint">Pick two different groups to compare.</p>';
    return;
  }
  const r = compareGroups(fIdx, a, b);
  const rrText = r.relative_risk_a_vs_b === null ? "&mdash;"
    : fmtRR(r.relative_risk_a_vs_b) + "&times;";
  box.innerHTML =
    '<div class="cmp-grid">' +
      '<div class="cmp-cell"><div class="cmp-pct">' +
        fmtPct(r.group_a.prevalence_pct) + '%</div>' +
        '<div class="cmp-name">' + r.group_a.group + '</div>' +
        '<div class="cmp-count">' + r.group_a.records.toLocaleString("en-US") +
          ' records</div></div>' +
      '<div class="cmp-vs"><div class="cmp-rr">' + rrText + '</div>' +
        '<div class="cmp-rr-label">relative risk</div></div>' +
      '<div class="cmp-cell"><div class="cmp-pct">' +
        fmtPct(r.group_b.prevalence_pct) + '%</div>' +
        '<div class="cmp-name">' + r.group_b.group + '</div>' +
        '<div class="cmp-count">' + r.group_b.records.toLocaleString("en-US") +
          ' records</div></div>' +
    '</div>' +
    '<p class="reading">' + r.reading + '</p>';
}

function onCompareFactor() {
  const fIdx = parseInt(el("cmp-factor").value, 10);
  const labels = ASK_META.factors[fIdx].labels;
  fillSelect(el("cmp-a"), labels.map(l => ({ value: l, label: l })), null);
  fillSelect(el("cmp-b"), labels.map(l => ({ value: l, label: l })), null);
  el("cmp-a").selectedIndex = 0;
  el("cmp-b").selectedIndex = labels.length > 1 ? 1 : 0;
  renderCompare();
}

function profileFilters() {
  const filters = {};
  for (const key of ASK_META.profile_factors) {
    const sel = el("prof-" + key);
    if (!sel) continue;
    const v = sel.value;
    if (v === "") continue;
    if (ASK_META.binary_profile_labels[key]) {
      const pair = ASK_META.binary_profile_labels[key];
      filters[key] = (v === "yes") ? pair[0] : pair[1];
    } else {
      filters[key] = v;
    }
  }
  return filters;
}

function renderProfile() {
  const box = el("prof-results");
  const filters = profileFilters();
  const chosen = Object.keys(filters);
  if (chosen.length === 0) {
    box.innerHTML = '<p class="hint">Choose at least one attribute above — ' +
      'the count updates from the full dataset as you pick.</p>';
    return;
  }
  const r = riskProfile(filters);
  const desc = chosen.map(k => {
    const f = ASK_META.factors.find(f => f.key === k);
    return f.plain + ": " + filters[k];
  }).join(" &middot; ");
  box.innerHTML =
    '<div class="prof-grid">' +
      '<div class="cmp-cell"><div class="cmp-pct">' +
        r.matching_records.toLocaleString("en-US") + '</div>' +
        '<div class="cmp-name">records match this profile</div></div>' +
      '<div class="cmp-cell"><div class="cmp-pct accent">' +
        fmtPct(r.share_with_diabetes_pct) + '%</div>' +
        '<div class="cmp-name">of them have diabetes</div>' +
        '<div class="cmp-count">' + r.with_diabetes.toLocaleString("en-US") +
          ' people</div></div>' +
      '<div class="cmp-cell"><div class="cmp-pct">' +
        fmtPct(r.baseline_all_records_pct) + '%</div>' +
        '<div class="cmp-name">baseline: all ' +
          ASK_META.total.toLocaleString("en-US") + ' records</div></div>' +
    '</div>' +
    '<p class="reading">' + desc + '</p>' +
    '<p class="note">' + ASK_META.disclaimer + '</p>';
}

function buildProfileControls() {
  const host = el("prof-controls");
  for (const key of ASK_META.profile_factors) {
    const factor = ASK_META.factors.find(f => f.key === key);
    const wrap = document.createElement("label");
    wrap.className = "ctl";
    const span = document.createElement("span");
    span.textContent = factor.plain;
    const sel = document.createElement("select");
    sel.id = "prof-" + key;
    if (ASK_META.binary_profile_labels[key]) {
      fillSelect(sel, [{ value: "yes", label: "Yes" },
                       { value: "no", label: "No" }], "Any");
    } else {
      fillSelect(sel, factor.labels.map(l => ({ value: l, label: l })), "Any");
    }
    sel.addEventListener("change", renderProfile);
    wrap.appendChild(span);
    wrap.appendChild(sel);
    host.appendChild(wrap);
  }
}

fillSelect(el("prev-factor"), factorItems(), null);
el("prev-factor").addEventListener("change", renderPrevalence);
fillSelect(el("cmp-factor"), factorItems(), null);
el("cmp-factor").addEventListener("change", onCompareFactor);
el("cmp-a").addEventListener("change", renderCompare);
el("cmp-b").addEventListener("change", renderCompare);
buildProfileControls();
renderPrevalence();
onCompareFactor();
renderProfile();
"""

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Ask the data — MCP Health Research Data Server</title>
<style>
  :root {
    --bg: #0C0B11;
    --panel-dark: #17141F;
    --ink: #17141F;
    --muted: #55506B;
    --lav: #BDB5D6;
    --mid: #8F83B8;
    --deep: #6C5CA8;
    --track: #ECE9F5;
    --card: #FFFFFF;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: var(--bg);
    color: #F4F2FA;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
    line-height: 1.55;
    padding: 56px 20px 48px;
  }
  .wrap { max-width: 880px; margin: 0 auto; }
  .backlink { color: var(--lav); font-size: 14px; text-decoration: none; }
  .backlink:hover { text-decoration: underline; }
  header { text-align: center; margin: 18px 0 8px; }
  .eyebrow {
    display: inline-block;
    color: var(--ink);
    background: var(--lav);
    font-size: 12px; font-weight: 600;
    letter-spacing: 0.12em; text-transform: uppercase;
    padding: 5px 14px; border-radius: 999px; margin-bottom: 20px;
  }
  h1 {
    font-size: clamp(30px, 5.6vw, 50px); font-weight: 800;
    letter-spacing: -0.02em; line-height: 1.12;
  }
  h1 .accent { color: var(--lav); }
  .source { color: #9A93B3; font-size: 14px; margin-top: 14px; }
  .intro {
    font-size: clamp(17px, 2.8vw, 20px); font-weight: 500;
    text-align: center; line-height: 1.5;
    max-width: 720px; margin: 26px auto 4px; color: #E7E3F5;
  }
  .story { margin-top: 52px; }
  .story h2 {
    font-size: clamp(23px, 4vw, 31px); font-weight: 800;
    letter-spacing: -0.015em; line-height: 1.2; margin-bottom: 8px;
  }
  .story .sub { color: var(--lav); font-size: 16.5px; font-weight: 500; margin-bottom: 20px; }
  .card {
    background: var(--card); color: var(--ink);
    border-radius: 20px; padding: 26px;
    box-shadow: 0 14px 36px rgba(0,0,0,0.35);
  }
  .controls { display: flex; flex-wrap: wrap; gap: 14px; margin-bottom: 22px; }
  .ctl { display: flex; flex-direction: column; gap: 6px; flex: 1 1 180px; }
  .ctl span {
    font-size: 12px; font-weight: 700; color: var(--muted);
    letter-spacing: 0.08em; text-transform: uppercase;
  }
  select {
    font: inherit; font-size: 16px; color: var(--ink);
    background: #FFFFFF; border: 1.5px solid #D9D4EA; border-radius: 10px;
    padding: 9px 12px; width: 100%;
  }
  select:focus { outline: 2px solid var(--deep); outline-offset: 1px; }
  .bar-row {
    display: grid; grid-template-columns: 168px 1fr 64px;
    gap: 4px 12px; align-items: center; padding: 7px 0;
  }
  .bar-label { font-size: 15px; font-weight: 600; }
  .bar-track { background: var(--track); border-radius: 6px; height: 22px; }
  .bar-fill {
    background: var(--mid); height: 100%;
    border-radius: 6px; min-width: 3px;
  }
  .bar-fill.max { background: var(--deep); }
  .bar-value { font-size: 16px; font-weight: 800; text-align: right; }
  .bar-count {
    grid-column: 2 / 4; font-size: 12.5px; color: var(--muted);
    margin-top: -2px;
  }
  .cmp-grid, .prof-grid {
    display: grid; grid-template-columns: 1fr auto 1fr;
    gap: 10px; align-items: center; text-align: center;
  }
  .prof-grid { grid-template-columns: 1fr 1fr 1fr; }
  .cmp-pct { font-size: clamp(30px, 5vw, 44px); font-weight: 800; line-height: 1.1; }
  .cmp-pct.accent { color: var(--deep); }
  .cmp-name { font-size: 15px; font-weight: 600; margin-top: 4px; }
  .cmp-count { font-size: 13px; color: var(--muted); margin-top: 2px; }
  .cmp-vs { padding: 0 6px; }
  .cmp-rr { font-size: clamp(26px, 4.4vw, 38px); font-weight: 800; color: var(--deep); line-height: 1.1; }
  .cmp-rr-label { font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.08em; }
  .reading { margin-top: 18px; font-size: 16.5px; line-height: 1.5; }
  .note { margin-top: 10px; font-size: 13.5px; color: var(--muted); }
  .hint { font-size: 16px; color: var(--muted); }
  footer { margin-top: 52px; text-align: center; color: #8B84A3; font-size: 13px; }
  footer .gen { margin-top: 6px; color: #6E6884; font-size: 12.5px; }
  @media (max-width: 560px) {
    body { padding: 38px 14px 36px; }
    .card { padding: 18px 16px; }
    .bar-row { grid-template-columns: 118px 1fr 56px; }
    .cmp-grid, .prof-grid { grid-template-columns: 1fr; gap: 16px; }
    .story { margin-top: 40px; }
  }
</style>
</head>
<body>
<div class="wrap">

  <a class="backlink" href="dashboard.html">&larr; Back to the dashboard</a>

  <header>
    <span class="eyebrow">MCP Health Research Data Server</span>
    <h1>Ask the data <span class="accent">a question</span></h1>
    <p class="source">Data: &ldquo;Diabetes prediction dataset&rdquo; (Kaggle, 2023, by Mohammed Mustafa) &middot; __TOTAL__ records</p>
  </header>

  <p class="intro">Pick a question below. Every answer is counted live in your
  browser from the full __TOTAL__-record dataset embedded in this page — the
  same numbers the MCP server&rsquo;s guarded tools return. No server, no
  network calls, nothing precomputed.</p>

  <section class="story">
    <h2>How common is diabetes in each group?</h2>
    <p class="sub">Choose one way to split the records; the share with diabetes is counted for every group.</p>
    <div class="card">
      <div class="controls">
        <label class="ctl"><span>Split by</span>
          <select id="prev-factor"></select></label>
      </div>
      <div id="prev-results"></div>
    </div>
  </section>

  <section class="story">
    <h2>Compare two groups head to head</h2>
    <p class="sub">Same count, two groups, and how many times higher one rate is than the other.</p>
    <div class="card">
      <div class="controls">
        <label class="ctl"><span>Split by</span>
          <select id="cmp-factor"></select></label>
        <label class="ctl"><span>Group A</span>
          <select id="cmp-a"></select></label>
        <label class="ctl"><span>Group B</span>
          <select id="cmp-b"></select></label>
      </div>
      <div id="cmp-results"></div>
    </div>
  </section>

  <section class="story">
    <h2>Match a profile</h2>
    <p class="sub">Describe a kind of person; see how many records in the data match, and how many of them have diabetes.</p>
    <div class="card">
      <div class="controls" id="prof-controls"></div>
      <div id="prof-results"></div>
    </div>
  </section>

  <footer>
    <p>Research/education demo over a public dataset (Kaggle, 2023). Not medical advice, not a diagnostic tool, and not a prediction for any individual. The profile lookup reports the share of matching records in this dataset — an empirical count, not a personal risk estimate.</p>
    <p class="gen">Generated by scripts/build_ask.py. The dataset is embedded in coded form (one character per factor group per record, plus the outcome); the page&rsquo;s JavaScript mirrors the Python analysis in datasets/health_diabetes_recent.py and counts every answer from those records in your browser. No external resources are loaded.</p>
  </footer>

</div>

<script id="ask-data">
__ASK_DATA_JS__
</script>
<script id="ask-engine">
__ENGINE_JS__
</script>
<script id="ask-ui">
__UI_JS__
</script>
</body>
</html>
"""


def render(meta, encoded):
    width = meta["record_width"]
    chunks = [encoded[i:i + width * 1000]
              for i in range(0, len(encoded), width * 1000)]
    data_js = (
        "const ASK_META = " + json.dumps(meta) + ";\n"
        "const ASK_DATA = [\n"
        + ",\n".join(json.dumps(chunk) for chunk in chunks)
        + "\n].join(\"\");"
    )
    html = HTML_TEMPLATE
    html = html.replace("__TOTAL__", f"{meta['total']:,}")
    html = html.replace("__ASK_DATA_JS__", data_js)
    html = html.replace("__ENGINE_JS__", ENGINE_JS)
    html = html.replace("__UI_JS__", UI_JS)
    return html


def main():
    rows, columns, missing = load_rows()
    meta = build_meta(rows, columns, missing)
    encoded = encode_records(rows)
    assert len(encoded) == meta["total"] * meta["record_width"], (
        f"encoded {len(encoded)} chars for {meta['total']} records")
    with open(OUT_PATH, "w") as fh:
        fh.write(render(meta, encoded))
    size_kb = os.path.getsize(OUT_PATH) / 1024
    print(f"Wrote {OUT_PATH} ({size_kb:,.0f} KiB)")
    print(f"  records embedded: {meta['total']:,} "
          f"(width {meta['record_width']} chars each)")
    print(f"  baseline prevalence: {meta['baseline_pct']}%")


if __name__ == "__main__":
    main()
