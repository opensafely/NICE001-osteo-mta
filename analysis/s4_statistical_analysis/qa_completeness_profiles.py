"""Compare pre-model records by completeness within each fracture cohort and role."""
from pathlib import Path

import pandas as pd

from qa_covariate_retention import FIXED, HIDE, ROLE, SITE, SITES, TARGET

COVARIATES = TARGET + FIXED
FIELDS = [SITE, ROLE, "age", "care_home_on_index", *COVARIATES]
# Descriptive splits only. No filtering by age, follow-up or outcomes.
MEASURES = (
    ("age_65_plus", "age", 65),
    ("female", "sex_on_index", 1),
    ("care_home", "care_home_on_index", 1),
    ("efi_above_0.12", "efi", None),
    ("any_hospital_admission_5yrs", "hosp_admissions_5yrs", 1),
    ("rheumatoid_arthritis_or_sle", "rheum_sle", 1),
)
HEADERS = ("cohort", "role", "characteristic", "complete_total", "complete_n",
           "complete_pct", "incomplete_total", "incomplete_n", "incomplete_pct",
           "incomplete_minus_complete_pp")


def protect(groups):
    # Withhold the whole paired comparison for small cells or complements.
    # A zero denominator has no defined percentage.
    for total, n in groups:
        if total < 8 or 0 < n < 8 or 0 < total - n < 8:
            return (HIDE,) * 7
    values = []
    for total, n in groups:
        base, count = (5 * ((int(v) + 2) // 5) for v in (total, n))
        values.extend((base, count, round(100 * count / base, 1)))
    return (*values, round(values[5] - values[2], 1))


def report(df):
    if (df[SITE].isna().any() or set(df[SITE]) != set(SITES)
            or not df[ROLE].isin([0, 1]).all()):
        raise ValueError("Unexpected fracture cohort or role")
    for field in ("sex_on_index", "care_home_on_index", "rheum_sle"):
        if not df[field].dropna().isin([0, 1]).all():
            raise ValueError("Invalid binary field " + field)
    if (not df.efi.dropna().between(0, 1).all() or df.age.isna().any()
            or df.age.lt(0).any() or df.hosp_admissions_5yrs.lt(0).any()):
        raise ValueError("Invalid eFI, age or admission count")
    rows = []
    for site in SITES:
        for flag, role in ((1, "cases"), (0, "controls")):
            x = df.loc[df[SITE].eq(site) & df[ROLE].eq(flag)]
            if x.empty:
                raise ValueError("Missing cohort and role combination")
            complete = x[list(COVARIATES)].notna().all(axis=1)
            for label, field, threshold in MEASURES:
                v = x[field]
                # Avoid silently treating missing measurements as negative.
                if v.isna().any():
                    values = (HIDE,) * 7
                else:
                    yes = v.gt(0.12) if threshold is None else v.ge(threshold)
                    values = protect([(int(mask.sum()), int((yes & mask).sum()))
                                      for mask in (complete, ~complete)])
                rows.append((site, role, label, *values))
    return pd.DataFrame(rows, columns=HEADERS)


def run(folder=Path("output")):
    import pyarrow.feather as feather
    df = feather.read_table(folder / "statistical_input.arrow", columns=FIELDS).to_pandas()
    destination = folder / "qa/statistical"
    destination.mkdir(parents=True, exist_ok=True)
    report(df).to_csv(destination / "qa_completeness_profiles.csv", index=False)


if __name__ == "__main__":
    run()
