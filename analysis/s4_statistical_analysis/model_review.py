"""Candidate aggregate tables for review only. No automatic release."""
import csv
import math
import sys
from itertools import product
from pathlib import Path

NAMES = {"4": "fracture", "5": "carehome", "6": "death"}
SITES = ("hip", "vertebral", "wrist", "humerus")
PAIR = ["index_fracture_type", "outcome_fracture_type"]
GROUP = ["age_group", "sex_on_index"]
RISK = ["ci_no_fracture_0", "ci_lo95_0", "ci_up95_0", "ci_se_0",
        "ci_fracture_1", "ci_lo95_1", "ci_up95_1", "ci_se_1"]
HR = ["HR", "lower95", "upper95", "p.value"]
MASK = "[REDACTED]"


def require(test):
    if not test:
        raise ValueError("Review input failed schema, key or count checks")


def grid(n):
    if n == "4":
        for site, outcome in product(SITES, repeat=2):
            for period in ("0-12m", ">12m"):
                term = "Fracture vs control: " + period
                yield site, outcome, "Fracture x period", "NA", "NA", term
                for age, sex in product(("50-64", "65-99"), "01"):
                    yield site, outcome, "Fracture x period x age x sex", age, sex, term
    else:
        groups = [("Overall", "Overall")] + list(product(
            ("50-59", "60-69", "70-79", "80-89", "90-99"), "01"))
        for site, model, group in product(SITES[:2], ("Fracture", "Fracture x age x sex"), groups):
            key = (site, model, *group)
            if n == "5":
                yield key
            else:
                for t in ("6 months", "1 year", "5 years"):
                    yield (*key, t)


def indexed(rows, fields):
    result = {}
    for row in rows:
        k = tuple(row[f] for f in fields)
        require(k not in result)
        result[k] = row
    return result


def number(value):
    if value in ("NA", "", "NaN", "Inf", "-Inf"):
        return None
    x = float(value)
    return x if math.isfinite(x) and x != 9999 else None


def rounded(n):
    return 5 * ((n + 2) // 5)


def review(n, results, stats, support):
    frac = n == "4"
    mf = (PAIR if frac else PAIR[:1]) + ["model"]
    keys = mf + GROUP + {"4": ["term"], "5": [], "6": ["timepoint"]}[n]
    vals, lrt = (HR, "lrt_p_value") if frac else (RISK, "lrt_p")
    raw = indexed(results, keys)
    models = indexed(stats, mf)
    counts = indexed(support, ["site", "outcome", "model", "age", "sex", "period"])
    require(set(raw) == set(grid(n)))
    require(set(models) == {k[:len(mf)] for k in raw})
    blocked, failed, sparse, support_keys = set(), set(), set(), set()
    summary = []
    for m, r in models.items():
        df = number(r["model_df"])
        if df is None or df <= 0:
            failed.add(m)
        else:
            require(df.is_integer())
            total, events, event_people, obs = [int(r[f]) for f in
                ("n_patients", "n_events", "n_event_people", "n_observations")]
            require(0 <= event_people <= total <= obs and event_people <= events <= obs)
            if min(event_people, total-event_people) <= 7:
                blocked.add(m)
        visible = m not in failed | blocked
        summary.append([*m, rounded(total) if visible else MASK,
                        rounded(event_people) if visible else MASK,
                        int(df) if visible else MASK,
                        "unavailable" if m in failed else "withheld" if not visible else "review"])
    for k in raw:
        m = k[:len(mf)]
        if m in failed:
            continue
        age, sex = k[len(mf):len(mf)+2]
        if age == "NA":
            age = sex = "Overall"
        period = k[-1].split(": ")[1] if frac else "all"
        sk = (m[0], m[1] if frac else "", m[-1], age, sex, period)
        support_keys.add(sk)
        r = counts[sk]
        people, ev, cases, controls, pred = [int(r[f]) for f in
            ("people", "event_people", "case_people", "control_people", "prediction_people")]
        require(0 <= ev <= people and 0 <= max(cases, controls) <= people <= cases+controls)
        require(pred >= 0 and (not frac or pred == 0))
        # Local conservative screen for the fitted group, not a rule for all Cox estimates.
        if min(cases, controls, ev, people-ev) <= 7 or (not frac and pred <= 7):
            sparse.add(k)
    require(set(counts) == support_keys)
    # Hold pooled predictions where a component is withheld. Share no subgroup counts.
    affected = {k[:len(mf)] for k in sparse}
    peers = {m[:-1] for m in failed | blocked | affected}
    out = []
    for k in grid(n):
        m = k[:len(mf)]
        r = raw[k]
        v = [number(r[f]) for f in vals]
        p = number(r[lrt])
        withheld = m in blocked or k in sparse or (
            not frac and m in affected and k[len(mf)] == "Overall")
        status = "review"
        if withheld:
            status = "withheld"
            v = [MASK]*len(vals)
        elif m in failed:
            status = "unavailable"
            v = [None]*len(vals)
        else:
            if frac:
                if any(x is None or x <= 0 for x in v[:3]) or not v[1] <= v[0] <= v[2]:
                    v[:3] = [None]*3
                if v[3] is None or not 0 <= v[3] <= 1:
                    v[3] = None
            else:
                for i in (0, 4):
                    point, lo, hi, se = v[i:i+4]
                    if point is None or not 0 <= point <= 1:
                        v[i:i+4] = [None]*4
                    if lo is None or hi is None or not 0 <= lo <= hi <= 1:
                        v[i+1:i+3] = [None]*2
                    if se is None or se < 0:
                        v[i+3] = None
            if None in v:
                status = "incomplete"
        if m[:-1] in peers or p is None or not 0 <= p <= 1:
            p = None
        out.append([*k, *v, p, status])
    return [(keys+vals+[lrt,"review_status"], out),
            (mf+["people_rounded","people_with_event_rounded","model_df","review_status"],summary)]


def main(n, folder=Path("output"), pilot=False):
    tag = "pilot_" if pilot else ""
    prefix = n+"_all_"+NAMES[n]+"_cox_"
    def read(name):
        with (folder/(tag+name+".csv")).open(newline="") as f:
            return list(csv.DictReader(f))
    tables = review(n,read(prefix+"results"),read(prefix+"model_stats"),read(n+"_support"))
    topic = {"4": "subsequent_fractures", "5": "care_home", "6": "mortality"}[n]
    for name,(header,rows) in zip(("results","model_stats"),tables):
        subdir = topic if name == "results" else "supporting_information"
        destination = folder if pilot else folder / "reporting" / subdir
        destination.mkdir(parents=True, exist_ok=True)
        with (destination/(tag+prefix+name+"_sdc.csv")).open("w",newline="") as f:
            w = csv.writer(f)
            w.writerow(header)
            w.writerows(rows)


if __name__ == "__main__":
    main(sys.argv[1], pilot="--pilot" in sys.argv[2:])
