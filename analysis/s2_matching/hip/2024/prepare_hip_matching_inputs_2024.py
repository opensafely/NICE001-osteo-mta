"""Prepare the case and potential-control files for the hip matcher.

The case file has one row per selected fracture case in the requested
period. The control file has one row per potential control, with matching
characteristics measured on the snapshot date.

After matching, each selected control inherits their case's fracture date.
We then check registration and fracture history on that date.
"""

from argparse import ArgumentParser
from pathlib import Path

import pandas as pd


parser = ArgumentParser()
window = parser.add_mutually_exclusive_group()
window.add_argument("--july", action="store_true")
window.add_argument("--first-half", action="store_true")
args = parser.parse_args()

if args.july:
    period = "july_2024"
    case_start, case_end = "2024-07-01", "2024-12-31"
elif args.first_half:
    period = "first_half_2024"
    case_start, case_end = "2024-01-01", "2024-06-30"
else:
    period = "2024"
    case_start, case_end = "2024-01-01", "2024-12-31"

snapshot_period = "july_2024" if args.july else "2024"

SELECTED_CASES_FILE = Path("output/selected_hip_index_cases.csv")
ATTRIBUTES_FILE = Path(f"output/hip_matching_attributes_{snapshot_period}.csv.gz")
CASES_OUTPUT_FILE = Path(f"output/hip_cases_{period}_matching.csv.gz")
CONTROLS_OUTPUT_FILE = Path(
    f"output/hip_potential_controls_{period}_matching.csv.gz"
)
QA_OUTPUT_FILE = Path(f"output/hip_matching_inputs_{period}_qa.csv")


def as_boolean(series):
    if pd.api.types.is_bool_dtype(series):
        return series.fillna(False)

    return (
        series.astype("string")
        .str.upper()
        .isin(["T", "TRUE", "1"])
    )


selected_cases = pd.read_csv(SELECTED_CASES_FILE)
attributes = pd.read_csv(ATTRIBUTES_FILE)

selected_cases["index_date"] = pd.to_datetime(
    selected_cases["index_date"],
    errors="coerce",
)

cases_2024 = selected_cases.loc[
    selected_cases["index_date"].between(
        case_start,
        case_end,
    )
].copy()

cases = cases_2024.rename(
    columns={
        "age_at_index": "age",
        "practice_at_index": "practice",
        "care_home_at_index": "care_home",
    }
)[
    [
        "patient_id",
        "index_date",
        "fracture_type",
        "age",
        "sex",
        "practice",
        "care_home",
    ]
].copy()

cases["age"] = pd.to_numeric(
    cases["age"],
    errors="coerce",
).astype("Int64")
cases["practice"] = pd.to_numeric(
    cases["practice"],
    errors="coerce",
).astype("Int64")

complete_case_attributes = cases[
    ["age", "sex", "practice", "care_home"]
].notna().all(axis=1)

cases = cases.loc[complete_case_attributes].copy()

# Keep the anchor pool broad. Registration and fracture eligibility are
# checked after controls inherit their matched case's exact index date.

# Keep people who later become hip fracture cases in the candidate pool.
# They can serve as controls if they qualify on another case's fracture date.
# The matcher prevents anyone from being matched to themselves.

controls = attributes.copy()

if args.july:
    first_half_controls = pd.read_feather(
        "output/matched_matches_hip_first_half_2024.arrow",
        columns=["patient_id"],
    )
    controls = controls.loc[
        ~controls["patient_id"].isin(first_half_controls["patient_id"])
    ].copy()

controls["age"] = pd.to_numeric(
    controls["age"],
    errors="coerce",
).astype("Int64")

controls["practice"] = pd.to_numeric(
    controls["practice"],
    errors="coerce",
).astype("Int64")

cases["index_date"] = cases["index_date"].dt.strftime(
    "%Y-%m-%d"
)

matching_columns = [
    "patient_id",
    "age",
    "sex",
    "practice",
    "care_home",
]

cases[
    ["patient_id", "index_date", "fracture_type"]
    + matching_columns[1:]
].to_csv(
    CASES_OUTPUT_FILE,
    index=False,
    compression="gzip",
)

controls[matching_columns].to_csv(
    CONTROLS_OUTPUT_FILE,
    index=False,
    compression="gzip",
)

qa = pd.DataFrame(
    {
        "metric": [
            "selected_hip_cases_in_2024",
            "cases_with_complete_index_attributes",
            "cases_missing_index_attributes",
            "potential_controls_at_anchor",
            "potential_controls_with_6m_registration_at_anchor",
            "potential_controls_without_hip_fracture_6m_anchor",
        ],
        "value": [
            len(cases_2024),
            len(cases),
            len(cases_2024) - len(cases),
            len(controls),
            as_boolean(
                controls["has_6m_registration_at_anchor"]
            ).sum(),
            as_boolean(
                controls["no_hip_fracture_6m_anchor"]
            ).sum(),
        ],
    }
)

qa.to_csv(QA_OUTPUT_FILE, index=False)
