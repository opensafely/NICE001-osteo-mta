"""Build the cumulative list of final controls for the next quarter."""

from argparse import ArgumentParser

import pandas as pd


def main():
    parser = ArgumentParser()
    parser.add_argument("--matches", required=True)
    parser.add_argument("--previous")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    # The quarterly action passes the final controls after fracture-date rechecks.
    current = pd.read_feather(args.matches, columns=["patient_id"])
    reserved = current

    if args.previous:
        previous = pd.read_feather(args.previous, columns=["patient_id"])
        reserved = pd.concat([previous, current], ignore_index=True)

    # Store each patient once and sort IDs to keep the file reproducible.
    reserved.drop_duplicates().sort_values("patient_id").reset_index(
        drop=True
    ).to_feather(args.output)


if __name__ == "__main__":
    main()
