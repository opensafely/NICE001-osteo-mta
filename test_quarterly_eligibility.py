"""Run from repository root. Only synthetic data in a temporary directory."""
import json
from pathlib import Path
import tempfile
import pandas as pd
from osmatching.osmatching import match
from osmatching.utils import MatchConfig


def test_quarterly_age():
    config = Path("analysis/s2_matching/hip/2024/matching_config_hip_quarter_2024_01_01.json")
    with tempfile.TemporaryDirectory() as tmp:
        cfg = MatchConfig.from_dict(dict(json.loads(config.read_text()), output_path=tmp,
                                         output_format="csv"))
        cases = pd.DataFrame(dict(age=[50, 99], sex="female", practice="P",
                                  care_home="not_care_home", index_date="2024-02-01"),
                             index=pd.Index([1, 2], name="patient_id"))
        controls = pd.DataFrame(dict(age=[49, 49, 99, 99, 50, 53, 54, 96, 95, 50],
            age_increase_date=["2024-02-01", "2024-03-01", "2024-02-01", "2024-03-01"] + [None]*6,
            sex=["female"]*9+["male"], practice="P", care_home="not_care_home"),
            index=pd.Index(range(10, 20), name="patient_id"))
        _, matched = match(cases, controls, cfg)
        assert set(matched.index) == {10, 13, 14, 15, 17}, matched
        print("PASS quarterly birthday, age limits, sex and age tolerance")


if __name__ == "__main__":
    test_quarterly_age()
