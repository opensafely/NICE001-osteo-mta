"""Verify the reporting destination using synthetic values only."""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory

import baseline_descriptives_sdc as baseline


def test_baseline_reporting():
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        raw = folder / "3_descriptive_results.csv"
        with raw.open("w", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(baseline.HEADER)
            for site in baseline.SITES:
                for role in baseline.ROLES:
                    for field in baseline.FIELDS:
                        labels = baseline.LEVELS.get(field, (baseline.BINARY.get(field, ""),))
                        for label in labels:
                            count = 60 if field in baseline.BINARY else 120 // len(labels)
                            writer.writerow([site, role, field, label, 120, 120, 0, 0,
                                             count if label else "", "", 20, 3])
        baseline.run(folder)
        path = folder / "reporting/baseline/3_descriptive_results_sdc.csv"
        with path.open(newline="") as handle:
            rows = csv.DictReader(handle)
            assert tuple(rows.fieldnames) == baseline.HEADER
            assert len(list(rows)) == 192
        assert not (folder / path.name).exists()
        print("PASS baseline reporting path, header and 192 synthetic rows")


if __name__ == "__main__":
    test_baseline_reporting()
