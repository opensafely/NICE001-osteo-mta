import argparse
from pathlib import Path

import pandas as pd


VALID_FRACTURE_TYPES = [
    "hip",
    "wrist",
    "vertebral",
    "prox_humerus",
]


parser = argparse.ArgumentParser()
parser.add_argument(
    "fracture_type",
    choices=VALID_FRACTURE_TYPES,
)
args = parser.parse_args()

fracture_type = args.fracture_type

input_file = Path(
    f"output/selected_{fracture_type}_index_cases_qa.csv"
)
output_file = Path(
    f"output/selected_{fracture_type}_index_cases_qa_sdc.csv"
)


def disclosure_control(value):
    value = int(value)

    if value == 0:
        return "0"

    if value <= 7:
        return "[REDACTED]"

    return str(5 * ((value + 2) // 5))


qa = pd.read_csv(input_file)

selected = pd.read_csv(
    f"output/selected_{fracture_type}_index_cases.csv",
    usecols=["age_at_index"],
)
ages = pd.to_numeric(selected["age_at_index"], errors="raise")
if not (ages.between(50, 99) & ages.mod(1).eq(0)).all():
    raise ValueError(f"{fracture_type}: selected cases must have a recorded age of 50 to 99")

selected_metric = f"selected_{fracture_type}_index_cases"
selected_total = qa.loc[qa["metric"].eq(selected_metric), "value"]
if len(selected_total) != 1 or selected_total.iloc[0] != len(selected):
    raise ValueError(f"{fracture_type}: selected case count disagrees with selection QA")

age_counts = pd.cut(
    ages,
    bins=[50, 65, 75, 85, float("inf")],
    labels=["50_to_64", "65_to_74", "75_to_84", "85_plus"],
    right=False,
).value_counts(sort=False)

age_qa = age_counts.rename_axis("metric").reset_index(name="value")
age_qa["metric"] = "selected_cases_age_" + age_qa["metric"].astype("string")
age_qa["value"] = age_qa["value"].apply(disclosure_control)
if age_counts.between(1, 7).sum() == 1:
    # Protect a single small band from subtraction from the selected total.
    other_bands = age_counts[age_counts.gt(7)]
    if not other_bands.empty:
        age_qa.loc[age_counts.index.get_loc(other_bands.idxmin()), "value"] = "[REDACTED]"

qa["value"] = qa["value"].apply(disclosure_control)
qa = pd.concat([qa, age_qa], ignore_index=True)
qa["disclosure_control"] = (
    "Counts <=7 redacted; remaining counts rounded to nearest 5"
)

qa.to_csv(output_file, index=False)
