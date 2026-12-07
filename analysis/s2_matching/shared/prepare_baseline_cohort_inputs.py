"""Build the eight patient-level input files for baseline and outcomes."""

from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
from pyarrow import feather


FRACTURE_TYPES = ("hip", "vertebral", "wrist", "prox_humerus")
ROLES = {"cases": 1, "controls": 0}
REQUIRED_COLUMNS = {
    "patient_id", "index_date", "fracture_type", "age", "sex", "practice",
    "care_home", "set_id", "case",
}


def prepare_baseline_inputs(output_dir):
    matched = feather.read_table(output_dir / "combined_matched_cohort.arrow")
    missing = REQUIRED_COLUMNS.difference(matched.column_names)
    if missing:
        raise ValueError(f"Missing matching columns: {', '.join(sorted(missing))}")
    for column in ("patient_id", "index_date", "practice", "set_id"):
        if matched[column].null_count:
            raise ValueError(f"Missing values in matching field {column}")

    for column, allowed in (("fracture_type", FRACTURE_TYPES), ("case", tuple(ROLES.values()))):
        if set(pc.unique(matched[column]).to_pylist()).difference(allowed):
            raise ValueError(f"Unexpected matching value in {column}")

    # The combined file can store dates as timestamps. The ehrQL input uses
    # calendar dates, and all matching fields carry through to the new files.
    date_column = matched.schema.get_field_index("index_date")
    matched = matched.set_column(date_column, "index_date", pc.cast(matched["index_date"], pa.date32()))

    # Cases and controls can overlap across inputs. Within an input, ehrQL
    # needs one row per patient. Validate every partition before writing.
    inputs = {}
    for fracture_type in FRACTURE_TYPES:
        for role, case_flag in ROLES.items():
            rows = matched.filter(
                pc.and_(pc.equal(matched["fracture_type"], fracture_type),
                        pc.equal(matched["case"], case_flag))
            )
            if pc.count_distinct(rows["patient_id"]).as_py() != len(rows):
                raise ValueError(f"Repeated patient IDs in {fracture_type} {role}")
            inputs[f"baseline_input_{fracture_type}_{role}.arrow"] = rows

    for filename, rows in inputs.items():
        feather.write_feather(rows, output_dir / filename)


if __name__ == "__main__":
    prepare_baseline_inputs(Path("output"))
