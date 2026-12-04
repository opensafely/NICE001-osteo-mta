"""Prepare provisional controls for the fracture-date recheck.

The matcher supplies each control's patient ID, matched set ID and
inherited fracture date. This script checks the provisional matches
and writes one row per control for ehrQL to read.

ehrQL uses the inherited date to look up the control's characteristics
and eligibility for the final match.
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

suffix = f"{fracture_type}_{period}"

INPUT_FILE = Path(f"output/matched_matches_{suffix}.arrow")
OUTPUT_FILE = Path(f"output/{fracture_type}_matched_controls_for_ehrql_{period}.csv.gz")


matched_controls = pd.read_feather(INPUT_FILE)

required_columns = [
    "patient_id",
    "index_date",
    "set_id",
]

missing_columns = set(required_columns) - set(
    matched_controls.columns
)

if missing_columns:
    raise ValueError(
        "Matched-control file is missing columns: "
        + ", ".join(sorted(missing_columns))
    )

# A patient can be a control in another person's set, even if they later
# become a case. Raise an error if the matcher pairs anyone with themselves.
self_matches = matched_controls["patient_id"].eq(matched_controls["set_id"])

if self_matches.any():
    raise ValueError(
        f"Found {self_matches.sum()} provisional self-match(es)"
    )

# The matcher already assigned each control the case’s fracture date.
matched_controls["index_date"] = pd.to_datetime(
    matched_controls["index_date"],
    errors="coerce",
)

if matched_controls["index_date"].isna().any():
    raise ValueError(
        "Matched controls contain a missing or invalid index date"
    )

# The ehrQL input requires one row per control patient.
if matched_controls["patient_id"].duplicated().any():
    raise ValueError(
        "A control patient appears in more than one matched set"
    )

matched_controls["index_date"] = matched_controls[
    "index_date"
].dt.strftime("%Y-%m-%d")

matched_controls[required_columns].to_csv(
    OUTPUT_FILE,
    index=False,
    compression="gzip",
)
