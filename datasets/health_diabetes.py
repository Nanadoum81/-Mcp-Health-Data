"""Healthcare dataset module: CDC BRFSS 2015 diabetes health indicators.

Data source: "Diabetes Health Indicators Dataset" on Kaggle, by Alex
Teboul — a cleaned extract of the CDC's Behavioral Risk Factor
Surveillance System (BRFSS) 2015 survey.
Kaggle: https://www.kaggle.com/datasets/alexteboul/diabetes-health-indicators-dataset
File:   diabetes_binary_health_indicators_BRFSS2015.csv (253,680 rows)

The outcome column is ``Diabetes_binary`` (1 = respondent reported a
diabetes diagnosis, 0 = no diabetes / only during pregnancy).

This module is the healthcare instance of the series pattern: loader +
schema + analysis functions + tool registration. The analysis functions
are plain Python (independently testable); the MCP tools are thin,
validated wrappers around them.
"""

import csv
import math
import os

from core.guard import ToolInputError, guarded, require_choice, require_int_range

DATA_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "data",
    "diabetes_binary_health_indicators_BRFSS2015.csv",
)

OUTCOME = "Diabetes_binary"
SOURCE = (
    "CDC Behavioral Risk Factor Surveillance System (BRFSS) 2015, via the "
    "'Diabetes Health Indicators Dataset' on Kaggle (by Alex Teboul): "
    "https://www.kaggle.com/datasets/alexteboul/diabetes-health-indicators-dataset"
)
DISCLAIMER = (
    "Empirical share of matching survey respondents who reported diabetes. "
    "Research/education demo over public survey data — not medical advice, "
    "not a diagnosis, and not a prediction for any individual."
)

# --------------------------------------------------------------------------
# Schema: friendly factor name -> how to read it from a row.
#   kind "binary": labels keyed by 0.0 / 1.0
#   kind "coded":  labels keyed by the survey code (Age, Income, ...)
#   kind "bmi":    derived from the numeric BMI column
# --------------------------------------------------------------------------

AGE_LABELS = {
    1.0: "18-24", 2.0: "25-29", 3.0: "30-34", 4.0: "35-39", 5.0: "40-44",
    6.0: "45-49", 7.0: "50-54", 8.0: "55-59", 9.0: "60-64", 10.0: "65-69",
    11.0: "70-74", 12.0: "75-79", 13.0: "80+",
}

INCOME_LABELS = {
    1.0: "Less than $10,000", 2.0: "$10,000-$14,999", 3.0: "$15,000-$19,999",
    4.0: "$20,000-$24,999", 5.0: "$25,000-$34,999", 6.0: "$35,000-$49,999",
    7.0: "$50,000-$74,999", 8.0: "$75,000 or more",
}

EDUCATION_LABELS = {
    1.0: "No formal schooling", 2.0: "Elementary (grades 1-8)",
    3.0: "Some high school (grades 9-11)", 4.0: "High school graduate / GED",
    5.0: "Some college (1-3 years)", 6.0: "College graduate (4+ years)",
}

GENHLTH_LABELS = {
    1.0: "Excellent", 2.0: "Very good", 3.0: "Good", 4.0: "Fair", 5.0: "Poor",
}

BMI_LABELS = ["Underweight", "Normal", "Overweight", "Obese"]


def _bmi_category(bmi):
    """Map a numeric BMI to its standard category label."""
    if bmi < 18.5:
        return "Underweight"
    if bmi < 25.0:
        return "Normal"
    if bmi < 30.0:
        return "Overweight"
    return "Obese"


def _binary(positive, negative):
    return {"kind": "binary", "labels": {0.0: negative, 1.0: positive}}


FACTORS = {
    "age": {"kind": "coded", "column": "Age", "labels": AGE_LABELS},
    "income": {"kind": "coded", "column": "Income", "labels": INCOME_LABELS},
    "education": {"kind": "coded", "column": "Education", "labels": EDUCATION_LABELS},
    "general_health": {"kind": "coded", "column": "GenHlth", "labels": GENHLTH_LABELS},
    "bmi_category": {"kind": "bmi", "column": "BMI", "labels": BMI_LABELS},
    "sex": {"kind": "binary", "column": "Sex",
            "labels": {0.0: "Female", 1.0: "Male"}},
    "smoker": dict(_binary("Smoker", "Non-smoker"), column="Smoker"),
    "physical_activity": dict(
        _binary("Physically active", "Not physically active"), column="PhysActivity"),
    "high_bp": dict(
        _binary("High blood pressure", "No high blood pressure"), column="HighBP"),
    "high_cholesterol": dict(
        _binary("High cholesterol", "No high cholesterol"), column="HighChol"),
    "heart_disease": dict(
        _binary("Heart disease or attack", "No heart disease or attack"),
        column="HeartDiseaseorAttack"),
    "stroke": dict(_binary("Had stroke", "No stroke"), column="Stroke"),
    "difficulty_walking": dict(
        _binary("Difficulty walking", "No difficulty walking"), column="DiffWalk"),
    "daily_fruit": dict(
        _binary("Eats fruit daily", "No daily fruit"), column="Fruits"),
    "daily_vegetables": dict(
        _binary("Eats vegetables daily", "No daily vegetables"), column="Veggies"),
    "heavy_alcohol": dict(
        _binary("Heavy alcohol use", "No heavy alcohol use"),
        column="HvyAlcoholConsump"),
    "healthcare_coverage": dict(
        _binary("Has healthcare coverage", "No healthcare coverage"),
        column="AnyHealthcare"),
    "skipped_doctor_cost": dict(
        _binary("Skipped doctor due to cost", "Did not skip doctor due to cost"),
        column="NoDocbcCost"),
}


def group_label(factor, row):
    """Return the display label of ``factor``'s group for one data row."""
    spec = FACTORS[factor]
    if spec["kind"] == "bmi":
        return _bmi_category(row["BMI"])
    return spec["labels"][row[spec["column"]]]


def factor_labels(factor):
    """All valid group labels for a factor, in display order."""
    spec = FACTORS[factor]
    if spec["kind"] == "bmi":
        return list(BMI_LABELS)
    return [spec["labels"][code] for code in sorted(spec["labels"])]


# --------------------------------------------------------------------------
# Loader
# --------------------------------------------------------------------------

def load_rows(path=DATA_PATH):
    """Load the CSV once and return (rows, missing_by_column).

    Rows are dicts of floats. Empty cells are counted as missing and the
    row value is set to None so analysis can skip it explicitly.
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
                else:
                    row[col] = float(value)
            rows.append(row)
    return rows, columns, missing


# --------------------------------------------------------------------------
# Analysis functions (plain Python — no MCP, independently testable)
# --------------------------------------------------------------------------

def _prevalence(rows_subset):
    """(respondents, with_diabetes, prevalence %) for a row subset."""
    total = len(rows_subset)
    with_diabetes = sum(1 for r in rows_subset if r[OUTCOME] == 1.0)
    pct = round(100.0 * with_diabetes / total, 2) if total else 0.0
    return total, with_diabetes, pct


def overview(rows, columns, missing):
    total, with_diabetes, pct = _prevalence(rows)
    return {
        "dataset": "Diabetes Health Indicators (BRFSS 2015)",
        "source": SOURCE,
        "rows": total,
        "columns": len(columns),
        "column_names": columns,
        "outcome": "Diabetes_binary (1 = reported diabetes diagnosis)",
        "respondents_with_diabetes": with_diabetes,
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
        groups.setdefault(label, []).append(row)
    results = []
    for label in factor_labels(factor):
        subset = groups.get(label, [])
        total, with_diabetes, pct = _prevalence(subset)
        results.append({
            "group": label,
            "respondents": total,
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
        "group_a": {"group": value_a, "respondents": total_a,
                    "with_diabetes": dia_a, "prevalence_pct": pct_a},
        "group_b": {"group": value_b, "respondents": total_b,
                    "with_diabetes": dia_b, "prevalence_pct": pct_b},
        "relative_risk_a_vs_b": relative_risk,
        "reading": (
            f"Diabetes prevalence in '{value_a}' is {relative_risk}x the "
            f"prevalence in '{value_b}' in this survey data."
        ),
    }


def risk_profile(rows, age=None, bmi_category=None, sex=None,
                 smoker=None, physical_activity=None, high_bp=None):
    """Empirical lookup: share of *matching respondents* with diabetes.

    This is a count over real survey records, not a model and not a
    prediction about any person.
    """
    filters = {}  # factor -> required label
    if age is not None:
        require_choice(age, factor_labels("age"), "age")
        filters["age"] = age
    if bmi_category is not None:
        require_choice(bmi_category, factor_labels("bmi_category"), "bmi_category")
        filters["bmi_category"] = bmi_category
    if sex is not None:
        require_choice(sex, factor_labels("sex"), "sex")
        filters["sex"] = sex
    for name, value in (("smoker", smoker),
                        ("physical_activity", physical_activity),
                        ("high_bp", high_bp)):
        if value is not None:
            if not isinstance(value, bool):
                raise ToolInputError(f"Invalid {name}: {value!r}. Must be true or false.")
            labels = FACTORS[name]["labels"]
            filters[name] = labels[1.0] if value else labels[0.0]
    if not filters:
        raise ToolInputError(
            "Provide at least one profile attribute "
            "(age, bmi_category, sex, smoker, physical_activity, high_bp)."
        )

    matched = [r for r in rows
               if all(group_label(f, r) == lbl for f, lbl in filters.items())]
    total, with_diabetes, pct = _prevalence(matched)
    _, _, baseline_pct = _prevalence(rows)
    return {
        "profile": filters,
        "matching_respondents": total,
        "with_diabetes": with_diabetes,
        "share_with_diabetes_pct": pct,
        "baseline_all_respondents_pct": baseline_pct,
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
    require_int_range(n, 1, len(columns) - 1, "n")
    outcome_values = [r[OUTCOME] for r in rows if r[OUTCOME] is not None]
    scored = []
    for col in columns:
        if col == OUTCOME:
            continue
        pairs = [(r[col], r[OUTCOME]) for r in rows
                 if r[col] is not None and r[OUTCOME] is not None]
        xs = [p[0] for p in pairs]
        ys = [p[1] for p in pairs]
        scored.append({"feature": col, "correlation": round(_pearson(xs, ys), 4)})
    scored.sort(key=lambda item: abs(item["correlation"]), reverse=True)
    return {
        "outcome": OUTCOME,
        "method": "Pearson correlation of each feature with Diabetes_binary "
                  "across all respondents",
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
        """Diabetes prevalence grouped by one factor (age, bmi_category,
        smoker, physical_activity, high_bp, income, sex, ...)."""
        return prevalence_by(rows, factor)

    @guarded
    def compare_groups_tool(factor: str, value_a: str, value_b: str):
        """Compare diabetes prevalence between two groups of one factor,
        with relative risk."""
        return compare_groups(rows, factor, value_a, value_b)

    @guarded
    def risk_profile_tool(age: str = None, bmi_category: str = None,
                          sex: str = None, smoker: bool = None,
                          physical_activity: bool = None,
                          high_bp: bool = None):
        """Share of survey respondents matching this profile who reported
        diabetes. Empirical lookup over real records — not medical advice."""
        return risk_profile(rows, age=age, bmi_category=bmi_category, sex=sex,
                            smoker=smoker, physical_activity=physical_activity,
                            high_bp=high_bp)

    @guarded
    def top_correlations_tool(n: int = 5):
        """The n features most correlated with diabetes in the data."""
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
