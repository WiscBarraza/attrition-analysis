from pathlib import Path

import pandas as pd
import pytest

from src.load_data import clean_employee_data, load_employee_data
from src.metrics import (
    attrition_by_department,
    attrition_by_overtime,
    attrition_rate,
    average_income_by_attrition,
    satisfaction_summary,
)

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "employees.csv"


@pytest.fixture
def sample_df():
    """Eight employees, small enough to check every answer by hand.

    Leavers: employees 1, 2, 5 and 8, so 4 of 8 (50%) left.
    """
    return pd.DataFrame(
        {
            "employee_id": [1, 2, 3, 4, 5, 6, 7, 8],
            "department": ["Sales", "Sales", "Sales", "HR", "HR", "HR", "IT", "IT"],
            "overtime": ["Yes", "Yes", "No", "No", "Yes", "No", "No", "No"],
            "job_satisfaction": [1, 2, 3, 4, 2, 3, 4, 3],
            "monthly_income": [3000, 4000, 5000, 6000, 3500, 7000, 8000, 6500],
            "attrition": ["Yes", "Yes", "No", "No", "Yes", "No", "No", "Yes"],
        }
    )


# ---------------------------------------------------------------------------
# Overall attrition rate
# ---------------------------------------------------------------------------

def test_attrition_rate_on_sample(sample_df):
    # 4 leavers out of 8 employees
    assert attrition_rate(sample_df) == 50.0


def test_attrition_rate_is_zero_when_nobody_leaves():
    df = pd.DataFrame({"employee_id": [1, 2], "attrition": ["No", "No"]})
    assert attrition_rate(df) == 0.0


def test_attrition_rate_is_100_when_everyone_leaves():
    df = pd.DataFrame({"employee_id": [1, 2], "attrition": ["Yes", "Yes"]})
    assert attrition_rate(df) == 100.0


def test_attrition_rate_rounds_to_two_decimals():
    # 1 of 3 = 33.333...%
    df = pd.DataFrame({"employee_id": [1, 2, 3], "attrition": ["Yes", "No", "No"]})
    assert attrition_rate(df) == 33.33


# ---------------------------------------------------------------------------
# Breakdowns: exact expected tables
# ---------------------------------------------------------------------------

def test_attrition_by_department_values_and_order(sample_df):
    # Sales 2/3, HR 1/3, IT 1/2; highest rate first
    result = attrition_by_department(sample_df)
    assert result.to_dict("records") == [
        {"department": "Sales", "employees": 3, "leavers": 2, "attrition_rate": 66.67},
        {"department": "IT", "employees": 2, "leavers": 1, "attrition_rate": 50.0},
        {"department": "HR", "employees": 3, "leavers": 1, "attrition_rate": 33.33},
    ]


def test_attrition_by_overtime_values(sample_df):
    # Overtime: 3/3 left. No overtime: 1/5 left.
    result = attrition_by_overtime(sample_df)
    assert result.to_dict("records") == [
        {"overtime": "No", "employees": 5, "leavers": 1, "attrition_rate": 20.0},
        {"overtime": "Yes", "employees": 3, "leavers": 3, "attrition_rate": 100.0},
    ]


def test_average_income_by_attrition_values(sample_df):
    # Leavers: (3000 + 4000 + 3500 + 6500) / 4 = 4250
    # Stayers: (5000 + 6000 + 7000 + 8000) / 4 = 6500
    result = average_income_by_attrition(sample_df)
    assert result.to_dict("records") == [
        {"attrition": "No", "avg_monthly_income": 6500.0},
        {"attrition": "Yes", "avg_monthly_income": 4250.0},
    ]


def test_satisfaction_summary_values(sample_df):
    # The rate is leavers / employees in that score group, not / all leavers.
    result = satisfaction_summary(sample_df)
    assert result.to_dict("records") == [
        {"job_satisfaction": 1, "total_employees": 1, "leavers": 1, "attrition_rate": 100.0},
        {"job_satisfaction": 2, "total_employees": 2, "leavers": 2, "attrition_rate": 100.0},
        {"job_satisfaction": 3, "total_employees": 3, "leavers": 1, "attrition_rate": 33.33},
        {"job_satisfaction": 4, "total_employees": 2, "leavers": 0, "attrition_rate": 0.0},
    ]


# ---------------------------------------------------------------------------
# Sanity rules every breakdown table must follow
# ---------------------------------------------------------------------------

BREAKDOWNS = [
    (attrition_by_department, "employees"),
    (attrition_by_overtime, "employees"),
    (satisfaction_summary, "total_employees"),
]


@pytest.mark.parametrize("metric, headcount_col", BREAKDOWNS)
def test_breakdown_covers_every_employee_and_leaver(sample_df, metric, headcount_col):
    result = metric(sample_df)
    assert result[headcount_col].sum() == len(sample_df)
    assert result["leavers"].sum() == (sample_df["attrition"] == "Yes").sum()


@pytest.mark.parametrize("metric, headcount_col", BREAKDOWNS)
def test_breakdown_rates_match_their_own_counts(sample_df, metric, headcount_col):
    result = metric(sample_df)
    assert (result["leavers"] <= result[headcount_col]).all()
    assert result["attrition_rate"].between(0, 100).all()
    expected = (result["leavers"] / result[headcount_col] * 100).round(2)
    assert (result["attrition_rate"] == expected).all()


# ---------------------------------------------------------------------------
# Real dataset: the numbers the report should show
# ---------------------------------------------------------------------------

@pytest.fixture
def real_df():
    return clean_employee_data(load_employee_data(DATA_PATH))


def test_real_data_overall_rate(real_df):
    assert len(real_df) == 30
    assert attrition_rate(real_df) == 43.33  # 13 of 30


def test_real_data_overtime_split(real_df):
    rates = attrition_by_overtime(real_df).set_index("overtime")["attrition_rate"]
    assert rates["Yes"] == 100.0
    assert rates["No"] == 0.0


def test_real_data_low_satisfaction_all_left(real_df):
    rates = satisfaction_summary(real_df).set_index("job_satisfaction")["attrition_rate"]
    assert rates[1] == 100.0
    assert rates[2] == 100.0
    assert rates[3] == 0.0
    assert rates[4] == 0.0


def test_real_data_leavers_earn_less(real_df):
    income = average_income_by_attrition(real_df).set_index("attrition")["avg_monthly_income"]
    assert income["Yes"] == 4415.38
    assert income["No"] == 6311.76


# ---------------------------------------------------------------------------
# Known bugs, not fixed yet. These are expected to fail.
# strict=True means pytest will flag them once the bug is fixed,
# so the marker can be removed.
# ---------------------------------------------------------------------------

@pytest.mark.xfail(strict=True, reason="Known bug: headcount skips rows with a missing employee_id")
def test_department_headcount_includes_missing_employee_id():
    df = pd.DataFrame(
        {
            "employee_id": [1, None, 3],
            "department": ["Sales", "Sales", "Sales"],
            "attrition": ["Yes", "No", "No"],
        }
    )
    result = attrition_by_department(df)
    assert result.loc[0, "employees"] == 3
    assert result.loc[0, "attrition_rate"] == 33.33


@pytest.mark.xfail(strict=True, reason="Known bug: empty data raises ZeroDivisionError")
def test_attrition_rate_on_empty_data_returns_zero():
    df = pd.DataFrame({"employee_id": [], "attrition": []})
    assert attrition_rate(df) == 0.0
