"""Healthcare dataset module: Diabetes Prediction Dataset (Kaggle, 2023).

Data source: "Diabetes prediction dataset" on Kaggle, by Mohammed
Mustafa — 100,000 medical/demographic records with the fields gender,
age, hypertension, heart_disease, smoking_history, bmi, HbA1c_level,
blood_glucose_level, and the outcome ``diabetes`` (1 = person has
diabetes, 0 = no diabetes). Published on Kaggle in 2023 — the recent
counterpart to the 2015 BRFSS module in ``health_diabetes.py``.
Kaggle: https://www.kaggle.com/datasets/iammustafatz/diabetes-prediction-dataset
File:   diabetes_prediction_dataset.csv (100,000 rows)

This module is the second healthcare instance of the series pattern:
loader + schema + analysis functions + tool registration, built on the
unchanged ``core/`` guard layer. The analysis functions are plain
Python (independently testable); the MCP tools are thin, validated
wrappers around them.
"""

import csv
import math
import os

from core.guard import ToolInputError, guarded, require_choice, require_int_range

DATA_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "data",
    "diabetes_prediction_dataset.csv",
)

OUTCOME = "diabetes"
NUMERIC_COLUMNS = {
    "age", "hypertension", "heart_disease", "bmi",
    "HbA1c_level", "blood_glucose_level", "diabetes",
}
SOURCE = (
    "'Diabetes prediction dataset' on Kaggle (by Mohammed Mustafa, "
    "published 2023): "
    "https://www.kaggle.com/datasets/iammustafatz/diabetes-prediction-dataset"
)
DISCLAIMER = (
    "Empirical share of matching records in this dataset that have "
    "diabetes. Research/education demo over a public dataset — not "
    "medical advice, not a diagnosis, and not a prediction for any "
    "individual."
)

# --------------------------------------------------------------------------
# Schema: friendly factor name -> how to read it from a row.
#   kind "binary":  0.0 / 1.0 columns with display labels
#   kind "text":    string column mapped through a label table
#   kind "derived": label computed from a numeric column by a function
# --------------------------------------------------------------------------

AGE_BAND_LABELS = [
    "Under 20", "20-29", "30-39", "40-49",
    "50-59", "60-69", "70-79", "80",
]

BMI_LABELS = ["Underweight", "Normal", "Overweight", "Obese"]

SMOKING_LABELS = {
    "never": "Never smoked",
    "former": "Former smoker",
    "not current": "Not current smoker",
    "ever": "Ever smoked",
    "current": "Current smoker",
    "No Info": "No smoking info",
}
SMOKING_ORDER = [
    "Never smoked", "Former smoker", "Not current smoker",
    "Ever smoked", "Current smoker", "No smoking info",
]

HBA1C_LABELS = ["Below 5.7", "5.7 to 6.4", "6.5 or above"]
GLUCOSE_LABELS = ["Below 140", "140 to 199", "200 or above"]
GENDER_ORDER = ["Female", "Male", "Other"]


def _age_band(age):
    if age < 20:
        return "Under 20"
    if age < 30:
        return "20-29"
    if age < 40:
        return "30-39"
    if age < 50:
        return "40-49"
    if age < 60:
        return "50-59"
    if age < 70:
        return "60-69"
    if age < 80:
        return "70-79"
    return "80"


def _bmi_category(bmi):
    """Map a numeric BMI to its standard category label."""
    if bmi < 18.5:
        return "Underweight"
    if bmi < 25.0:
        return "Normal"
    if bmi < 30.0:
        return "Overweight"
    return "Obese"


def _hba1c_band(value):
    """ADA-style bands: <5.7 normal, 5.7-6.4 prediabetes range, >=6.5
    diabetes range."""
    if value < 5.7:
        return "Below 5.7"
    if value < 6.5:
        return "5.7 to 6.4"
    return "6.5 or above"


def _glucose_band(value):
    if value < 140:
        return "Below 140"
    if value < 200:
        return "140 to 199"
    return "200 or above"


def _binary(positive, negative):
    return {"kind": "binary", "labels": {0.0: negative, 1.0: positive}}


FACTORS = {
    "age_band": {"kind": "derived", "column": "age",
                 "fn": _age_band, "labels": AGE_BAND_LABELS},
    "bmi_category": {"kind": "derived", "column": "bmi",
                     "fn": _bmi_category, "labels": BMI_LABELS},
    "hba1c_band": {"kind": "derived", "column": "HbA1c_level",
                   "fn": _hba1c_band, "labels": HBA1C_LABELS},
    "glucose_band": {"kind": "derived", "column": "blood_glucose_level",
                     "fn": _glucose_band, "labels": GLUCOSE_LABELS},
    "smoking_history": {"kind": "text", "column": "smoking_history",
                        "labels": SMOKING_LABELS, "order": SMOKING_ORDER},
    "gender": {"kind": "text", "column": "gender",
               "labels": {g: g for g in GENDER_ORDER}, "order": GENDER_ORDER},
    "hypertension": dict(
        _binary("High blood pressure", "No high blood pressure"),
        column="hypertension"),
    "heart_disease": dict(
        _binary("Heart disease", "No heart disease"), column="heart_disease"),
}


def group_label(factor, row):
    """Return the display label of ``factor``'s group for one data row."""
    spec = FACTORS[factor]
    value = row[spec["column"]]
    if value is None:
        return None
    if spec["kind"] == "derived":
        return spec["fn"](value)
    if spec["kind"] == "text":
        return spec["labels"][value]
    return spec["labels"][value]  # binary: labels keyed by 0.0 / 1.0


def factor_labels(factor):
    """All valid group labels for a factor, in display order."""
    spec = FACTORS[factor]
    if spec["kind"] == "text":
        return list(spec["order"])
    if spec["kind"] == "derived":
        return list(spec["labels"])
    return [spec["labels"][code] for code in sorted(spec["labels"])]


# --------------------------------------------------------------------------
# Loader
# --------------------------------------------------------------------------

def load_rows(path=DATA_PATH):
    """Load the CSV once and return (rows, columns, missing_by_column).

    Numeric columns are parsed to floats; text columns (gender,
    smoking_history) stay strings. Empty cells are counted as missing
    and set to None so analysis can skip them explicitly.
    """
    rows = []
    missing = {}
    with open(path, newline="") as fh:
        reader = csv.DictReader(fh)
        columns = reader.fieldnames
        for col in columns:
            missing[col] = 0
        for raw in reader:
            row = {}
            for col in columns:
                value = raw[col]
                if value is None or value.strip() == "":
                    missing[col] += 1
                    row[col] = None
                elif col in NUMERIC_COLUMNS:
                    row[col] = float(value)
                else:
                    row[col] = value.strip()
            rows.append(row)
    return rows, columns, missing


# --------------------------------------------------------------------------
# Analysis functions (plain Python — no MCP, independently testable)
# --------------------------------------------------------------------------

def _prevalence(rows_subset):
    """(records, with_diabetes, prevalence %) for a row subset."""
    total = len(rows_subset)
    with_diabetes = sum(1 for r in rows_subset if r[OUTCOME] == 1.0)
    pct = round(100.0 * with_diabetes / total, 2) if total else 0.0
    return total, with_diabetes, pct


def overview(rows, columns, missing):
    total, with_diabetes, pct = _prevalence(rows)
    return {
        "dataset": "Diabetes Prediction Dataset (Kaggle, 2023)",
        "source": SOURCE,
        "rows": total,
        "columns": len(columns),
        "column_names": columns,
        "outcome": "diabetes (1 = person has diabetes)",
        "records_with_diabetes": with_diabetes,
        "overall_prevalence_pct": pct,
        "missing_values_by_column": missing,
        "available_factors": sorted(FACTORS),
        "disclaimer": DISCLAIMER,
    }


def prevalence_by(rows, factor):
    require_choice(factor, sorted(FACTORS), "factor")
    groups = {}
    for row in rows:
        if row[OUTCOME] is None:
            continue
        label = group_label(factor, row)
        if label is None:
            continue
        groups.setdefault(label, []).append(row)
    results = []
    for label in factor_labels(factor):
        subset = groups.get(label, [])
        total, with_diabetes, pct = _prevalence(subset)
        results.append({
            "group": label,
            "records": total,
            "with_diabetes": with_diabetes,
            "prevalence_pct": pct,
        })
    return {"factor": factor, "groups": results}


def compare_groups(rows, factor, value_a, value_b):
    require_choice(factor, sorted(FACTORS), "factor")
    labels = factor_labels(factor)
    require_choice(value_a, labels, f"value_a for factor '{factor}'")
    require_choice(value_b, labels, f"value_b for factor '{factor}'")
    if value_a == value_b:
        raise ToolInputError("value_a and value_b must be two different groups.")

    def stats(label):
        subset = [r for r in rows if group_label(factor, r) == label]
        return _prevalence(subset)

    total_a, dia_a, pct_a = stats(value_a)
    total_b, dia_b, pct_b = stats(value_b)
    relative_risk = round(pct_a / pct_b, 3) if pct_b else None
    return {
        "factor": factor,
        "group_a": {"group": value_a, "records": total_a,
                    "with_diabetes": dia_a, "prevalence_pct": pct_a},
        "group_b": {"group": value_b, "records": total_b,
                    "with_diabetes": dia_b, "prevalence_pct": pct_b},
        "relative_risk_a_vs_b": relative_risk,
        "reading": (
            f"Diabetes prevalence in '{value_a}' is {relative_risk}x the "
            f"prevalence in '{value_b}' in this dataset."
        ),
    }


def risk_profile(rows, age_band=None, bmi_category=None, gender=None,
                 smoking_history=None, hypertension=None, heart_disease=None):
    """Empirical lookup: share of *matching records* that have diabetes.

    This is a count over real dataset records, not a model and not a
    prediction about any person.
    """
    filters = {}  # factor -> required label
    if age_band is not None:
        require_choice(age_band, factor_labels("age_band"), "age_band")
        filters["age_band"] = age_band
    if bmi_category is not None:
        require_choice(bmi_category, factor_labels("bmi_category"), "bmi_category")
        filters["bmi_category"] = bmi_category
    if gender is not None:
        require_choice(gender, factor_labels("gender"), "gender")
        filters["gender"] = gender
    if smoking_history is not None:
        require_choice(
            smoking_history, factor_labels("smoking_history"), "smoking_history")
        filters["smoking_history"] = smoking_history
    for name, value in (("hypertension", hypertension),
                        ("heart_disease", heart_disease)):
        if value is not None:
            if not isinstance(value, bool):
                raise ToolInputError(f"Invalid {name}: {value!r}. Must be true or false.")
            labels = FACTORS[name]["labels"]
            filters[name] = labels[1.0] if value else labels[0.0]
    if not filters:
        raise ToolInputError(
            "Provide at least one profile attribute "
            "(age_band, bmi_category, gender, smoking_history, "
            "hypertension, heart_disease)."
        )

    matched = [r for r in rows
               if all(group_label(f, r) == lbl for f, lbl in filters.items())]
    total, with_diabetes, pct = _prevalence(matched)
    _, _, baseline_pct = _prevalence(rows)
    return {
        "profile": filters,
        "matching_records": total,
        "with_diabetes": with_diabetes,
        "share_with_diabetes_pct": pct,
        "baseline_all_records_pct": baseline_pct,
        "note": DISCLAIMER,
    }


def _pearson(xs, ys):
    n = len(xs)
    if n == 0:
        return 0.0
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    cov = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    var_x = sum((x - mean_x) ** 2 for x in xs)
    var_y = sum((y - mean_y) ** 2 for y in ys)
    if var_x == 0 or var_y == 0:
        return 0.0
    return cov / math.sqrt(var_x * var_y)


def top_correlations(rows, columns, n=5):
    numeric = [c for c in columns if c in NUMERIC_COLUMNS and c != OUTCOME]
    require_int_range(n, 1, len(numeric), "n")
    scored = []
    for col in numeric:
        pairs = [(r[col], r[OUTCOME]) for r in rows
                 if r[col] is not None and r[OUTCOME] is not None]
        xs = [p[0] for p in pairs]
        ys = [p[1] for p in pairs]
        scored.append({"feature": col, "correlation": round(_pearson(xs, ys), 4)})
    scored.sort(key=lambda item: abs(item["correlation"]), reverse=True)
    return {
        "outcome": OUTCOME,
        "method": "Pearson correlation of each numeric feature with the "
                  "diabetes outcome across all records (text fields such "
                  "as gender and smoking history are not numeric and are "
                  "covered by the prevalence tools instead)",
        "top_factors": scored[:n],
    }


# --------------------------------------------------------------------------
# MCP tool registration (thin, guarded wrappers over the analysis above)
# --------------------------------------------------------------------------

def build_tools(rows, columns, missing):
    """Return {name: callable} for every tool this dataset exposes."""

    @guarded
    def dataset_overview():
        """Describe the dataset: size, columns, source, missing values."""
        return overview(rows, columns, missing)

    @guarded
    def prevalence_by_tool(factor: str):
        """Diabetes prevalence grouped by one factor (age_band,
        bmi_category, hba1c_band, glucose_band, smoking_history,
        gender, hypertension, heart_disease)."""
        return prevalence_by(rows, factor)

    @guarded
    def compare_groups_tool(factor: str, value_a: str, value_b: str):
        """Compare diabetes prevalence between two groups of one factor,
        with relative risk."""
        return compare_groups(rows, factor, value_a, value_b)

    @guarded
    def risk_profile_tool(age_band: str = None, bmi_category: str = None,
                          gender: str = None, smoking_history: str = None,
                          hypertension: bool = None,
                          heart_disease: bool = None):
        """Share of dataset records matching this profile that have
        diabetes. Empirical lookup over real records — not medical
        advice and not a prediction."""
        return risk_profile(rows, age_band=age_band, bmi_category=bmi_category,
                            gender=gender, smoking_history=smoking_history,
                            hypertension=hypertension,
                            heart_disease=heart_disease)

    @guarded
    def top_correlations_tool(n: int = 5):
        """The n numeric features most correlated with diabetes."""
        return top_correlations(rows, columns, n)

    return {
        "dataset_overview": dataset_overview,
        "prevalence_by": prevalence_by_tool,
        "compare_groups": compare_groups_tool,
        "risk_profile": risk_profile_tool,
        "top_correlations": top_correlations_tool,
    }


def register_tools(mcp, rows, columns, missing):
    """Attach this dataset's tools to a FastMCP server instance."""
    for name, fn in build_tools(rows, columns, missing).items():
        mcp.tool(name=name)(fn)
