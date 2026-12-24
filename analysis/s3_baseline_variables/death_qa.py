"""Read-only matched-set audit. No exclusions or changes to analysis data."""
import csv
import sys
from collections import Counter
from pathlib import Path

OUT = Path("output")
SITES = ("hip", "vertebral", "wrist", "prox_humerus")
ROLES = ("cases", "controls")
SOURCES = ("gp", "ons", "either", "both")
PERSON = ("gp_record_absent", "gp_before", "ons_before", "either_before", "both_before",
          "gp_on_index", "ons_on_index", "either_on_index", "both_dates_different",
          "before_vs_on_or_after")
IMPACT = ("affected_sets", "case_flagged", "unflagged_case_loses_all_controls",
          "unflagged_case_loses_some_controls")


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def audit(cases, controls):
    """Rows contain set ID, index, GP presence and the two unfiltered death dates."""
    sets = {}
    stats = {role: Counter() for role in ROLES}
    for role, rows in zip(ROLES, (cases, controls)):
        for key, day, present, gp, ons in rows:
            check(key is not None and day is not None and present is not None, "Missing QA key or GP flag")
            g = gp is not None and gp < day
            o = ons is not None and ons < day
            both = gp is not None and ons is not None
            flags = (g, o, g or o, g and o)
            values = (not present, g, o, g or o, g and o, gp == day, ons == day,
                      gp == day or ons == day, both and gp != ons, both and g != o)
            stats[role].update(k for k, v in zip(PERSON, values) if v)
            if role == "cases":
                check(key not in sets, "Duplicate case set")
                sets[key] = (day, flags, [])
            else:
                check(key in sets and sets[key][0] == day, "Unlinked control or inconsistent index")
                sets[key][2].append(flags)
    for source in SOURCES:
        stats[source] = Counter()
    for _, case, group in sets.values():
        check(1 <= len(group) <= 4, "Invalid control count")
        for j, source in enumerate(SOURCES):
            n = sum(c[j] for c in group)
            if case[j] or n:
                stats[source]["affected_sets"] += 1
                if case[j]:
                    stats[source]["case_flagged"] += 1
                elif n == len(group):
                    stats[source]["unflagged_case_loses_all_controls"] += 1
                else:
                    stats[source]["unflagged_case_loses_some_controls"] += 1
    return stats


def protected(n):
    return "[REDACTED]" if 0 < n <= 7 else str(5 * ((n + 2) // 5))


def report_rows(site, stats):
    # Suppress linked positive counts as a block when any is small.
    # Zeros remain visible. Never include identifiers, raw dates or denominators.
    for groups, metrics in ((ROLES, PERSON), (SOURCES, IMPACT)):
        hide = any(0 < stats[g][m] <= 7 for g in groups for m in metrics)
        for g in groups:
            for m in metrics:
                n = stats[g][m]
                yield (site, g, m, "[REDACTED]" if hide and n else protected(n))


def load(site, role, columns):
    from pyarrow import feather
    return feather.read_table(OUT / f"baseline_input_{site}_{role}.arrow", columns=columns)


def ids():
    import pyarrow as pa
    import pyarrow.compute as pc
    from pyarrow import feather
    unique = pa.array([], type=pa.int64())
    for site in SITES:
        for role in ROLES:
            table = load(site, role, ["patient_id", "sex"])
            check(pc.all(pc.is_in(table["sex"], value_set=pa.array(
                ["male", "female", "unknown", "intersex"]))).as_py() or not len(table),
                "Invalid input sex")
            ids_col = table["patient_id"].cast(pa.int64()).combine_chunks()
            check(not ids_col.null_count and len(pc.unique(ids_col)) == len(table),
                  "Missing or duplicate input patient ID")
            eligible = pc.filter(ids_col, pc.is_in(table["sex"], value_set=pa.array(["male", "female"])))
            unique = pc.unique(pa.concat_arrays([unique, eligible.combine_chunks()
                               if isinstance(eligible, pa.ChunkedArray) else eligible]))
    check(len(unique) > 0, "No eligible IDs")
    feather.write_feather(pa.table({"patient_id": unique, "included": pa.repeat(1, len(unique))}),
                          OUT / "death_qa_ids.arrow")


def linked(site, role, dates):
    import pyarrow as pa
    import pyarrow.compute as pc
    table = load(site, role, ["patient_id", "sex", "fracture_type", "case", "set_id", "index_date"])
    table = table.filter(pc.is_in(table["sex"], value_set=pa.array(["male", "female"])))
    if not len(table):
        return
    check(pc.all(pc.equal(table["fracture_type"], site)).as_py() and
          pc.all(pc.equal(table["case"], int(role == "cases"))).as_py() and
          not table["case"].null_count and not table["fracture_type"].null_count,
          "Unexpected fracture or role")
    pos = pc.index_in(table["patient_id"].cast(pa.int64()), value_set=dates["patient_id"])
    check(not pos.null_count, "Eligible patient missing from death lookup")
    data = table.select(["set_id", "index_date"])
    for field in ("gp_present", "gp_death", "ons_death"):
        data = data.append_column(field, pc.take(dates[field], pos))
    for batch in data.to_batches(max_chunksize=32768):
        yield from zip(*(col.to_pylist() for col in batch.columns))


def report():
    import pyarrow as pa
    import pyarrow.compute as pc
    from pyarrow import feather
    dates = feather.read_table(OUT / "death_qa_dates.arrow").combine_chunks()
    key = dates["patient_id"]
    check(not key.null_count and len(pc.unique(key)) == len(key), "Duplicate or missing lookup ID")
    check(all(dates[name].type in (pa.date32(), pa.date64()) for name in ("gp_death", "ons_death")),
          "Expected date columns")
    rows = []
    for site in SITES:
        stats = audit(linked(site, "cases", dates), linked(site, "controls", dates))
        rows.extend(report_rows(site, stats))
    destination = OUT / "qa/baseline"
    destination.mkdir(parents=True, exist_ok=True)
    with (destination / "qa_pre_index_death.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["cohort", "role_or_scenario", "metric", "count"])
        writer.writerows(rows)


if __name__ == "__main__":
    {"ids": ids, "report": report}[sys.argv[1]]()
