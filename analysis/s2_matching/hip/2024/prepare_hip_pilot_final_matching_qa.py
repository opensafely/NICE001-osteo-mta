from pathlib import Path

import pandas as pd

output = Path("output")
periods = ("quarter_2024_01_01", "quarter_2024_04_01")
quarterly = []

for period in periods:
    path = output / f"final_hip_matching_{period}_qa.csv"
    qa = pd.read_csv(path)
    if list(qa.columns) != ["metric", "value"]:
        raise ValueError(f"{path}: expected metric,value columns")
    if len(qa) != 17 or qa["metric"].isna().any() or qa["metric"].duplicated().any():
        raise ValueError(f"{path}: expected 17 distinct metrics")
    values = pd.to_numeric(qa.set_index("metric")["value"], errors="raise")
    if not (values.ge(0) & values.mod(1).eq(0)).all():
        raise ValueError(f"{path}: expected non-negative whole counts")
    quarterly.append(values.astype("int64"))

first, second = quarterly
if set(first.index) != set(second.index):
    raise ValueError("Quarterly QA files contain different metrics")
# Align by metric and pool both quarters before applying disclosure control.
pooled = first + second.reindex(first.index)


def disclosure_control(value):
    if 0 < value <= 7:
        return "[REDACTED]"
    return str(5 * ((value + 2) // 5))


pooled.map(disclosure_control).to_csv(
    output / "hip_2024_jan_jun_quarterly_summary.csv", header=["value"]
)
