"""Tests for the healthcare dataset tools.

Expected values are computed independently from the raw CSV inside the
tests (separate code path from the module under test), so a wrong
analysis function cannot agree with itself.
"""

import csv
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest

from datasets.health_diabetes import DATA_PATH, build_tools, load_rows


@pytest.fixture(scope="module")
def raw_rows():
    """The CSV read the plain way — the tests' independent source of truth."""
    with open(DATA_PATH, newline="") as fh:
        return [{k: float(v) for k, v in row.items()}
                for row in csv.DictReader(fh)]


@pytest.fixture(scope="module")
def tools():
    rows, columns, missing = load_rows()
    return build_tools(rows, columns, missing)


def _expected_prevalence(rows, predicate):
    subset = [r for r in rows if predicate(r)]
    dia = sum(1 for r in subset if r["Diabetes_binary"] == 1.0)
    return len(subset), dia, round(100.0 * dia / len(subset), 2)


# ---------------------------------------------------------------- overview

def test_overview_matches_data(tools, raw_rows):
    result = tools["dataset_overview"]()
    total, dia, pct = _expected_prevalence(raw_rows, lambda r: True)
    assert result["rows"] == 253680 == total
    assert result["columns"] == 22
    assert result["respondents_with_diabetes"] == dia
    assert result["overall_prevalence_pct"] == pct
    # The cleaned BRFSS extract ships complete: no missing cells.
    assert all(count == 0 for count in result["missing_values_by_column"].values())


# ------------------------------------------------------------ prevalence_by

def test_prevalence_by_smoker(tools, raw_rows):
    result = tools["prevalence_by"](factor="smoker")
    assert "error" not in result
    groups = {g["group"]: g for g in result["groups"]}
    for label, code in (("Smoker", 1.0), ("Non-smoker", 0.0)):
        total, dia, pct = _expected_prevalence(
            raw_rows, lambda r, c=code: r["Smoker"] == c)
        assert groups[label]["respondents"] == total
        assert groups[label]["with_diabetes"] == dia
        assert groups[label]["prevalence_pct"] == pct
    # Smokers show higher prevalence than non-smokers in this data.
    assert groups["Smoker"]["prevalence_pct"] > groups["Non-smoker"]["prevalence_pct"]


def test_prevalence_by_age_groups_cover_everyone(tools, raw_rows):
    result = tools["prevalence_by"](factor="age")
    assert sum(g["respondents"] for g in result["groups"]) == len(raw_rows)
    by_group = {g["group"]: g["prevalence_pct"] for g in result["groups"]}
    assert by_group["80+"] > by_group["18-24"]


def test_prevalence_by_bmi_category(tools, raw_rows):
    result = tools["prevalence_by"](factor="bmi_category")
    groups = {g["group"]: g for g in result["groups"]}
    total, dia, pct = _expected_prevalence(raw_rows, lambda r: r["BMI"] >= 30.0)
    assert groups["Obese"]["respondents"] == total
    assert groups["Obese"]["prevalence_pct"] == pct
    assert groups["Obese"]["prevalence_pct"] > groups["Normal"]["prevalence_pct"]


def test_prevalence_by_rejects_unknown_factor(tools):
    result = tools["prevalence_by"](factor="zipcode")
    assert "error" in result


# ------------------------------------------------------------ compare_groups

def test_compare_groups_age(tools, raw_rows):
    result = tools["compare_groups"](
        factor="age", value_a="80+", value_b="18-24")
    assert "error" not in result
    _, _, pct_a = _expected_prevalence(raw_rows, lambda r: r["Age"] == 13.0)
    _, _, pct_b = _expected_prevalence(raw_rows, lambda r: r["Age"] == 1.0)
    assert result["group_a"]["prevalence_pct"] == pct_a
    assert result["group_b"]["prevalence_pct"] == pct_b
    assert result["relative_risk_a_vs_b"] == round(pct_a / pct_b, 3)
    assert result["relative_risk_a_vs_b"] > 1


def test_compare_groups_rejects_bad_value_and_same_group(tools):
    assert "error" in tools["compare_groups"](
        factor="age", value_a="80+", value_b="toddlers")
    assert "error" in tools["compare_groups"](
        factor="age", value_a="80+", value_b="80+")


# -------------------------------------------------------------- risk_profile

def test_risk_profile_matches_independent_count(tools, raw_rows):
    result = tools["risk_profile"](smoker=True, physical_activity=False)
    assert "error" not in result
    total, dia, pct = _expected_prevalence(
        raw_rows, lambda r: r["Smoker"] == 1.0 and r["PhysActivity"] == 0.0)
    assert result["matching_respondents"] == total
    assert result["with_diabetes"] == dia
    assert result["share_with_diabetes_pct"] == pct
    # This profile sits above the all-respondent baseline in the data.
    assert pct > result["baseline_all_respondents_pct"]
    assert "not medical advice" in result["note"]


def test_risk_profile_full_profile(tools, raw_rows):
    result = tools["risk_profile"](
        age="60-64", bmi_category="Obese", high_bp=True)
    assert "error" not in result

    def match(r):
        return (r["Age"] == 9.0 and r["BMI"] >= 30.0 and r["HighBP"] == 1.0)

    total, dia, pct = _expected_prevalence(raw_rows, match)
    assert result["matching_respondents"] == total
    assert result["share_with_diabetes_pct"] == pct


def test_risk_profile_validation(tools):
    assert "error" in tools["risk_profile"]()  # no attributes at all
    assert "error" in tools["risk_profile"](age="toddlers")
    assert "error" in tools["risk_profile"](bmi_category="Huge")
    assert "error" in tools["risk_profile"](smoker="yes")  # must be boolean


# ----------------------------------------------------------- top_correlations

def test_top_correlations(tools, raw_rows):
    result = tools["top_correlations"](n=5)
    assert "error" not in result
    top = result["top_factors"]
    assert len(top) == 5
    magnitudes = [abs(t["correlation"]) for t in top]
    assert magnitudes == sorted(magnitudes, reverse=True)
    # BMI's correlation recomputed independently with statistics.correlation.
    bmi_r = statistics.correlation(
        [r["BMI"] for r in raw_rows],
        [r["Diabetes_binary"] for r in raw_rows],
    )
    bmi_entry = next(t for t in result["top_factors"]
                     if t["feature"] == "BMI")
    assert bmi_entry["correlation"] == round(bmi_r, 4)


def test_top_correlations_range_validation(tools):
    assert "error" in tools["top_correlations"](n=0)
    assert "error" in tools["top_correlations"](n=22)
