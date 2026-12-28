"""Build the visual dashboard: scripts/build_dashboard.py -> dashboard.html

Story-first design for a non-technical viewer: one plain-English
headline finding, three hero charts (each titled with a sentence and
followed by a one-sentence takeaway), one two-group comparison with
the relative risk stated as a sentence, and everything else (full
correlation ranking, smoking detail, methodology) in a collapsed
details section.

FULLY SELF-CONTAINED OUTPUT: the charts are drawn as inline SVG by
this script — no JavaScript chart library, no CDN, no web fonts, no
external asset of any kind. dashboard.html loads zero external
resources, so it renders identically offline and in locked-down
preview environments that block external scripts.

Every number on the page is computed here from the project CSV with
the SAME analysis functions the MCP tools use
(datasets/health_diabetes_recent.py), so the dashboard and the tools
can never disagree. No statistic is hand-entered.

Run:
    python3 scripts/build_dashboard.py
Then open dashboard.html in a browser.
"""

import html as html_lib
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from datasets.health_diabetes_recent import (  # noqa: E402
    compare_groups,
    load_rows,
    overview,
    prevalence_by,
    top_correlations,
)

OUT_PATH = os.path.join(ROOT, "dashboard.html")

# Palette (matches the page CSS below).
INK = "#17141F"
MUTED = "#55506B"
GRID = "#ECE9F5"
AXIS = "#D9D4EA"
DEEP = "#6C5CA8"
MID = "#8F83B8"
LAV = "#BDB5D6"
TRACK = "#2A2539"
FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif"

# Raw column names -> plain-language names. Short forms are for running
# text (the headline); long forms are chart labels.
FEATURE_PLAIN_SHORT = {
    "blood_glucose_level": "blood glucose",
    "HbA1c_level": "HbA1c (long-term blood sugar)",
    "age": "age",
    "bmi": "body weight",
    "hypertension": "high blood pressure",
    "heart_disease": "heart disease",
}
FEATURE_PLAIN_LONG = {
    "blood_glucose_level": "Blood glucose (recent blood sugar)",
    "HbA1c_level": "HbA1c (long-term blood sugar)",
    "age": "Age",
    "bmi": "Body weight (BMI)",
    "hypertension": "High blood pressure",
    "heart_disease": "Heart disease",
}

AGE_DISPLAY = {
    "Under 20": "Under 20", "20-29": "20s", "30-39": "30s", "40-49": "40s",
    "50-59": "50s", "60-69": "60s", "70-79": "70s", "80": "Age 80",
}
AGE_PHRASE = {
    "Under 20": "people under 20", "20-29": "people in their 20s",
    "30-39": "people in their 30s", "40-49": "people in their 40s",
    "50-59": "people in their 50s", "60-69": "people in their 60s",
    "70-79": "people in their 70s", "80": "people aged 80",
}
GLUCOSE_DISPLAY = {
    "Below 140": "Under 140", "140 to 199": "140-199",
    "200 or above": "200 or more",
}
HTN_DISPLAY = {
    "High blood pressure": "With high blood pressure",
    "No high blood pressure": "Without high blood pressure",
}


def pct(value):
    """Format a percentage without trailing zeros: 8.5, 21.54, 0.54."""
    return f"{value:g}"


def fmt_ratio(rr):
    """'12' for big ratios, '4.0' / '1.8' for smaller ones."""
    if rr >= 10:
        return f"{round(rr):.0f}"
    return f"{rr:.1f}"


def compute_data():
    """Compute every value shown on the dashboard from the CSV."""
    rows, columns, missing = load_rows()
    ov = overview(rows, columns, missing)
    total = ov["rows"]
    prevalence = ov["overall_prevalence_pct"]

    age = prevalence_by(rows, "age_band")["groups"]
    glucose = prevalence_by(rows, "glucose_band")["groups"]
    bmi = prevalence_by(rows, "bmi_category")["groups"]
    corr = top_correlations(rows, columns, 6)["top_factors"]
    htn = compare_groups(rows, "hypertension",
                         "High blood pressure", "No high blood pressure")
    smoke_cur = compare_groups(rows, "smoking_history",
                               "Current smoker", "Never smoked")
    smoke_former = compare_groups(rows, "smoking_history",
                                  "Former smoker", "Never smoked")

    # ---- headline, written from the computed results ----------------
    top1 = FEATURE_PLAIN_SHORT[corr[0]["feature"]]
    top2 = FEATURE_PLAIN_SHORT[corr[1]["feature"]]
    age_first = age[0]
    age_peak = max(age, key=lambda g: g["prevalence_pct"])
    headline = (
        f"In {total:,} recent health records, diabetes tracks most "
        f"strongly with {top1} and {top2} — and it climbs from "
        f"{pct(age_first['prevalence_pct'])}% in "
        f"{AGE_PHRASE[age_first['group']]} to "
        f"{pct(age_peak['prevalence_pct'])}% in "
        f"{AGE_PHRASE[age_peak['group']]}."
    )

    # ---- takeaway sentences, all computed ---------------------------
    age_ratio = age_peak["prevalence_pct"] / age_first["prevalence_pct"]
    age_takeaway = (
        f"From {pct(age_first['prevalence_pct'])}% in "
        f"{AGE_PHRASE[age_first['group']]} to "
        f"{pct(age_peak['prevalence_pct'])}% in "
        f"{AGE_PHRASE[age_peak['group']]} — roughly "
        f"{fmt_ratio(age_ratio)}x higher. Age alone changes the picture "
        f"more than almost anything else here."
    )

    glu_low, glu_high = glucose[0], glucose[-1]
    glu_ratio = glu_high["prevalence_pct"] / glu_low["prevalence_pct"]
    glucose_takeaway = (
        f"At a blood glucose of 200 or more, {pct(glu_high['prevalence_pct'])}% "
        f"of people have diabetes — about {fmt_ratio(glu_ratio)}x the rate "
        f"below 140 ({pct(glu_low['prevalence_pct'])}%). No other single "
        f"measure separates the groups this sharply."
    )

    bmi_by_label = {g["group"]: g for g in bmi}
    bmi_ratio = (bmi_by_label["Obese"]["prevalence_pct"]
                 / bmi_by_label["Normal"]["prevalence_pct"])
    bmi_takeaway = (
        f"{pct(bmi_by_label['Obese']['prevalence_pct'])}% of people in the "
        f"obese range have diabetes, compared with "
        f"{pct(bmi_by_label['Normal']['prevalence_pct'])}% at a normal "
        f"weight — about {fmt_ratio(bmi_ratio)}x."
    )

    htn_sentence = (
        f"People with high blood pressure have diabetes at "
        f"{fmt_ratio(htn['relative_risk_a_vs_b'])}x the rate of people "
        f"without it — {pct(htn['group_a']['prevalence_pct'])}% vs. "
        f"{pct(htn['group_b']['prevalence_pct'])}%."
    )

    smoking_note = (
        f"Smoking is the surprise: current smokers "
        f"({pct(smoke_cur['group_a']['prevalence_pct'])}%) barely differ "
        f"from never-smokers ({pct(smoke_cur['group_b']['prevalence_pct'])}%) "
        f"in this data — a ratio of just "
        f"{fmt_ratio(smoke_cur['relative_risk_a_vs_b'])}x. Former smokers "
        f"sit higher, at {pct(smoke_former['group_a']['prevalence_pct'])}% "
        f"({fmt_ratio(smoke_former['relative_risk_a_vs_b'])}x never-smokers). "
        f"These are snapshots, not timelines: the data cannot say which "
        f"came first, and people often quit smoking after a diagnosis."
    )

    return {
        "headline": headline,
        "age_takeaway": age_takeaway,
        "glucose_takeaway": glucose_takeaway,
        "bmi_takeaway": bmi_takeaway,
        "htn_sentence": htn_sentence,
        "smoking_note": smoking_note,
        "kpis": {
            "total": total,
            "with_diabetes": ov["records_with_diabetes"],
            "prevalence_pct": prevalence,
            "one_in": round(100 / prevalence),
        },
        "age": {
            "labels": [AGE_DISPLAY[g["group"]] for g in age],
            "values": [g["prevalence_pct"] for g in age],
        },
        "glucose": {
            "labels": [GLUCOSE_DISPLAY[g["group"]] for g in glucose],
            "values": [g["prevalence_pct"] for g in glucose],
        },
        "bmi": {
            "labels": [g["group"] for g in bmi],
            "values": [g["prevalence_pct"] for g in bmi],
        },
        "htn": {
            "labels": [HTN_DISPLAY[htn["group_a"]["group"]],
                       HTN_DISPLAY[htn["group_b"]["group"]]],
            "values": [htn["group_a"]["prevalence_pct"],
                       htn["group_b"]["prevalence_pct"]],
            "relative_risk": htn["relative_risk_a_vs_b"],
        },
        "correlations": {
            "labels": [FEATURE_PLAIN_LONG[f["feature"]] for f in corr],
            "values": [round(f["correlation"], 3) for f in corr],
        },
    }


# ---------------------------------------------------------------------
# Inline SVG chart rendering (no JavaScript, no external assets)
# ---------------------------------------------------------------------

def esc(text):
    return html_lib.escape(str(text), quote=True)


def nice_axis(maxv):
    """Return (axis_max, step) with at most ~6 gridlines above zero."""
    for step in (0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 25, 50, 100):
        n = math.ceil(maxv / step - 1e-9)
        if n <= 6:
            return step * n, step
    return maxv, maxv / 5


def _bar_path_v(x, y, w, h, r):
    """Rectangle path with only the top corners rounded."""
    r = min(r, w / 2, h)
    return (f"M{x:.1f},{y + h:.1f} L{x:.1f},{y + r:.1f} "
            f"Q{x:.1f},{y:.1f} {x + r:.1f},{y:.1f} "
            f"L{x + w - r:.1f},{y:.1f} Q{x + w:.1f},{y:.1f} {x + w:.1f},{y + r:.1f} "
            f"L{x + w:.1f},{y + h:.1f} Z")


def _bar_path_h(x, y, w, h, r):
    """Rectangle path with only the right corners rounded."""
    r = min(r, h / 2, w)
    return (f"M{x:.1f},{y:.1f} L{x + w - r:.1f},{y:.1f} "
            f"Q{x + w:.1f},{y:.1f} {x + w:.1f},{y + r:.1f} "
            f"L{x + w:.1f},{y + h - r:.1f} "
            f"Q{x + w:.1f},{y + h:.1f} {x + w - r:.1f},{y + h:.1f} "
            f"L{x:.1f},{y + h:.1f} Z")


def vbar_chart(labels, values, label_mode="max", max_bar_w=120):
    """Vertical % bar chart as inline SVG. The max bar is deep lavender;
    label_mode 'max' labels only it, 'all' labels every bar."""
    W, H = 780, 360
    top_pad, bottom_pad, left_pad, right_pad = 36, 36, 48, 10
    plot_w = W - left_pad - right_pad
    plot_h = H - top_pad - bottom_pad
    base_y = top_pad + plot_h
    axis_max, step = nice_axis(max(values))
    vmax = max(values)
    parts = [f'<svg viewBox="0 0 {W} {H}" role="img" '
             f'xmlns="http://www.w3.org/2000/svg">']
    # gridlines + y tick labels
    n_ticks = int(round(axis_max / step))
    for i in range(n_ticks + 1):
        t = step * i
        y = base_y - plot_h * (t / axis_max)
        parts.append(
            f'<line x1="{left_pad}" y1="{y:.1f}" x2="{W - right_pad}" '
            f'y2="{y:.1f}" stroke="{GRID}" stroke-width="1"/>')
        parts.append(
            f'<text x="{left_pad - 9}" y="{y + 4.5:.1f}" text-anchor="end" '
            f'font-size="13" fill="{MUTED}">{pct(t)}%</text>')
    parts.append(
        f'<line x1="{left_pad}" y1="{base_y}" x2="{W - right_pad}" '
        f'y2="{base_y}" stroke="{AXIS}" stroke-width="1.5"/>')
    group_w = plot_w / len(values)
    bar_w = min(group_w * 0.58, max_bar_w)
    for i, (lab, v) in enumerate(zip(labels, values)):
        cx = left_pad + group_w * (i + 0.5)
        x = cx - bar_w / 2
        h = plot_h * (v / axis_max)
        y = base_y - h
        fill = DEEP if v == vmax else MID
        parts.append(f'<path d="{_bar_path_v(x, y, bar_w, h, 7)}" fill="{fill}"/>')
        if label_mode == "all" or v == vmax:
            parts.append(
                f'<text x="{cx:.1f}" y="{y - 10:.1f}" text-anchor="middle" '
                f'font-size="16" font-weight="700" fill="{INK}">{pct(v)}%</text>')
        parts.append(
            f'<text x="{cx:.1f}" y="{base_y + 24}" text-anchor="middle" '
            f'font-size="14" fill="{MUTED}">{esc(lab)}</text>')
    parts.append("</svg>")
    return "".join(parts)


def hbar_chart(labels, values):
    """Horizontal bar chart (correlation ranking) as inline SVG,
    every bar value-labeled at its end."""
    W = 780
    row_h, bar_h = 54, 30
    label_w, right_pad = 302, 58
    top_pad, bottom_pad = 8, 30
    H = top_pad + row_h * len(values) + bottom_pad
    plot_w = W - label_w - right_pad
    axis_max, step = nice_axis(max(values))
    base_y = top_pad + row_h * len(values)
    parts = [f'<svg viewBox="0 0 {W} {H}" role="img" '
             f'xmlns="http://www.w3.org/2000/svg">']
    n_ticks = int(round(axis_max / step))
    for i in range(n_ticks + 1):
        t = step * i
        x = label_w + plot_w * (t / axis_max)
        parts.append(
            f'<line x1="{x:.1f}" y1="{top_pad}" x2="{x:.1f}" y2="{base_y}" '
            f'stroke="{GRID}" stroke-width="1"/>')
        parts.append(
            f'<text x="{x:.1f}" y="{base_y + 22}" text-anchor="middle" '
            f'font-size="12.5" fill="{MUTED}">{t:g}</text>')
    vmax = max(values)
    for i, (lab, v) in enumerate(zip(labels, values)):
        y = top_pad + row_h * i + (row_h - bar_h) / 2
        w = plot_w * (v / axis_max)
        fill = DEEP if v == vmax else MID
        parts.append(
            f'<text x="{label_w - 12}" y="{y + bar_h / 2 + 5:.1f}" '
            f'text-anchor="end" font-size="14.5" fill="{INK}">{esc(lab)}</text>')
        parts.append(
            f'<path d="{_bar_path_h(label_w, y, w, bar_h, 6)}" fill="{fill}"/>')
        parts.append(
            f'<text x="{label_w + w + 9:.1f}" y="{y + bar_h / 2 + 5.5:.1f}" '
            f'font-size="14.5" font-weight="700" fill="{INK}">{v:g}</text>')
    parts.append("</svg>")
    return "".join(parts)


def doughnut_svg(prevalence_pct):
    """Overall diabetes share as an SVG doughnut with the % in the
    middle. Uses pathLength=100 so the arc length is the percentage."""
    size, r, stroke = 168, 62, 26
    c = size / 2
    return (
        f'<svg viewBox="0 0 {size} {size}" role="img" '
        f'xmlns="http://www.w3.org/2000/svg" class="donut-svg">'
        f'<circle cx="{c}" cy="{c}" r="{r}" fill="none" '
        f'stroke="{TRACK}" stroke-width="{stroke}"/>'
        f'<circle cx="{c}" cy="{c}" r="{r}" fill="none" '
        f'stroke="{MID}" stroke-width="{stroke}" pathLength="100" '
        f'stroke-dasharray="{prevalence_pct:g} {100 - prevalence_pct:g}" '
        f'transform="rotate(-90 {c} {c})"/>'
        f'<text x="{c}" y="{c + 11}" text-anchor="middle" font-size="34" '
        f'font-weight="800" fill="#FFFFFF">{pct(prevalence_pct)}%</text>'
        f"</svg>"
    )


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>What __TOTAL__ health records reveal about diabetes — MCP Health Research Data Server</title>
<style>
  :root {
    --bg: #0C0B11;
    --panel-dark: #17141F;
    --ink: #17141F;
    --lav: #BDB5D6;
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
  header { text-align: center; margin-bottom: 30px; }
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

  .headline {
    font-size: clamp(21px, 3.6vw, 28px);
    font-weight: 600; line-height: 1.4; letter-spacing: -0.01em;
    text-align: center;
    max-width: 760px; margin: 38px auto 8px;
  }

  .stats {
    display: flex; flex-wrap: wrap; gap: 14px;
    justify-content: center; align-items: flex-start; text-align: center;
    margin: 30px 0 6px;
  }
  .stat { flex: 1 1 200px; padding: 10px 8px; }
  .stat .num { font-size: clamp(38px, 6vw, 54px); font-weight: 800;
               letter-spacing: -0.02em; line-height: 1.05; color: #FFFFFF; }
  .stat .num .unit { color: var(--lav); }
  .stat .lbl { color: #B9B2D1; font-size: 14.5px; margin-top: 6px; }
  .donut-svg { width: 168px; height: 168px; display: block; margin: 0 auto; }

  .story { margin-top: 58px; }
  .story h2 {
    font-size: clamp(23px, 4vw, 31px); font-weight: 800;
    letter-spacing: -0.015em; line-height: 1.2; margin-bottom: 8px;
  }
  .story .sub { color: var(--lav); font-size: 16.5px; font-weight: 500; margin-bottom: 20px; }
  .card {
    background: var(--card); color: var(--ink);
    border-radius: 20px; padding: 26px 26px 20px;
    box-shadow: 0 14px 36px rgba(0,0,0,0.35);
  }
  .card svg { width: 100%; height: auto; display: block; }
  .card svg text { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif; }
  .takeaway {
    margin-top: 18px; font-size: 17.5px; line-height: 1.55;
    color: #E7E3F5; max-width: 720px;
  }
  .takeaway strong { color: #FFFFFF; }

  .compare-num {
    font-size: clamp(52px, 9vw, 84px); font-weight: 800;
    letter-spacing: -0.03em; line-height: 1; color: var(--lav);
    text-align: center; margin: 6px 0 10px;
  }
  .compare-sentence {
    font-size: clamp(18px, 3vw, 22px); font-weight: 600;
    text-align: center; line-height: 1.45;
    max-width: 680px; margin: 0 auto 22px;
  }

  details.details {
    margin-top: 64px;
    background: var(--panel-dark); border: 1px solid #2A2539;
    border-radius: 20px; padding: 8px 26px 26px;
  }
  details.details summary {
    cursor: pointer; font-size: 17px; font-weight: 700;
    padding: 18px 0 10px; color: #F4F2FA;
  }
  details.details summary::marker { color: var(--lav); }
  details.details h3 { font-size: 16.5px; margin: 22px 0 8px; }
  details.details p { color: #C9C3DE; font-size: 14.5px; margin-bottom: 10px; }
  details.details .card { margin-top: 6px; }
  .how { display: grid; gap: 12px; margin-top: 8px; }
  .how p { margin: 0; }
  .how .n { color: var(--lav); font-weight: 800; font-size: 12px;
            letter-spacing: 0.1em; text-transform: uppercase; }

  footer { margin-top: 44px; text-align: center; color: #8B84A3; font-size: 13px; }
  footer .gen { margin-top: 6px; color: #6E6884; font-size: 12.5px; }
  @media (max-width: 480px) {
    body { padding: 38px 14px 36px; }
    .card { padding: 18px 14px 14px; }
    .story { margin-top: 44px; }
  }
</style>
</head>
<body>
<div class="wrap">

  <header>
    <span class="eyebrow">MCP Health Research Data Server</span>
    <h1>What __TOTAL__ health records<br>reveal about <span class="accent">diabetes</span></h1>
    <p class="source">Data: &ldquo;Diabetes prediction dataset&rdquo; (Kaggle, 2023, by Mohammed Mustafa) &middot; __TOTAL__ records &middot; explored through guarded MCP tools</p>
    <p class="source" style="margin-top:10px"><a href="ask.html" style="color:#BDB5D6">Ask the data a question &rarr;</a> &mdash; count the answers live from the same records</p>
  </header>

  <p class="headline">__HEADLINE__</p>

  <section class="stats">
    <div class="stat"><div class="num">__TOTAL__</div><div class="lbl">health records<br>in the dataset</div></div>
    <div class="stat">__DOUGHNUT__<div class="lbl">of people in the data<br>have diabetes</div></div>
    <div class="stat"><div class="num">1 in __ONE_IN__</div><div class="lbl">people in the data<br>has diabetes</div></div>
  </section>

  <section class="story">
    <h2>Diabetes becomes more common with age</h2>
    <p class="sub">Share of each age group that has diabetes.</p>
    <div class="card">__AGE_SVG__</div>
    <p class="takeaway">__AGE_TAKEAWAY__</p>
  </section>

  <section class="story">
    <h2>Blood sugar tells the clearest story</h2>
    <p class="sub">Share of people with diabetes at each blood glucose level (mg/dL, a recent blood-sugar reading).</p>
    <div class="card">__GLUCOSE_SVG__</div>
    <p class="takeaway">__GLUCOSE_TAKEAWAY__</p>
  </section>

  <section class="story">
    <h2>Weight matters too</h2>
    <p class="sub">Share of people with diabetes in each body-weight range (BMI).</p>
    <div class="card">__BMI_SVG__</div>
    <p class="takeaway">__BMI_TAKEAWAY__</p>
  </section>

  <section class="story">
    <h2>High blood pressure changes the picture</h2>
    <div class="compare-num">__HTN_RR__&times;</div>
    <p class="compare-sentence">__HTN_SENTENCE__</p>
    <div class="card">__HTN_SVG__</div>
  </section>

  <details class="details">
    <summary>The details: full ranking, smoking, and how these numbers were computed</summary>

    <h3>Everything that tracks with diabetes, ranked</h3>
    <p>Each measure below was compared against the diabetes outcome across all __TOTAL__ records (Pearson correlation: 0 means no relationship, higher means a stronger one). Only numeric measures can be ranked this way; things like smoking history are covered by the prevalence tools instead.</p>
    <div class="card">__CORR_SVG__</div>

    <h3>And smoking?</h3>
    <p>__SMOKING_NOTE__</p>

    <h3>How it works</h3>
    <div class="how">
      <p><span class="n">Step 1 — MCP server.</span> A Python (FastMCP) server exposes this dataset over the Model Context Protocol, stdio transport.</p>
      <p><span class="n">Step 2 — Guarded tools.</span> Five validated tools — overview, prevalence, group comparisons, risk profile, correlations. Inputs are checked before data is touched; there is no arbitrary code or query endpoint.</p>
      <p><span class="n">Step 3 — This view.</span> Every number and chart on this page is computed from the same CSV by scripts/build_dashboard.py, using the same analysis functions the MCP tools call — and drawn as inline SVG by the script itself, so the page needs no JavaScript, no CDN and no network access to display.</p>
    </div>

    <h3>About this data</h3>
    <p>The &ldquo;Diabetes prediction dataset&rdquo; was published on Kaggle in 2023 by Mohammed Mustafa: __TOTAL__ records with age, gender, body mass index, smoking history, high blood pressure, heart disease, HbA1c and blood glucose, and whether the person has diabetes. The associations shown are correlational — they describe this dataset, and do not by themselves prove cause and effect.</p>
  </details>

  <footer>
    <p>Research/education demo over a public dataset (Kaggle, 2023). Not medical advice, not a diagnostic tool, and not a prediction for any individual.</p>
    <p class="gen">Generated by scripts/build_dashboard.py from data/diabetes_prediction_dataset.csv — no hand-entered statistics, no external resources loaded.</p>
  </footer>

</div>
</body>
</html>
"""


def render(data):
    kpis = data["kpis"]
    html = HTML_TEMPLATE
    html = html.replace("__HEADLINE__", data["headline"])
    html = html.replace("__AGE_TAKEAWAY__", data["age_takeaway"])
    html = html.replace("__GLUCOSE_TAKEAWAY__", data["glucose_takeaway"])
    html = html.replace("__BMI_TAKEAWAY__", data["bmi_takeaway"])
    html = html.replace("__HTN_SENTENCE__", data["htn_sentence"])
    html = html.replace("__HTN_RR__", fmt_ratio(data["htn"]["relative_risk"]))
    html = html.replace("__SMOKING_NOTE__", data["smoking_note"])
    html = html.replace("__TOTAL__", f"{kpis['total']:,}")
    html = html.replace("__ONE_IN__", str(kpis["one_in"]))
    html = html.replace("__DOUGHNUT__",
                        doughnut_svg(kpis["prevalence_pct"]))
    html = html.replace("__AGE_SVG__",
                        vbar_chart(data["age"]["labels"],
                                   data["age"]["values"]))
    html = html.replace("__GLUCOSE_SVG__",
                        vbar_chart(data["glucose"]["labels"],
                                   data["glucose"]["values"]))
    html = html.replace("__BMI_SVG__",
                        vbar_chart(data["bmi"]["labels"],
                                   data["bmi"]["values"]))
    html = html.replace("__HTN_SVG__",
                        vbar_chart(data["htn"]["labels"],
                                   data["htn"]["values"],
                                   label_mode="all", max_bar_w=170))
    html = html.replace("__CORR_SVG__",
                        hbar_chart(data["correlations"]["labels"],
                                   data["correlations"]["values"]))
    return html


def main():
    data = compute_data()
    with open(OUT_PATH, "w") as fh:
        fh.write(render(data))
    k = data["kpis"]
    print(f"Wrote {OUT_PATH}")
    print(f"  records={k['total']:,}  with_diabetes={k['with_diabetes']:,}  "
          f"prevalence={pct(k['prevalence_pct'])}%  one_in={k['one_in']}")
    print(f"  headline: {data['headline']}")
    print(f"  age: first={data['age']['values'][0]}  peak={max(data['age']['values'])}")
    print(f"  glucose: low={data['glucose']['values'][0]}  "
          f"high={data['glucose']['values'][-1]}")
    print(f"  bmi: Normal={data['bmi']['values'][data['bmi']['labels'].index('Normal')]}  "
          f"Obese={data['bmi']['values'][data['bmi']['labels'].index('Obese')]}")
    print(f"  hypertension RR={data['htn']['relative_risk']}  "
          f"values={data['htn']['values']}")
    print(f"  top correlations: "
          f"{list(zip(data['correlations']['labels'], data['correlations']['values']))}")


if __name__ == "__main__":
    main()
