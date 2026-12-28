# MCP Health Research Data Server

An MCP (Model Context Protocol) server that lets an LLM client explore a
**real, recent public-health dataset** — the Diabetes Prediction Dataset
published on Kaggle in 2023 (100,000 records) — through a small set of
guarded, validated analysis tools.

> **Disclaimer:** This is a research/education demo over a public
> dataset. It is **not medical advice**, not a diagnostic tool, and it
> makes no prediction about any individual. Every number it returns is
> a count or share computed over real records.

## One architecture, many industries

This repo is the **healthcare instance** of a series. The architecture is
deliberately split so the same server core can be re-pointed at a new
industry by writing one new dataset module — not by rewriting the server:

| Layer | Folder | Changes per industry? |
|---|---|---|
| Server core: MCP plumbing, input validation, guarded-tool pattern | `core/` | **No** — reused as-is |
| Dataset module: loader, schema, analysis functions, tool registration | `datasets/` | **Yes** — one new module per industry |
| Entrypoint: wires core + the active dataset module | `server.py` | One import line |
| Data file | `data/` | One new file |

**Active instance:** `datasets/health_diabetes_recent.py` — the 2023
Diabetes Prediction Dataset.

**First dataset instance (kept, no longer wired):**
`datasets/health_diabetes.py` — the CDC BRFSS 2015 diabetes health
indicators (253,680 survey respondents). It stays in the repo as the
series' first dataset; the core did not change when the server was
re-pointed at the newer data — only the module and the data file did.
That swap is the pattern working as designed.

## The guarded-tool pattern

An MCP client can only call the tools defined here, with inputs that are
validated before any data is touched:

- Categorical inputs are checked against the dataset's real value sets
  (an unknown factor or group label returns a clean error listing the
  valid options — see the last demo call below).
- Numeric inputs are range-checked.
- There is **no** endpoint that runs arbitrary code, arbitrary queries,
  or arbitrary file access.
- Tool errors come back as `{"error": ...}` results; a bad call can
  never crash the server.

## Data source (active)

- **Dataset:** Diabetes prediction dataset
- **Author / host:** Mohammed Mustafa, on Kaggle
- **Published:** 2023 (Kaggle dataset last updated April 8, 2023)
- **URL:** https://www.kaggle.com/datasets/iammustafatz/diabetes-prediction-dataset
- **File used:** `diabetes_prediction_dataset.csv`
- **Contents:** 100,000 records × 9 fields — `gender`, `age`,
  `hypertension`, `heart_disease`, `smoking_history`, `bmi`,
  `HbA1c_level`, `blood_glucose_level`, and the outcome `diabetes`
  (1 = person has diabetes). No missing values.
- **Download status:** the full dataset was downloaded from Kaggle's
  public download endpoint for this build (no account, no sample). To
  re-download: open the URL above, or
  `curl -L -o diabetes_recent.zip https://www.kaggle.com/api/v1/datasets/download/iammustafatz/diabetes-prediction-dataset`
  and place the CSV in `data/`.

### Previous dataset (first instance)

- **Dataset:** Diabetes Health Indicators Dataset (CDC BRFSS 2015), by
  Alex Teboul, on Kaggle —
  https://www.kaggle.com/datasets/alexteboul/diabetes-health-indicators-dataset
- **File:** `diabetes_binary_health_indicators_BRFSS2015.csv`
  (253,680 respondents × 22 columns), served by
  `datasets/health_diabetes.py`. Retained for the series history; its
  test suite still runs and passes. **Note:** at 22 MB, this CSV
  exceeds the per-push size limit of the connector used to publish
  this repo, so the file itself is not in the GitHub repository —
  download it from the Kaggle URL above and place it in `data/` to
  run that module and its tests. The active 2023 dataset's CSV *is*
  in the repo, so the server, dashboard, ask page, and the active
  test suite all work from a fresh clone.

## Tools

| Tool | What it returns |
|---|---|
| `dataset_overview()` | Row/column counts, source, outcome definition, missing-value summary, overall diabetes prevalence |
| `prevalence_by(factor)` | Diabetes prevalence grouped by one factor — `age_band`, `bmi_category`, `hba1c_band`, `glucose_band`, `smoking_history`, `gender`, `hypertension`, `heart_disease` (8 factors) |
| `compare_groups(factor, value_a, value_b)` | Prevalence in two groups of the same factor, plus relative risk |
| `risk_profile(age_band?, bmi_category?, gender?, smoking_history?, hypertension?, heart_disease?)` | The share of **matching records** that have diabetes, vs. the all-record baseline. An empirical lookup over real records — not a model, not a prediction |
| `top_correlations(n)` | The `n` numeric features most correlated (Pearson) with diabetes in the data |

## Run it

```bash
python3 -m venv .venv
.venv/bin/pip install "mcp<2"        # official MCP Python SDK (FastMCP)
.venv/bin/python server.py           # stdio transport — point any MCP client at it
```

Demo client (spawns the server over stdio, lists tools, calls each one):

```bash
.venv/bin/python scripts/demo.py
```

## Visual dashboard

A single self-contained page designed to be understood in 30 seconds by
a non-technical viewer. Story first, details on request:

- **One plain-English headline finding**, written by the generator from
  the computed results (strongest signals + the age climb).
- **Three big numbers**: records in the dataset, overall prevalence
  (also drawn as an inline-SVG doughnut), and the "1 in N" framing.
- **Three hero charts**, each titled with a sentence and followed by a
  one-sentence takeaway: diabetes by age group, by blood glucose level,
  and by body-weight range. The tallest bar of each chart is labeled
  with its value.
- **One comparison story**: high blood pressure vs. not, with the
  relative risk as a large number and a plain sentence.
- **A collapsed details section** with the full correlation ranking
  (plain-language labels), the smoking numbers, methodology, and the
  data source.

Every number on the page is computed at build time from the project CSV
by the **same analysis functions the MCP tools call**
(`datasets/health_diabetes_recent.py`) — the dashboard and the tools
cannot disagree, and no statistic is hand-entered.

Regenerate and view:

```bash
python3 scripts/build_dashboard.py   # writes dashboard.html
open dashboard.html                  # or double-click the file
```

`dashboard.html` is a static file and **fully self-contained**: the
generator draws every chart as inline SVG and the page loads zero
external resources — no JavaScript, no CDN, no web fonts — so it
renders identically offline and in preview environments that block
external scripts.

## Ask the data (interactive page)

`ask.html` (generated by `scripts/build_ask.py`) is the interactive
companion to the dashboard. A visitor picks a question type and gets
an answer **counted live in their browser**:

- **Prevalence by factor** — diabetes prevalence for every group of
  any of the 8 factors.
- **Compare two groups** — both prevalences plus the relative risk,
  with the same "reading" sentence the MCP tool returns.
- **Risk profile** — pick any combination of profile attributes and
  see how many records match and what share of them have diabetes,
  next to the all-record baseline and the not-medical-advice framing.

The full 100,000-record dataset is embedded in the page in a compact
coded form — one character per factor group per record (computed with
the dataset module's own `group_label`), plus the outcome character.
Every analysis the page offers works on factor groups, so the coded
form is lossless for these tools, and the page's JavaScript engine
mirrors the Python analysis functions (`prevalence_by`,
`compare_groups`, `risk_profile`) function for function — including
Python's round-half-even rounding — and counts every answer from the
embedded records in the browser. No server, no network calls, no
precomputed answers, and no external libraries (vanilla JS only).

The mirror was verified by extracting the page's data and engine
scripts and running them under Node.js against the Python functions:
prevalence by age band (70–79 → 21.54%), prevalence by BMI category
(Obese → 17.99%), the hypertension comparison (27.9% vs. 6.93%,
relative risk 4.026), and the demo risk profile (197 matching
records, 41.62%) all matched the Python outputs exactly. The page was
also driven in a headless browser (dropdowns set to the same profile)
and screenshot-checked at desktop and phone widths.

Regenerate and view:

```bash
python3 scripts/build_ask.py   # writes ask.html
open ask.html                  # or double-click the file
```

## Tests

```bash
.venv/bin/pip install pytest
.venv/bin/python -m pytest tests/ -q
```

**31 tests, all passing** — 14 for the active 2023 dataset module, 12
for the retained BRFSS 2015 module, and 5 for the shared core. The tool
tests compute their expected values independently from the raw CSV (a
separate code path from the module under test): exact record counts,
prevalences, relative risk, a hand-filtered risk-profile count, and a
`statistics.correlation` cross-check of the correlation scan. The core
tests cover the validation helpers and the guarded wrapper.

## Captured demo output (real run)

Produced by `scripts/demo.py` against the full 100,000-record dataset —
nothing below is hand-written.

<details>
<summary>Full demo output</summary>

```
TOOLS: dataset_overview, prevalence_by, compare_groups, risk_profile, top_correlations

### dataset_overview({})
{
  "dataset": "Diabetes Prediction Dataset (Kaggle, 2023)",
  "source": "'Diabetes prediction dataset' on Kaggle (by Mohammed Mustafa, published 2023): https://www.kaggle.com/datasets/iammustafatz/diabetes-prediction-dataset",
  "rows": 100000,
  "columns": 9,
  "column_names": [
    "gender",
    "age",
    "hypertension",
    "heart_disease",
    "smoking_history",
    "bmi",
    "HbA1c_level",
    "blood_glucose_level",
    "diabetes"
  ],
  "outcome": "diabetes (1 = person has diabetes)",
  "records_with_diabetes": 8500,
  "overall_prevalence_pct": 8.5,
  "missing_values_by_column": {
    "gender": 0,
    "age": 0,
    "hypertension": 0,
    "heart_disease": 0,
    "smoking_history": 0,
    "bmi": 0,
    "HbA1c_level": 0,
    "blood_glucose_level": 0,
    "diabetes": 0
  },
  "available_factors": [
    "age_band",
    "bmi_category",
    "gender",
    "glucose_band",
    "hba1c_band",
    "heart_disease",
    "hypertension",
    "smoking_history"
  ],
  "disclaimer": "Empirical share of matching records in this dataset that have diabetes. Research/education demo over a public dataset \u2014 not medical advice, not a diagnosis, and not a prediction for any individual."
}

### prevalence_by({"factor": "age_band"})
{
  "factor": "age_band",
  "groups": [
    { "group": "Under 20", "records": 19668, "with_diabetes": 106, "prevalence_pct": 0.54 },
    { "group": "20-29", "records": 12767, "with_diabetes": 168, "prevalence_pct": 1.32 },
    { "group": "30-39", "records": 13052, "with_diabetes": 436, "prevalence_pct": 3.34 },
    { "group": "40-49", "records": 14595, "with_diabetes": 999, "prevalence_pct": 6.84 },
    { "group": "50-59", "records": 14863, "with_diabetes": 1859, "prevalence_pct": 12.51 },
    { "group": "60-69", "records": 11780, "with_diabetes": 2259, "prevalence_pct": 19.18 },
    { "group": "70-79", "records": 7654, "with_diabetes": 1649, "prevalence_pct": 21.54 },
    { "group": "80", "records": 5621, "with_diabetes": 1024, "prevalence_pct": 18.22 }
  ]
}

### prevalence_by({"factor": "hba1c_band"})
{
  "factor": "hba1c_band",
  "groups": [
    { "group": "Below 5.7", "records": 37857, "with_diabetes": 0, "prevalence_pct": 0.0 },
    { "group": "5.7 to 6.4", "records": 41346, "with_diabetes": 3309, "prevalence_pct": 8.0 },
    { "group": "6.5 or above", "records": 20797, "with_diabetes": 5191, "prevalence_pct": 24.96 }
  ]
}

### prevalence_by({"factor": "bmi_category"})
{
  "factor": "bmi_category",
  "groups": [
    { "group": "Underweight", "records": 8494, "with_diabetes": 64, "prevalence_pct": 0.75 },
    { "group": "Normal", "records": 22219, "with_diabetes": 863, "prevalence_pct": 3.88 },
    { "group": "Overweight", "records": 45751, "with_diabetes": 3340, "prevalence_pct": 7.3 },
    { "group": "Obese", "records": 23536, "with_diabetes": 4233, "prevalence_pct": 17.99 }
  ]
}

### compare_groups({"factor": "smoking_history", "value_a": "Current smoker", "value_b": "Never smoked"})
{
  "factor": "smoking_history",
  "group_a": { "group": "Current smoker", "records": 9286, "with_diabetes": 948, "prevalence_pct": 10.21 },
  "group_b": { "group": "Never smoked", "records": 35095, "with_diabetes": 3346, "prevalence_pct": 9.53 },
  "relative_risk_a_vs_b": 1.071,
  "reading": "Diabetes prevalence in 'Current smoker' is 1.071x the prevalence in 'Never smoked' in this dataset."
}

### compare_groups({"factor": "hypertension", "value_a": "High blood pressure", "value_b": "No high blood pressure"})
{
  "factor": "hypertension",
  "group_a": { "group": "High blood pressure", "records": 7485, "with_diabetes": 2088, "prevalence_pct": 27.9 },
  "group_b": { "group": "No high blood pressure", "records": 92515, "with_diabetes": 6412, "prevalence_pct": 6.93 },
  "relative_risk_a_vs_b": 4.026,
  "reading": "Diabetes prevalence in 'High blood pressure' is 4.026x the prevalence in 'No high blood pressure' in this dataset."
}

### risk_profile({"age_band": "60-69", "bmi_category": "Obese", "smoking_history": "Former smoker", "hypertension": true})
{
  "profile": {
    "age_band": "60-69",
    "bmi_category": "Obese",
    "smoking_history": "Former smoker",
    "hypertension": "High blood pressure"
  },
  "matching_records": 197,
  "with_diabetes": 82,
  "share_with_diabetes_pct": 41.62,
  "baseline_all_records_pct": 8.5,
  "note": "Empirical share of matching records in this dataset that have diabetes. Research/education demo over a public dataset \u2014 not medical advice, not a diagnosis, and not a prediction for any individual."
}

### top_correlations({"n": 5})
{
  "outcome": "diabetes",
  "method": "Pearson correlation of each numeric feature with the diabetes outcome across all records (text fields such as gender and smoking history are not numeric and are covered by the prevalence tools instead)",
  "top_factors": [
    { "feature": "blood_glucose_level", "correlation": 0.4196 },
    { "feature": "HbA1c_level", "correlation": 0.4007 },
    { "feature": "age", "correlation": 0.258 },
    { "feature": "bmi", "correlation": 0.2144 },
    { "feature": "hypertension", "correlation": 0.1978 }
  ]
}

### prevalence_by({"factor": "zipcode"})
{
  "error": "Invalid factor: 'zipcode'. Valid options: age_band, bmi_category, gender, glucose_band, hba1c_band, heart_disease, hypertension, smoking_history"
}
```

</details>

### Demo highlights

- **Overall prevalence:** 8.5% of the 100,000 records have diabetes
  (8,500 people — about 1 in 12).
- **Blood sugar dominates:** the two strongest correlates of diabetes
  are blood glucose (0.420) and HbA1c (0.401). By blood glucose band,
  prevalence runs 3.04% (below 140) to 36.08% (200 or above); by HbA1c
  band, nobody below 5.7 has diabetes in this data, vs. 24.96% at 6.5
  or above.
- **By age:** 0.54% (under 20) rising to 21.54% (ages 70–79).
- **By BMI:** Obese 17.99% vs. Normal 3.88%.
- **High blood pressure:** 27.9% vs. 6.93% without → relative risk
  4.026.
- **The smoking surprise:** current smokers 10.21% vs. never-smokers
  9.53% (relative risk just 1.071) — while former smokers sit at
  17.0%. A snapshot can't show which came first; people often quit
  after a diagnosis.
- **Risk profile** (age 60–69, obese, former smoker, high blood
  pressure): 197 matching records, **41.62%** have diabetes — vs. the
  8.5% baseline.
- **Guarded tools:** asking for a nonexistent factor (`zipcode`)
  returns a clean error listing the valid factors — no crash, no
  made-up answer.
