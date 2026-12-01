"""Summarise case retention by fracture date for the 2024 hip pilot."""

from pathlib import Path

import pandas as pd


output = Path("output")
selected = pd.read_csv(
    output / "selected_hip_index_cases.csv",
    usecols=["patient_id", "index_date", "registration_days_at_index"],
    parse_dates=["index_date"],
)

quarters = [
    ("quarter_2024_01_01", "2024-01-01", "2024-04-01"),
    ("quarter_2024_04_01", "2024-04-01", "2024-07-01"),
]
case_tables = []

for period, start, end in quarters:
    dates = selected["index_date"]
    cases = selected.loc[(dates >= start) & (dates < end)].copy()

    prepared = pd.read_csv(
        output / f"hip_cases_{period}_matching.csv.gz", usecols=["patient_id"]
    )
    provisional = pd.read_feather(
        output / f"matched_cases_hip_{period}.arrow", columns=["patient_id"]
    )
    final = pd.read_feather(
        output / f"final_matched_cases_hip_{period}.arrow", columns=["patient_id"]
    )
    if not (
        set(final["patient_id"])
        <= set(provisional["patient_id"])
        <= set(prepared["patient_id"])
        <= set(cases["patient_id"])
    ):
        raise ValueError(f"{period}: case IDs are inconsistent across matching stages")
    final_controls = pd.read_feather(
        output / f"final_matched_controls_hip_{period}.arrow",
        columns=["set_id"],
    )
    controls_per_case = final_controls["set_id"].value_counts()

    if set(controls_per_case.index) != set(final["patient_id"]):
        raise ValueError(f"{period}: final cases and control sets do not agree")
    if controls_per_case.gt(4).any():
        raise ValueError(f"{period}: a case has more than four final controls")

    final_control_count = cases["patient_id"].map(controls_per_case).fillna(0)
    for count in range(1, 5):
        cases[f"cases_with_{count}_final_controls"] = final_control_count.eq(count)

    cases["month"] = cases["index_date"].dt.strftime("%Y-%m")
    days = (cases["index_date"] - pd.Timestamp(start)).dt.days
    cases["days_since_snapshot"] = pd.cut(
        days, bins=[-1, 29, 59, float("inf")], labels=["0–29", "30–59", "60+"]
    )
    cases["entered_matching"] = cases["patient_id"].isin(prepared["patient_id"])
    cases["got_provisional_control"] = cases["patient_id"].isin(provisional["patient_id"])
    cases["got_final_control"] = cases["patient_id"].isin(final["patient_id"])
    case_tables.append(cases)

cases = pd.concat(case_tables, ignore_index=True)

registration_bands = ["Under 365 days", "365–729 days", "730+ days"]
cases["registration_duration"] = pd.cut(
    cases["registration_days_at_index"],
    bins=[0, 365, 730, float("inf")],
    labels=registration_bands,
    right=False,
).cat.add_categories(["Missing"]).fillna("Missing")


def summarise(column, groups):
    summary = cases.groupby(column, observed=True).agg(
        selected_cases=("patient_id", "size"),
        entered_matching=("entered_matching", "sum"),
        got_provisional_control=("got_provisional_control", "sum"),
        got_final_control=("got_final_control", "sum"),
        cases_with_1_final_controls=("cases_with_1_final_controls", "sum"),
        cases_with_2_final_controls=("cases_with_2_final_controls", "sum"),
        cases_with_3_final_controls=("cases_with_3_final_controls", "sum"),
        cases_with_4_final_controls=("cases_with_4_final_controls", "sum"),
    ).reindex(groups, fill_value=0)
    summary.index.name = column

    selected_count = summary["selected_cases"]
    entered = summary["entered_matching"]
    provisional = summary["got_provisional_control"]
    final = summary["got_final_control"]

    summary["missing_matching_attributes"] = selected_count - entered
    summary["no_provisional_control"] = entered - provisional
    summary["lost_all_at_recheck"] = provisional - final
    # Each percentage uses the number of cases eligible to reach that stage.
    summary["pct_retained"] = (100 * final / selected_count.where(selected_count > 0)).round(1)
    summary["pct_no_provisional_control"] = (
        100 * (entered - provisional) / entered.where(entered > 0)
    ).round(1)
    summary["pct_lost_all_at_recheck"] = (
        100 * (provisional - final) / provisional.where(provisional > 0)
    ).round(1)
    return summary


months = pd.date_range("2024-01-01", periods=6, freq="MS").strftime("%Y-%m")
monthly = summarise("month", months)
monthly.to_csv(output / "hip_pilot_retention_by_month.csv")

# Each selected case contributes to exactly one of these columns.
stage_counts = monthly[
    [
        "missing_matching_attributes",
        "no_provisional_control",
        "lost_all_at_recheck",
        "cases_with_1_final_controls",
        "cases_with_2_final_controls",
        "cases_with_3_final_controls",
        "cases_with_4_final_controls",
    ]
]

assert stage_counts.sum(axis=1).eq(monthly["selected_cases"]).all()

small_counts = stage_counts.gt(0) & stage_counts.le(7)
rounded_counts = (stage_counts / 5).round().mul(5).astype(int).astype(str)
rounded_counts.mask(small_counts, "[REDACTED]").to_csv(
    output / "hip_pilot_matching_stages_by_month_sdc.csv"
)

summarise("days_since_snapshot", ["0–29", "30–59", "60+"]).to_csv(
    output / "hip_pilot_retention_by_snapshot_gap.csv"
)
summarise("registration_duration", registration_bands + ["Missing"]).to_csv(
    output / "hip_pilot_retention_by_registration_duration.csv"
)

failure_metrics = {
    "index_date": "controls_failing_index_date_check",
    "age": "controls_failing_age_check",
    "sex": "controls_failing_sex_check",
    "practice": "controls_failing_practice_check",
    "care_home": "controls_failing_care_home_check",
    "gp_registration": "controls_failing_registration_check",
    "fracture_history": "controls_failing_fracture_history_check",
}

quarter_qa = []
for period, _, _ in quarters:
    qa = pd.read_csv(output / f"final_hip_matching_{period}_qa.csv")
    quarter_qa.append(qa.set_index("metric")["value"].loc[list(failure_metrics.values())])

failure_counts = pd.concat(quarter_qa, axis=1).sum(axis=1).astype(int)
failure_counts.index = pd.Index(failure_metrics, name="eligibility_check")

small_counts = failure_counts.between(1, 7)
reported_counts = (failure_counts / 5).round().mul(5).astype(int).astype(str)
reported_counts.mask(small_counts, "[REDACTED]").to_csv(
    output / "hip_pilot_control_failures_sdc.csv",
    header=["failed_provisional_pairs"],
)