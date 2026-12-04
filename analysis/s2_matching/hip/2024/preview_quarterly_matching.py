"""Preview date-stamped hip matching actions and configs for new quarters."""

import argparse
from datetime import date
from pathlib import Path
from string import Template

import yaml


MATCHING_DIR = Path("analysis/s2_matching/hip/2024")
QUARTER_TEMPLATE = MATCHING_DIR.parent / "hip_matching_quarter.template.yaml"
CONFIG_TEMPLATE = MATCHING_DIR.parent / "matching_config_hip.template.json"


def generate_quarterly_matching(starts, previous_period=None):
    if any(start.day != 1 or start.month not in (1, 4, 7, 10) for start in starts):
        raise ValueError("Each quarter must start on 1 January, April, July or October.")
    if starts != sorted(set(starts)):
        raise ValueError("Quarter starts must be unique and in chronological order.")

    template = Template(QUARTER_TEMPLATE.read_text())
    config_template = Template(CONFIG_TEMPLATE.read_text())
    generated = {}
    configs = {}

    for quarter_start in starts:
        period = f"quarter_{quarter_start:%Y_%m_%d}"
        quarter = yaml.safe_load(
            template.substitute(
                fracture_type="hip",
                case_input_action="select_hip_index_event",
                config_dir=MATCHING_DIR.as_posix(),
                ehrql_fracture_args="",
                python_fracture_args="",
                quarter_start=quarter_start.isoformat(),
                period=period,
                previous_period=previous_period or period,
            )
        )
        actions = {**quarter["snapshot_actions"], **quarter["actions"]}

        if previous_period is None:
            # The first quarter has no earlier reservations to read.
            for prefix, option in (
                ("prepare_hip_matching_inputs", "--reserved-controls-file"),
                ("write_reserved_hip_control_ids", "--previous"),
            ):
                action = actions[f"{prefix}_{period}"]
                action["needs"].remove(f"write_reserved_hip_control_ids_{period}")
                action["run"] = action["run"].replace(
                    f"{option} output/reserved_hip_control_ids_{period}.arrow", ""
                )

        generated.update(actions)
        configs[f"matching_config_hip_{period}.json"] = config_template.substitute(fracture_type="hip", period=period)

        # The next quarter gets the cumulative list written after finalisation.
        previous_period = period

    return generated, configs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("preview_dir", type=Path)
    parser.add_argument("--quarter-start", nargs="+", type=date.fromisoformat, required=True)
    parser.add_argument("--previous-period")
    args = parser.parse_args()

    try:
        generated, configs = generate_quarterly_matching(
            args.quarter_start, args.previous_period
        )
    except ValueError as exc:
        parser.error(str(exc))

    args.preview_dir.mkdir(parents=True, exist_ok=True)
    for filename, content in configs.items():
        (args.preview_dir / filename).write_text(content)

    preview = args.preview_dir / "quarterly_actions.yaml"
    preview.write_text(yaml.safe_dump({"actions": generated}, sort_keys=False))
    print(f"Generated {len(generated)} actions in {preview}")


if __name__ == "__main__":
    main()
