"""Pre-model QA only. No age, follow-up or outcome filters. No changes to model input."""
from pathlib import Path
import pandas as pd

SITES = ("hip", "wrist", "vertebral", "humerus")
TARGET = ("bmi_on_index", "smoking", "alcohol")
# Keep aligned with covariates in 2_data_checking.R.
FIXED = ("sex_on_index", "ethnicity", "corticosteroid_use", "rheum_sle",
         "fh_osteoporosis", "efi", "hosp_admissions_5yrs", "prev_hip_frac",
         "prev_vert_frac", "prev_wrist_frac", "prev_hum_frac", "osteo_meds_use")
SITE, ROLE = "index_fracture_type", "index_fracture_indicator"
COLUMNS = [SITE, ROLE, "match_id", *TARGET, *FIXED]
ORDER = (0, 4, 2, 1, 6, 5, 3, 7)
HIDE = "[REDACTED]"


def label(mask):
    return "+".join(name for i, name in enumerate(("BMI", "smoking", "alcohol"))
                    if mask & (1 << i)) or "none"


def histogram(mask):
    return tuple(int(n) for n in mask.value_counts().reindex(range(9), fill_value=0))


def patterns(x):
    # Bits 1,2,4 indicate missing values. Bucket 8 always fails a fixed covariate.
    raw = sum(x[col].isna().astype("int8") * (1 << i) for i, col in enumerate(TARGET))
    mask = raw.mask(x[list(FIXED)].isna().any(axis=1), 8)
    groups = x.groupby("match_id", sort=False, observed=True)
    n, cases = groups.size(), groups[ROLE].sum()
    if not (cases.eq(1) & n.between(2, 5)).all():
        raise ValueError("Expected one case and one to four controls per matched set")
    # For an intact set all members must pass. Take the union of missing fields.
    any_missing = x[list(TARGET + FIXED)].isna().groupby(
        x["match_id"], sort=False, observed=True).any()
    union = sum(any_missing[col].astype("int8") * (1 << i) for i, col in enumerate(TARGET))
    union = union.mask(any_missing[list(FIXED)].any(axis=1), 8)
    rows = {"cases": x[ROLE].eq(1), "controls": x[ROLE].eq(0)}
    complete = {role: histogram(mask[take]) for role, take in rows.items()}
    complete["intact_sets"] = histogram(union)
    overlap = {role: histogram(raw[take]) for role, take in rows.items()}
    return complete, overlap


def protect(counts):
    # Use the same rounded disjoint cells for all scenarios within each series.
    # Pool small cells and a companion if necessary. Never split that pool.
    positive = {i for i, n in enumerate(counts) if n}
    pool = {i for i in positive if counts[i] <= 7}
    if pool and (len(pool) == 1 or sum(counts[i] for i in pool) <= 7) and positive - pool:
        pool.add(min(positive - pool, key=lambda i: (counts[i], i)))
    blocks = [{i} for i in sorted(positive - pool)] + ([pool] if pool else [])
    rounded = [(block, 5 * ((sum(counts[i] for i in block) + 2) // 5)) for block in blocks]
    denominator = sum(n for _, n in rounded)

    def summary(include):
        if sum(counts) <= 7:
            return HIDE, HIDE, HIDE
        if pool & include and pool - include:
            return denominator, HIDE, HIDE
        numerator = sum(n for block, n in rounded if block <= include)
        return denominator, numerator, round(100 * numerator / denominator, 1)
    return summary


def reports(df):
    if (df[[SITE, ROLE, "match_id"]].isna().any().any() or set(df[SITE]) != set(SITES)
            or not df[ROLE].isin([0, 1]).all() or pd.api.types.is_float_dtype(df.match_id)):
        raise ValueError("Invalid cohort, role or match identifier")
    retention, overlap = [], []
    for site in SITES:
        complete, raw = patterns(df.loc[df[SITE].eq(site)])
        safe = {key: protect(hist) for key, hist in complete.items()}
        for omit in ORDER:
            row = {"cohort": site, "omit_from_adjustment": label(omit)}
            eligible = {m for m in range(8) if (m & omit) == m}
            for key, summary in safe.items():
                total, kept, pct = summary(eligible)
                row[key + "_base"] = total
                row[key + "_retained"] = kept
                row[key + "_pct"] = pct
            retention.append(row)
        for role, hist in raw.items():
            summary = protect(hist)
            for pattern in ORDER:
                total, count, pct = summary({pattern})
                overlap.append((site, role, label(pattern), total, count, pct))
    return (pd.DataFrame(retention), pd.DataFrame(overlap, columns=[
        "cohort", "role", "missing_among_three", "total", "count", "pct"]))


def run(folder=Path("output")):
    import pyarrow.feather as feather
    data = feather.read_table(folder / "statistical_input.arrow", columns=COLUMNS)
    retention, overlap = reports(data.to_pandas())
    destination = folder / "qa/statistical"
    destination.mkdir(parents=True, exist_ok=True)
    retention.to_csv(destination / "qa_covariate_retention.csv", index=False)
    overlap.to_csv(destination / "qa_missingness_overlap.csv", index=False)


if __name__ == "__main__":
    run()
