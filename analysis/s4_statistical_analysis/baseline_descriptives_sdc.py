"""Create a separate review candidate from the restricted Script 3 CSV."""
import csv
import math
from collections import defaultdict
from pathlib import Path

SITES = ("hip", "wrist", "humerus", "vertebral")
ROLES = ("cases", "controls")
DIGITS = {"age": 1, "bmi_on_index": 1, "efi": 2, "hosp_admissions_5yrs": 1}
BINARY = {"sex_on_index": "female", "care_home_on_index": "1",
          "corticosteroid_use": "1", "rheum_sle": "1", "fh_osteoporosis": "1"}
LEVELS = {
    "ethnicity": ("White", "Mixed", "Asian or Asian British", "Black or Black British",
                  "Chinese or Other Ethnic Groups", "Unstated or unknown"),
    "smoking": ("never", "former", "current"),
    "alcohol": ("none", "trivial (<1 unit/day)", "light (1-2 units/day)",
                "moderate (3-6 units/day)", "heavy (7-9 units/day)", "very heavy (>9 units/day)")}
FIELDS = (*DIGITS, *BINARY, *LEVELS)
HEADER = ("cohort", "role", "variable", "category", "total", "nonmissing",
          "missing", "missing_pct", "count", "percent_nonmissing", "mean", "sd")
MASK = "[REDACTED]"


def require(valid):
    if not valid:
        raise ValueError("Unexpected Script 3 schema, category or inconsistent counts")


def five(n):
    return ((n + 2) // 5) * 5


def protect(key, rows):
    field = key[2]
    n, miss = int(rows[0]["nonmissing"]), int(rows[0]["missing"])
    require(n >= 0 and miss >= 0 and n + miss > 0)
    require(all(int(r["nonmissing"]) == n and int(r["missing"]) == miss
                and int(r["total"]) == n + miss for r in rows))
    labels = LEVELS.get(field, (BINARY.get(field, ""),))
    counts = {}
    cells = [n]
    if field in DIGITS:
        require(len(rows) == 1 and rows[0]["category"] == "")
    elif field in BINARY:
        require(len(rows) == 1 and rows[0]["category"] == labels[0])
        yes = int(rows[0]["count"])
        cells = [yes, n - yes]
        counts[labels[0]] = yes
    else:
        for r in rows:
            label = r["category"]
            if not n and not label and len(rows) == 1 and not r["count"]:
                continue
            require(label in labels and label not in counts)
            counts[label] = int(r["count"])
        cells = [counts.get(label, 0) for label in labels]
        require(sum(cells) == n)
    require(min(cells) >= 0)
    # Suppress the entire variable in this group for a small cell, rare complement,
    # no observations, or a uniform categorical distribution.
    hide = n <= 7 or 0 < miss <= 7 or any(0 < x <= 7 for x in cells)
    if field not in DIGITS:
        hide |= max(cells) == n
    avg = sd = ""
    if field in DIGITS and not hide:
        avg, sd = float(rows[0]["mean"]), float(rows[0]["sd"])
        hide = not (math.isfinite(avg) and math.isfinite(sd) and sd > 0)
        if not hide:
            avg, sd = round(avg, DIGITS[field]), round(sd, DIGITS[field])
            hide = sd == 0
    observed = sum(map(five, cells))
    missing = five(miss)
    total = observed + missing
    for label in labels:
        if hide:
            yield (*key, label, *([MASK] * 8))
            continue
        count = pct = ""
        if field not in DIGITS:
            count = five(counts.get(label, 0))
            pct = round(100 * count / observed, 1)
        yield (*key, label, total, observed, missing, round(100 * missing / total, 1),
               count, pct, avg, sd)


def run(folder=Path("output")):
    groups = defaultdict(list)
    with (folder / "3_descriptive_results.csv").open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        require(tuple(reader.fieldnames or ()) == HEADER)
        for row in reader:
            groups[row["cohort"], row["role"], row["variable"]].append(row)
    keys = [(s, r, v) for s in SITES for r in ROLES for v in FIELDS]
    require(set(groups) == set(keys))
    for s in SITES:
        for r in ROLES:
            require(len({int(groups[s, r, v][0]["total"]) for v in FIELDS}) == 1)
    output = [line for key in keys for line in protect(key, groups[key])]
    destination = folder / "reporting/baseline"
    destination.mkdir(parents=True, exist_ok=True)
    with (destination / "3_descriptive_results_sdc.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(HEADER)
        writer.writerows(output)


if __name__ == "__main__":
    run()
