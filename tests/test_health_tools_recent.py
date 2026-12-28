"""Tests for the recent healthcare dataset tools (Diabetes Prediction
Dataset, Kaggle 2023).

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

from datasets.health_diabetes_recent import DATA_PATH, build_tools, load_rows

NUMERIC = {"age", "hypertension", "heart_disease", "bmi",
           "HbA1c_level", "blood_glucose_level", "diabetes"}


@pytest.fixture(scope="module")
def raw_rows():
    """The CSV read the plain way — the tests' independent source of truth."""
    rows = []
    with open(DATA_PATH, newline="") as fh:
        for raw in csv.DictReader(fh):
            rows.append({k: (float(v) if k in NUMERIC else v)
                         for k, v in raw.items()})
    return rows


@pytest.fixture(scope="module")
def tools():
    rows, columns, missing = load_rows()
    return build_tools(rows, columns, missing)


def _expected_prevalence(rows, predicate):
    subset = [r for r in rows if predicate(r)]
    dia = sum(1 for r in subset if r["diabetes"] == 1.0)
    return len(subset), dia, round(100.0 * dia / len(subset), 2)


# ---------------------------------------------------------------- overview

def test_overview_matches_data(tools, raw_rows):
    result = tools["dataset_overview"]()
    total, dia, pct = _expected_prevalence(raw_rows, lambda r: True)
    assert result["rows"] == 100000 == total
    assert result["columns"] == 9
    assert result["records_with_diabetes"] == dia
    assert result["overall_prevalence_pct"] == pct
    # The published file ships complete: no missing cells.
    assert all(count == 0 for count in result["missing_values_by_column"].values())


# ------------------------------------------------------------ prevalence_by

def test_prevalence_by_age_band(tools, raw_rows):
    result = tools["prevalence_by"](factor="age_band")
    assert "error" not in result
    assert sum(g["records"] for g in result["groups"]) == len(raw_rows)
    groups = {g["group"]: g for g in result["groups"]}
    total, dia, pct = _expected_prevalence(
        raw_rows, lambda r: 60.0 <= r["age"] < 70.0)
    assert groups["60-69"]["records"] == total
    assert groups["60-69"]["with_diabetes"] == dia
    assert groups["60-69"]["prevalence_pct"] == pct
    # Prevalence climbs steeply with age in this data.
    assert groups["80"]["prevalence_pct"] > groups["Under 20"]["prevalence_pct"]


def test_prevalence_by_bmi_category(tools, raw_rows):
    result = tools["prevalence_by"](factor="bmi_category")
    groups = {g["group"]: g for g in result["groups"]}
    total, dia, pct = _expected_prevalence(raw_rows, lambda r: r["bmi"] >= 30.0)
    assert groups["Obese"]["records"] == total
    assert groups["Obese"]["prevalence_pct"] == pct
    assert groups["Obese"]["prevalence_pct"] > groups["Normal"]["prevalence_pct"]


def test_prevalence_by_smoking_history(tools, raw_rows):
    result = tools["prevalence_by"](factor="smoking_history")
    assert "error" not in result
    groups = {g["group"]: g for g in result["groups"]}
    assert set(groups) == {"Never smoked", "Former smoker",
                           "Not current smoker", "Ever smoked",
                           "Current smoker", "No smoking info"}
    assert sum(g["records"] for g in result["groups"]) == len(raw_rows)
    total, dia, pct = _expected_prevalence(
        raw_rows, lambda r: r["smoking_history"] == "current")
    assert groups["Current smoker"]["records"] == total
    assert groups["Current smoker"]["prevalence_pct"] == pct


def test_prevalence_by_hba1c_band(tools, raw_rows):
    result = tools["prevalence_by"](factor="hba1c_band")
    groups = {g["group"]: g for g in result["groups"]}
    total, dia, pct = _expected_prevalence(
        raw_rows, lambda r: r["HbA1c_level"] >= 6.5)
    assert groups["6.5 or above"]["records"] == total
    assert groups["6.5 or above"]["prevalence_pct"] == pct
    # The diabetes-range HbA1c band dwarfs the normal band.
    assert groups["6.5 or above"]["prevalence_pct"] > \
        groups["Below 5.7"]["prevalence_pct"]


def test_prevalence_by_gender_and_hypertension(tools, raw_rows):
    result = tools["prevalence_by"](factor="gender")
    assert sum(g["records"] for g in result["groups"]) == len(raw_rows)
    result = tools["prevalence_by"](factor="hypertension")
    groups = {g["group"]: g for g in result["groups"]}
    total, dia, pct = _expected_prevalence(
        raw_rows, lambda r: r["hypertension"] == 1.0)
    assert groups["High blood pressure"]["records"] == total
    assert groups["High blood pressure"]["prevalence_pct"] == pct
    assert pct > groups["No high blood pressure"]["prevalence_pct"]


def test_prevalence_by_rejects_unknown_factor(tools):
    result = tools["prevalence_by"](factor="zipcode")
    assert "error" in result


# ------------------------------------------------------------ compare_groups

def test_compare_groups_smoking(tools, raw_rows):
    result = tools["compare_groups"](
        factor="smoking_history", value_a="Current smoker",
        value_b="Never smoked")
    assert "error" not in result
    _, _, pct_a = _expected_prevalence(
        raw_rows, lambda r: r["smoking_history"] == "current")
    _, _, pct_b = _expected_prevalence(
        raw_rows, lambda r: r["smoking_history"] == "never")
    assert result["group_a"]["prevalence_pct"] == pct_a
    assert result["group_b"]["prevalence_pct"] == pct_b
    assert result["relative_risk_a_vs_b"] == round(pct_a / pct_b, 3)


def test_compare_groups_rejects_bad_value_and_same_group(tools):
    assert "error" in tools["compare_groups"](
        factor="smoking_history", value_a="Current smoker", value_b="toddlers")
    assert "error" in tools["compare_groups"](
        factor="age_band", value_a="80", value_b="80")


# -------------------------------------------------------------- risk_profile

def test_risk_profile_matches_independent_count(tools, raw_rows):
    result = tools["risk_profile"](age_band="60-69", hypertension=True)
    assert "error" not in result
    total, dia, pct = _expected_prevalence(
        raw_rows,
        lambda r: 60.0 <= r["age"] < 70.0 and r["hypertension"] == 1.0)
    assert result["matching_records"] == total
    assert result["with_diabetes"] == dia
    assert result["share_with_diabetes_pct"] == pct
    # This profile sits above the all-record baseline in the data.
    assert pct > result["baseline_all_records_pct"]
    assert "not medical advice" in result["note"]


def test_risk_profile_full_profile(tools, raw_rows):
    result = tools["risk_profile"](
        age_band="60-69", bmi_category="Obese",
        smoking_history="Former smoker", hypertension=True)
    assert "error" not in result

    def match(r):
        return (60.0 <= r["age"] < 70.0 and r["bmi"] >= 30.0
                and r["smoking_history"] == "former"
                and r["hypertension"] == 1.0)

    total, dia, pct = _expected_prevalence(raw_rows, match)
    assert result["matching_records"] == total
    assert result["share_with_diabetes_pct"] == pct


def test_risk_profile_validation(tools):
    assert "error" in tools["risk_profile"]()  # no attributes at all
    assert "error" in tools["risk_profile"](age_band="toddlers")
    assert "error" in tools["risk_profile"](bmi_category="Huge")
    assert "error" in tools["risk_profile"](hypertension="yes")  # must be boolean
    assert "error" in tools["risk_profile"](gender="Unknown")


# ----------------------------------------------------------- top_correlations

def test_top_correlations(tools, raw_rows):
    result = tools["top_correlations"](n=5)
    assert "error" not in result
    top = result["top_factors"]
    assert len(top) == 5
    magnitudes = [abs(t["correlation"]) for t in top]
    assert magnitudes == sorted(magnitudes, reverse=True)
    # HbA1c's correlation recomputed independently with
    # statistics.correlation.
    hba1c_r = statistics.correlation(
        [r["HbA1c_level"] for r in raw_rows],
        [r["diabetes"] for r in raw_rows],
    )
    hba1c_entry = next(t for t in result["top_factors"]
                       if t["feature"] == "HbA1c_level")
    assert hba1c_entry["correlation"] == round(hba1c_r, 4)
    # Blood-sugar measures lead the ranking in this dataset.
    assert top[0]["feature"] in ("HbA1c_level", "blood_glucose_level")


def test_top_correlations_range_validation(tools):
    assert "error" in tools["top_correlations"](n=0)
    # Only 6 numeric features exist besides the outcome.
    assert "error" in tools["top_correlations"](n=7)
