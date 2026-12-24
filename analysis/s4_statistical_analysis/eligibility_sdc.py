"""Summarise the interim case-age rule only. Never publish strict scenario counts."""
import csv
import re
from pathlib import Path

SITES = ("hip", "vertebral", "wrist", "humerus")
FIELDS = ("cases_in", "controls_in", "cases_ineligible", "controls_in_dropped_sets",
          "cases_out", "controls_out", "controls_under_50", "controls_over_99")
STRICT = ("strict_cases_losing_some", "strict_cases_losing_all",
          "strict_cases_out", "strict_controls_out")
HEADER = ("site",) + FIELDS + STRICT
MASK = "[REDACTED]"


def require(ok):
    if not ok:
        raise ValueError("Invalid eligibility audit schema or counts")


def summarise(row):
    require(set(row) == set(HEADER) and row["site"] in SITES)
    require(all(re.fullmatch(r"[0-9]+", row[k] or "") for k in HEADER[1:]))
    n = {k: int(row[k]) for k in HEADER[1:]}
    ci, ti, drop, lost, co, to, low, high = (n[k] for k in FIELDS)
    some, all_lost, sc, st = (n[k] for k in STRICT)
    require(ci == drop + co and ti == lost + to and co > 0)
    require(drop <= lost <= 4 * drop and co <= to <= 4 * co)
    require(sc + all_lost == co and st + low + high == to)
    require(some <= sc and sc <= st <= 4 * sc - some)
    require(some + all_lost <= low + high <= 3 * some + 4 * all_lost)

    # Protect linked flow counts together, including small complements.
    # Independently protect the retained age split and its unreported remainder.
    flow = (ci, ti, drop, lost, co, to)
    hide_flow = any(0 < value < 10 for value in flow)
    hide_age = hide_flow or any(0 < value < 10 for value in (low, high, st))
    result = {"site": row["site"]}
    for key in FIELDS:
        hide = hide_age if key in FIELDS[-2:] else hide_flow
        result[key] = MASK if hide and n[key] else 5 * ((n[key] + 2) // 5)
    return result


def run(folder=Path("output")):
    with (folder / "model_eligibility_audit.csv").open(newline="") as src:
        reader = csv.DictReader(src)
        require(tuple(reader.fieldnames or ()) == HEADER)
        rows = [summarise(row) for row in reader]
    require(len(rows) == len(SITES) and {row["site"] for row in rows} == set(SITES))
    destination = folder / "qa/statistical"
    destination.mkdir(parents=True, exist_ok=True)
    with (destination / "model_eligibility_audit_sdc.csv").open("w", newline="") as dst:
        writer = csv.DictWriter(dst, fieldnames=("site",) + FIELDS)
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    run()
