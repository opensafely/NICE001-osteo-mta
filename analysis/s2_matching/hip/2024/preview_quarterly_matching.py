"""Preview generated hip matching actions for two known dummy quarters."""

import argparse
from email import parser
import json
from pathlib import Path
from datetime import date

import yaml


MATCHING_DIR = Path("analysis/s2_matching/hip/2024")
APRIL = "april_2024"
JANUARY = "january_quarter_2024"

ACTION_PREFIXES = (
    "generate_hip_matching_attributes",
    "prepare_hip_matching_inputs",
    "match_hip",
    "prepare_hip_matched_controls_for_ehrql",
    "generate_hip_matched_control_attributes",
    "finalise_hip_matches",
    "write_reserved_hip_control_ids",
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("preview_dir", type=Path)

    parser.add_argument("--quarter-start", nargs="+", type=date.fromisoformat, required=True)
    parser.add_argument("--previous-period")

    args = parser.parse_args()

    project = yaml.safe_load(Path("project.yaml").read_text())
    base_config = json.loads(
        (MATCHING_DIR / f"matching_config_hip_{APRIL}.json").read_text()
    )
    args.preview_dir.mkdir(parents=True, exist_ok=True)

    starts = args.quarter_start
    if any(start.day != 1 or start.month not in (1, 4, 7, 10) for start in starts):
        parser.error("Each quarter must start on 1 January, April, July or October.")
    if starts != sorted(set(starts)):
        parser.error("Quarter starts must be unique and in chronological order.")

    generated = {}
    previous_period = args.previous_period

    for quarter_start in starts:
        start = quarter_start.isoformat()
        period = f"quarter_{start.replace('-', '_')}"

        for prefix in ACTION_PREFIXES:
            template = project["actions"][f"{prefix}_{APRIL}"]

            # Replace the current quarter and the prior reservation file
            # in command arguments, dependencies and output declarations.
            action = json.loads(
                json.dumps(template)
                .replace(APRIL, period)
                .replace(JANUARY, previous_period or JANUARY)
                .replace("--anchor_date 2024-04-01", f"--anchor_date {start}")
            )

            if prefix == "prepare_hip_matching_inputs":
                action["run"] = action["run"].replace(
                    "--april", f"--quarter-start {start}"
                ).rstrip()

                if previous_period:
                    action["run"] += (
                        " --reserved-controls-file "
                        f"output/reserved_hip_control_ids_{previous_period}.arrow"
                    )

            if not previous_period:
                # The first quarter starts its own list of final controls.
                if prefix in (
                    "prepare_hip_matching_inputs",
                    "write_reserved_hip_control_ids",
                ):
                    action["needs"].remove(f"write_reserved_hip_control_ids_{JANUARY}")

                if prefix == "write_reserved_hip_control_ids":
                    action["run"] = action["run"].replace(
                        f"--previous output/reserved_hip_control_ids_{JANUARY}.arrow",
                        "",
                    )

            generated[f"{prefix}_{period}"] = action

        config = {**base_config, "output_suffix": f"_hip_{period}"}
        config_path = args.preview_dir / f"matching_config_hip_{period}.json"
        config_path.write_text(json.dumps(config, indent=2) + "\n")

        # The next quarter gets the cumulative list written after finalisation.
        previous_period = period

    preview = args.preview_dir / "quarterly_actions.yaml"
    preview.write_text(yaml.safe_dump({"actions": generated}, sort_keys=False))
    print(f"Generated {len(generated)} actions in {preview}")


if __name__ == "__main__":
    main()