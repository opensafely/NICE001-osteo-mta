"""Keep controls who pass every check on their case's fracture date.

This script joins the provisional matches to the control characteristics
measured on that date. It keeps controls who pass all eligibility and
matching checks, and keeps cases with at least one eligible control.

The QA output counts how many provisional controls fail each check.
A control can fail more than one check.
"""

from argparse import ArgumentParser
from pathlib import Path

import pandas as pd


parser = ArgumentParser()
window = parser.add_mutually_exclusive_group()
window.add_argument("--july", action="store_true")
window.add_argument("--april", action="store_true")
window.add_argument("--july-quarter", action="store_true")
window.add_argument("--first-half", action="store_true")
window.add_argument("--october", action="store_true")
window.add_argument("--january-quarter", action="store_true")
window.add_argument("--period")
parser.add_argument(
    "--fracture-type",
    choices=("hip", "wrist", "vertebral", "prox_humerus"),
    default="hip",
)
args = parser.parse_args()
fracture_type = args.fracture_type

if args.first_half:
    period = "first_half_2024"
elif args.july:
    period = "july_2024"
elif args.april:
    period = "april_2024"
elif args.july_quarter:
    period = "july_quarter_2024"
elif args.october:
    period = "october_2024"
elif args.january_quarter:
    period = "january_quarter_2024"
elif args.period:
    period = args.period
else:
    period = "2024"

MATCHED_CASES_FILE = Path(f"output/matched_cases_{fracture_type}_{period}.arrow")
MATCHED_CONTROLS_FILE = Path(f"output/matched_matches_{fracture_type}_{period}.arrow")
EXACT_ATTRIBUTES_FILE = Path(
    f"output/{fracture_type}_matched_control_attributes_{period}.csv.gz"
)

FINAL_CASES_FILE = Path(f"output/final_matched_cases_{fracture_type}_{period}.arrow")
FINAL_CONTROLS_FILE = Path(f"output/final_matched_controls_{fracture_type}_{period}.arrow")
FINAL_COMBINED_FILE = Path(f"output/final_matched_combined_{fracture_type}_{period}.arrow")
QA_FILE = Path(f"output/final_{fracture_type}_matching_{period}_qa.csv")


def as_boolean(series):
    if pd.api.types.is_bool_dtype(series):
        return series.fillna(False)

    return (
        series.astype("string")
        .str.upper()
        .isin(["T", "TRUE", "1"])
    )


def as_integer(series):
    return pd.to_numeric(
        series,
        errors="coerce",
    ).astype("Int64")


def as_text(series):
    return (
        series.astype("string")
        .str.strip()
        .str.lower()
    )


cases = pd.read_feather(MATCHED_CASES_FILE)
controls = pd.read_feather(MATCHED_CONTROLS_FILE)
exact = pd.read_csv(EXACT_ATTRIBUTES_FILE)

for frame in (cases, controls, exact):
    frame["patient_id"] = as_integer(frame["patient_id"])
    frame["set_id"] = as_integer(frame["set_id"])

cases["index_date"] = pd.to_datetime(
    cases["index_date"],
    errors="coerce",
)
controls["index_date"] = pd.to_datetime(
    controls["index_date"],
    errors="coerce",
)
exact["index_date"] = pd.to_datetime(
    exact["index_date"],
    errors="coerce",
)

exact = exact.rename(
    columns={"index_date": "exact_index_date"}
)

# Join the recheck to the provisional pair and keep rows with missing results
# so the failed checks are counted in QA.
controls = controls.merge(
    exact,
    on=["patient_id", "set_id"],
    how="left",
    validate="one_to_one",
)

case_attributes = cases[
    [
        "set_id",
        "index_date",
        "age",
        "sex",
        "practice",
        "care_home",
    ]
].rename(
    columns={
        "index_date": "case_index_date",
        "age": "case_age",
        "sex": "case_sex",
        "practice": "case_practice",
        "care_home": "case_care_home",
    }
)

controls = controls.merge(
    case_attributes,
    on="set_id",
    how="left",
    validate="many_to_one",
)

controls["age_at_index"] = as_integer(
    controls["age_at_index"]
)
controls["case_age"] = as_integer(controls["case_age"])
controls["practice_at_index"] = as_integer(
    controls["practice_at_index"]
)
controls["case_practice"] = as_integer(
    controls["case_practice"]
)

# Require the case, matcher and ehrQL recheck dates to agree.
controls["passes_index_date_check"] = (
    controls["index_date"].eq(
        controls["exact_index_date"]
    )
    & controls["index_date"].eq(
        controls["case_index_date"]
    )
).fillna(False)

controls["passes_age_check"] = (
    controls["age_at_index"].between(50, 99)
    & controls["case_age"].between(50, 99)
    & (
        controls["age_at_index"]
        - controls["case_age"]
    ).abs().le(3)
).fillna(False)

controls["passes_sex_check"] = as_text(controls["sex_at_index"]).isin(
    ["male", "female"]
) & as_text(
    controls["sex_at_index"]
).eq(
    as_text(controls["case_sex"])
).fillna(False)

controls["passes_practice_check"] = controls[
    "practice_at_index"
].eq(
    controls["case_practice"]
).fillna(False)

controls["passes_care_home_check"] = as_text(
    controls["care_home_at_index"]
).eq(
    as_text(controls["case_care_home"])
).fillna(False)

controls["passes_registration_check"] = as_boolean(
    controls["has_6m_registration_at_index"]
)

controls["passes_fracture_history_check"] = as_boolean(
    controls[f"no_{fracture_type}_fracture_6m_index"]
)

# Every check must pass for a provisional control to stay matched.

check_columns = [
    "passes_index_date_check",
    "passes_age_check",
    "passes_sex_check",
    "passes_practice_check",
    "passes_care_home_check",
    "passes_registration_check",
    "passes_fracture_history_check",
]

controls["passes_all_exact_date_checks"] = controls[
    check_columns
].all(axis=1)

eligible_controls = controls.loc[
    controls["passes_all_exact_date_checks"]
].copy()

# One passing control is enough to keep a case in the final cohort.
final_match_counts = (
    eligible_controls
    .groupby("set_id")
    .size()
    .astype("Int64")
)

final_cases = cases.loc[
    cases["set_id"].isin(final_match_counts.index)
].copy()

final_cases["match_counts"] = as_integer(
    final_cases["set_id"].map(final_match_counts)
)

eligible_controls["anchor_age"] = eligible_controls["age"]
eligible_controls["anchor_practice"] = eligible_controls[
    "practice"
]
eligible_controls["anchor_care_home"] = eligible_controls[
    "care_home"
]

eligible_controls["age"] = eligible_controls["age_at_index"]
eligible_controls["sex"] = eligible_controls["sex_at_index"]
eligible_controls["practice"] = eligible_controls[
    "practice_at_index"
]
eligible_controls["care_home"] = eligible_controls[
    "care_home_at_index"
]
eligible_controls["fracture_type"] = fracture_type
eligible_controls["match_counts"] = as_integer(
    eligible_controls["set_id"].map(final_match_counts)
)

final_controls = eligible_controls.loc[
    eligible_controls["set_id"].isin(final_cases["set_id"])
].copy()

final_output_columns = [
    "patient_id",
    "index_date",
    "fracture_type",
    "age",
    "sex",
    "practice",
    "care_home",
    "set_id",
    "case",
    "match_counts",
]

final_cases = final_cases[final_output_columns].copy()
final_controls = final_controls[final_output_columns].copy()

final_combined = pd.concat(
    [final_cases, final_controls],
    ignore_index=True,
    sort=False,
)

final_combined = final_combined.sort_values(
    ["set_id", "case", "patient_id"],
    ascending=[True, False, True],
).reset_index(drop=True)

final_cases.reset_index(drop=True).to_feather(
    FINAL_CASES_FILE
)
final_controls.reset_index(drop=True).to_feather(
    FINAL_CONTROLS_FILE
)
final_combined.to_feather(FINAL_COMBINED_FILE)

# Eligibility checks can overlap, so a pair can contribute to several counts.
qa_metrics = {
    "provisional_matched_cases": len(cases),
    "provisional_matched_controls": len(controls),
    "controls_passing_all_exact_date_checks": len(
        eligible_controls
    ),
    "controls_failing_index_date_check": (
        ~controls["passes_index_date_check"]
    ).sum(),
    "controls_failing_age_check": (
        ~controls["passes_age_check"]
    ).sum(),
    "controls_failing_sex_check": (
        ~controls["passes_sex_check"]
    ).sum(),
    "controls_failing_practice_check": (
        ~controls["passes_practice_check"]
    ).sum(),
    "controls_failing_care_home_check": (
        ~controls["passes_care_home_check"]
    ).sum(),
    "controls_failing_registration_check": (
        ~controls["passes_registration_check"]
    ).sum(),
    "controls_failing_fracture_history_check": (
        ~controls["passes_fracture_history_check"]
    ).sum(),
    "final_matched_cases": len(final_cases),
    "final_matched_controls": len(final_controls),
    "cases_losing_all_controls": len(cases) - len(final_cases),
}

for number_of_controls in range(1, 5):
    qa_metrics[
        f"cases_with_{number_of_controls}_final_controls"
    ] = (final_match_counts == number_of_controls).sum()

qa = pd.DataFrame(
    {
        "metric": qa_metrics.keys(),
        "value": qa_metrics.values(),
    }
)

qa.to_csv(QA_FILE, index=False)
