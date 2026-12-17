"""Four-variable internal QA, separately for each matched cohort and role."""
import csv
from pathlib import Path

VARS = ("ethnicity", "bmi_on_index", "smoking", "alcohol")
KEYS = ("patient_id", "set_id", "index_date", "fracture_type", "case")
OUT = ("patient_id", "match_id", "index_date", "index_fracture_type", "index_fracture_indicator")


def protect(n, total):
    if total <= 7 or 0 < n <= 7 or 0 < total - n <= 7:
        return "[REDACTED]"
    return 5 * ((n + 2) // 5)


def missing(value):
    return value is None or str(value).strip().lower() in {
        "", "nan", "unstated or unknown", "unknown", "unstated", "no record", "missing"
    }


def summarise(rows):
    counts = [0] * 5
    total = 0
    for row in rows:
        flags = [missing(row[k]) for k in VARS]
        for j, flag in enumerate(flags + [any(flags)]):
            counts[j] += flag
        total += 1
    # Protect overlapping metrics together to limit subtraction.
    hidden = any(protect(n, total) == "[REDACTED]" for n in counts)
    for k, n in zip(VARS + ("any_of_four",), counts):
        yield k, protect(total, total), "[REDACTED]" if hidden else protect(n, total)


def load(tag, site, case):
    from pyarrow import feather
    src = feather.read_table("output/baseline_input_" + tag + ".arrow", columns=list(KEYS)+["sex"])
    data = feather.read_table("output/pilot_baseline_" + tag + ".arrow", columns=list(OUT+VARS))
    def keys(table, fields):
        for batch in table.to_batches(max_chunksize=32768):
            for row in batch.to_pylist():
                if "sex" not in row or row["sex"] in ("male", "female"):
                    yield tuple(row[k] for k in fields)
    expected = {}
    for key in keys(src, KEYS):
        if None in key or key[3:] != (site, case) or key[0] in expected:
            raise ValueError("Invalid eligible input in " + tag)
        expected[key[0]] = key[1:]
    del src
    for key in keys(data.select(list(OUT)), OUT):
        if expected.pop(key[0], None) != key[1:]:
            raise ValueError("Unexpected matched key in " + tag)
    if expected:
        raise ValueError("Missing eligible rows in " + tag)
    del expected
    for batch in data.select(list(VARS)).to_batches(max_chunksize=32768):
        yield from batch.to_pylist()


def main():
    records = []
    for site in ("hip", "vertebral", "wrist", "prox_humerus"):
        for role, case in (("cases", 1), ("controls", 0)):
            rows = load(site + "_" + role, site, case)
            records.extend((site, role) + r for r in summarise(rows))
    with Path("output/pilot_missingness.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["cohort", "role", "variable", "eligible", "missing_or_unknown"])
        writer.writerows(records)


if __name__ == "__main__":
    main()
