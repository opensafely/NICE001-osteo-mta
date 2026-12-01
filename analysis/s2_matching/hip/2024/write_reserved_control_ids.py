"""Carry forward the IDs of provisionally selected controls."""

from argparse import ArgumentParser

import pandas as pd


def main():
    parser = ArgumentParser()
    parser.add_argument("--matches", required=True)
    parser.add_argument("--previous")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    # Use the matcher output so selections are reserved before eligibility rechecks.
    current = pd.read_feather(args.matches, columns=["patient_id"])
    reserved = current

    if args.previous:
        previous = pd.read_feather(args.previous, columns=["patient_id"])
        reserved = pd.concat([previous, current], ignore_index=True)

    reserved.drop_duplicates().sort_values("patient_id").reset_index(
        drop=True
    ).to_feather(args.output)


if __name__ == "__main__":
    main()