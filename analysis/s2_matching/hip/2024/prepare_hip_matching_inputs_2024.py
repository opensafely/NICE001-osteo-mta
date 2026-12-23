"""Prepare the case and potential-control files for the selected fracture type.

The case file has one row per selected fracture case in the requested
period. The control file has one row per potential control, with matching
characteristics measured on the snapshot date.

After matching, each selected control inherits their case's fracture date.
We then check registration and fracture history on that date.
"""

from argparse import ArgumentParser
from pathlib import Path

from calendar import monthrange
from datetime import date

import pandas as pd


parser = ArgumentParser()
window = parser.add_mutually_exclusive_group()
window.add_argument("--july", action="store_true")
window.add_argument("--april", action="store_true")
window.add_argument("--july-quarter", action="store_true")
window.add_argument("--first-half", action="store_true")
window.add_argument("--october", action="store_true")
window.add_argument("--january-quarter", action="store_true")
window.add_argument("--quarter-start", type=date.fromisoformat)
parser.add_argument("--reserved-controls-file")
parser.add_argument("--snapshot-file", type=Path)
parser.add_argument(
    "--fracture-type",
    choices=("hip", "wrist", "vertebral", "prox_humerus"),
    default="hip",
)
args = parser.parse_args()
fracture_type = args.fracture_type

if args.april:
    period = "april_2024"
    case_start, case_end = "2024-04-01", "2024-06-30"
    snapshot_period = "april_2024"
elif args.july_quarter:
    period = "july_quarter_2024"
    case_start, case_end = "2024-07-01", "2024-09-30"
    snapshot_period = "july_2024"
elif args.july:
    period = "july_2024"
    case_start, case_end = "2024-07-01", "2024-12-31"
    snapshot_period = "july_2024"
elif args.first_half:
    period = "first_half_2024"
    case_start, case_end = "2024-01-01", "2024-06-30"
    snapshot_period = "2024"
elif args.october:
    period = "october_2024"
    case_start, case_end = "2024-10-01", "2024-12-31"
    snapshot_period = "october_2024"
elif args.january_quarter:
    period = "january_quarter_2024"
    case_start, case_end = "2024-01-01", "2024-03-31"
    snapshot_period = "2024"
elif args.quarter_start:
    start = args.quarter_start
    if start.day != 1 or start.month not in (1, 4, 7, 10):
        parser.error("--quarter-start must be 1 January, April, July or October")

    end_month = start.month + 2
    end_day = monthrange(start.year, end_month)[1]
    case_start = start.isoformat()
    case_end = date(start.year, end_month, end_day).isoformat()
    period = f"quarter_{case_start.replace('-', '_')}"
    snapshot_period = period
else:
    period = "2024"
    case_start, case_end = "2024-01-01", "2024-12-31"
    snapshot_period = "2024"

if fracture_type == "hip":
    SELECTED_CASES_FILE = Path("output/selected_hip_index_cases.csv")
else:
    if not args.quarter_start:
        parser.error("--fracture-type other than hip requires --quarter-start")
    SELECTED_CASES_FILE = Path(f"output/{fracture_type}_case_matching_attributes.csv.gz")
ATTRIBUTES_FILE = args.snapshot_file or Path(
    f"output/{fracture_type}_matching_attributes_{snapshot_period}.csv.gz"
)
CASES_OUTPUT_FILE = Path(f"output/{fracture_type}_cases_{period}_matching.csv.gz")
CONTROLS_OUTPUT_FILE = Path(
    f"output/{fracture_type}_potential_controls_{period}_matching.csv.gz"
)
QA_OUTPUT_FILE = Path(f"output/{fracture_type}_matching_inputs_{period}_qa.csv")


def as_boolean(series):
    if pd.api.types.is_bool_dtype(series):
        return series.fillna(False)

    return (
        series.astype("string")
        .str.upper()
        .isin(["T", "TRUE", "1"])
    )


# Read the case fields needed for matching and the date used to select the quarter.
selected_cases = pd.read_csv(
    SELECTED_CASES_FILE,
    usecols=[
        "patient_id",
        "index_date",
        "fracture_type",
        "age_at_index",
        "sex",
        "practice_at_index",
        "care_home_at_index",
    ],
)

# Shared quarterly inputs carry the date a control's age changes within the quarter.
# Historical inputs still use snapshot age alone.
age_columns = ["age_increase_date"] if args.snapshot_file else []

# The two eligibility flags are used for snapshot QA counts.
attributes = pd.read_csv(
    ATTRIBUTES_FILE,
    usecols=[
        "patient_id",
        "age",
        "sex",
        "practice",
        "care_home",
        "has_6m_registration_at_anchor",
        f"no_{fracture_type}_fracture_6m_anchor",
    ] + age_columns,
)

selected_cases["index_date"] = pd.to_datetime(
    selected_cases["index_date"],
    errors="coerce",
)

cases_in_period = selected_cases.loc[
    selected_cases["index_date"].between(
        case_start,
        case_end,
    )
].copy()

cases = cases_in_period.rename(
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

# Each of these four attributes is required before a case can enter matching.
complete_case_attributes = cases[
    ["age", "sex", "practice", "care_home"]
].notna().all(axis=1)

cases = cases.loc[complete_case_attributes].copy()
if args.snapshot_file and not (
    cases["age"].between(50, 99) & cases["sex"].isin(["male", "female"])
).all():
    raise ValueError("Ineligible quarterly case. Check the upstream extraction.")

# Keep the anchor pool broad. Registration and fracture eligibility are
# checked after controls inherit their matched case's exact index date.

# Keep people who later become fracture cases in the candidate pool.
# They can serve as controls if they qualify on another case's fracture date.
# The matcher prevents anyone from being matched to themselves.

controls = attributes.copy()

# The quarterly actions pass the cumulative list of final controls. The
# older July option reads the first-half provisional output.
previous_control_files = []
if args.reserved_controls_file:
    previous_control_files = [args.reserved_controls_file]
elif args.april:
    previous_control_files = [
        "output/reserved_hip_control_ids_january_quarter_2024.arrow"
    ]
elif args.july_quarter:
    previous_control_files = [
        "output/reserved_hip_control_ids_april_2024.arrow"
    ]
elif args.october:
    previous_control_files = [
        "output/reserved_hip_control_ids_july_quarter_2024.arrow"
    ]
elif args.july:
    previous_control_files = [
        "output/matched_matches_hip_first_half_2024.arrow"
    ]

for control_file in previous_control_files:
    previous_controls = pd.read_feather(control_file, columns=["patient_id"])
    controls = controls.loc[
        ~controls["patient_id"].isin(previous_controls["patient_id"])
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

controls[matching_columns + age_columns].to_csv(
    CONTROLS_OUTPUT_FILE,
    index=False,
    compression="gzip",
)

qa = pd.DataFrame(
    {
        "metric": [
            (
                "selected_hip_cases_in_2024"
                if fracture_type == "hip"
                else f"selected_{fracture_type}_cases_in_quarter"
            ),
            "cases_with_complete_index_attributes",
            "cases_missing_index_attributes",
            "potential_controls_at_anchor",
            "potential_controls_with_6m_registration_at_anchor",
            f"potential_controls_without_{fracture_type}_fracture_6m_anchor",
        ],
        "value": [
            len(cases_in_period),
            len(cases),
            len(cases_in_period) - len(cases),
            len(controls),
            as_boolean(
                controls["has_6m_registration_at_anchor"]
            ).sum(),
            as_boolean(
                controls[f"no_{fracture_type}_fracture_6m_anchor"]
            ).sum(),
        ],
    }
)

qa.to_csv(QA_OUTPUT_FILE, index=False)
