import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from eligibility_sdc import HEADER, FIELDS, MASK, SITES, run, summarise


def fixture(site="hip", counts=(122, 363, 20, 60, 102, 303, 12, 21, 23, 10, 92, 270)):
    return dict(zip(HEADER, (site,) + tuple(map(str, counts))))


class TestEligibility(unittest.TestCase):
    def test_rounding(self):
        row = summarise(fixture())
        self.assertEqual([row[f] for f in FIELDS], [120, 365, 20, 60, 100, 305, 10, 20])

    def test_age_suppression(self):
        for low, high in [(9, 24), (32, 1)]:
            row = summarise(dict(fixture(), controls_under_50=str(low), controls_over_99=str(high)))
            self.assertEqual([row[f] for f in FIELDS[-2:]], [MASK, MASK])
            self.assertEqual(row["controls_out"], 305)
        row = summarise(fixture(counts=(40, 60, 10, 20, 30, 40, 20, 15, 5, 25, 5, 5)))
        self.assertEqual(row["controls_under_50"], MASK)

    def test_linked_suppression_and_zeros(self):
        row = summarise(fixture(counts=(109, 330, 9, 30, 100, 300, 0, 0, 0, 0, 100, 300)))
        self.assertTrue(all(row[f] == MASK for f in FIELDS[:6]))
        self.assertEqual(row["controls_under_50"], 0)
        row = summarise(fixture(counts=(100, 300, 0, 0, 100, 300, 10, 0, 10, 0, 100, 290)))
        self.assertEqual(row["controls_under_50"], 10)
        self.assertEqual(row["cases_ineligible"], 0)

    def test_reject(self):
        for changes in ({"site": "unknown"}, {"cases_out": "101"}, {"controls_in": "-1"},
                        {"strict_controls_out": "271"}, {"extra": "0"}, {"controls_in": "NA"}):
            with self.assertRaises(ValueError):
                summarise(dict(fixture(), **changes))

    def test_csv(self):
        with TemporaryDirectory() as d:
            folder = Path(d)
            for sites in (SITES, SITES[:-1], SITES[:-1] + ("hip",)):
                with (folder / "model_eligibility_audit.csv").open("w", newline="") as dst:
                    writer = csv.DictWriter(dst, fieldnames=HEADER)
                    writer.writeheader()
                    writer.writerows(fixture(s) for s in sites)
                if sites != SITES:
                    with self.assertRaises(ValueError):
                        run(folder)
                    continue
                run(folder)
                with (folder / "qa/statistical/model_eligibility_audit_sdc.csv").open() as src:
                    reader = csv.DictReader(src)
                    self.assertEqual(tuple(reader.fieldnames), ("site",) + FIELDS)
                    self.assertEqual(tuple(r["site"] for r in reader), SITES)


if __name__ == "__main__":
    unittest.main()
