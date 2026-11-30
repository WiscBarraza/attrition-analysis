import pandas as pd
import pytest

from src.load_data import REQUIRED_COLUMNS, clean_employee_data


def make_raw(**overrides):
    """One valid raw employee row; pass keyword arguments to change fields."""
    row = {
        "employee_id": 1,
        "department": "Sales",
        "age": 30,
        "monthly_income": 5000,
        "job_satisfaction": 3,
        "overtime": "No",
        "travel_frequency": "Rarely",
        "years_at_company": 2,
        "attrition": "No",
    }
    row.update(overrides)
    return pd.DataFrame([row])


def test_missing_required_column_raises():
    df = make_raw().drop(columns=["overtime"])
    with pytest.raises(ValueError, match="overtime"):
        clean_employee_data(df)


def test_cleaning_keeps_raw_column_names():
    assert list(clean_employee_data(make_raw()).columns) == REQUIRED_COLUMNS


def test_attrition_values_are_standardised():
    # Metrics only count exactly "Yes", so " yes " must become "Yes".
    df = pd.concat([make_raw(attrition=" yes "), make_raw(attrition="NO")])
    assert list(clean_employee_data(df)["attrition"]) == ["Yes", "No"]


def test_text_columns_are_trimmed():
    cleaned = clean_employee_data(make_raw(department=" Sales ", overtime="Yes "))
    assert cleaned.loc[0, "department"] == "Sales"
    assert cleaned.loc[0, "overtime"] == "Yes"


def test_missing_values_get_documented_defaults():
    df = pd.concat(
        [
            make_raw(department=None, overtime=None, travel_frequency=None,
                     job_satisfaction=None, monthly_income=None),
            make_raw(monthly_income=4000),
            make_raw(monthly_income=6000),
        ],
        ignore_index=True,
    )
    cleaned = clean_employee_data(df)
    assert cleaned.loc[0, "department"] == "Unknown"
    assert cleaned.loc[0, "overtime"] == "No"
    assert cleaned.loc[0, "travel_frequency"] == "Rarely"
    assert cleaned.loc[0, "job_satisfaction"] == 3
    assert cleaned.loc[0, "monthly_income"] == 5000  # median of 4000 and 6000


def test_cleaning_does_not_modify_the_original():
    raw = make_raw(department=" Sales ")
    clean_employee_data(raw)
    assert raw.loc[0, "department"] == " Sales "
