# Quarterly hip matching

The pipeline starts with one selected hip fracture per case. It uses a snapshot at the start of each quarter to find potential controls, then checks each proposed match again on the case’s actual fracture date. That date is the index date for both the case and its controls.

## Repository layout

| Where | What lives there |
| --- | --- |
| `analysis/s1_cohort/` | Cohort selection code that picks the index fracture for each person. |
| `analysis/s2_matching/` | Matching code. `hip/` holds the quarterly templates, `hip/2024/` holds the scripts used across all hip quarters, and `shared/` holds code used by more than one fracture type. |
| `analysis/s3_baseline_variables/` | Code for extracting baseline information for the analysis. |
| `scripts/` and `project.yaml` | The R generator and the action list that OpenSAFELY runs. |
| `codelists/` and `local_codelists/` | Clinical code lists used by the extracts. |
| `docs/` and `output/` | Review guides live in `docs/`. The pipeline writes its results to `output/`. |

## Where to review the code

| Step | Main file | What it does |
| --- | --- | --- |
| Build the control pool | [Snapshot extract](../analysis/s2_matching/hip/2024/dataset_definition_hip_matching_2024.py) and [input preparation](../analysis/s2_matching/hip/2024/prepare_hip_matching_inputs_2024.py) | Takes the quarter’s cases and the snapshot of potential controls. Removes controls already used in earlier quarters. |
| Match cases and controls | [Matching settings](../analysis/s2_matching/hip/matching_config_hip.template.json) | Selects up to four provisional controls per case, using sex, GP practice, care-home status and age within three years. |
| Recheck on the index date | [Index-date extract](../analysis/s2_matching/hip/2024/dataset_definition_hip_matched_controls_2024.py) and [final checks](../analysis/s2_matching/hip/2024/finalise_hip_matches_2024.py) | Rechecks the match and the control’s eligibility on the case’s fracture date. Keeps cases with at least one eligible control. |
| Carry forward used controls | [Control reservation script](../analysis/s2_matching/hip/2024/write_reserved_control_ids.py) | Adds only final controls to the list used by the next included quarter. |

The [quarterly template](../analysis/s2_matching/hip/hip_matching_quarter.template.yaml) defines the steps once. [`scripts/create_project.R`](../scripts/create_project.R) fills in the dates and writes the actions into [`project.yaml`](../project.yaml), which OpenSAFELY runs.

## What the code is designed to implement from the SAP

- **Match on the case’s fracture date.** A control must be at least 18, within three years of the case’s age, and match on sex, GP practice and care-home status on that date. Cases need all four matching fields to enter the matcher.
- **Apply the eligibility rules on that same date.** The control must have at least six months at their current GP practice and no recorded hip fracture in GP or hospital records from six calendar months before the index date through the index date, inclusive.
- **Keep eligible matched sets.** A case needs at least one eligible control after the recheck. A person can serve as a control for someone else if eligible on that date. The matcher excludes self-matches.
- **Use each final control once within the hip cohort.** The list of final controls carries forward across quarters, including skipped quarters. A provisional control who fails the recheck can be considered again.

## Final output

`output/final_matched_combined_hip_<quarter>.arrow` has one row per person in a matched set. A case with four controls gives five rows with the same set ID and index date. A final set can have one to four controls, depending on how many are found and pass the recheck. The file includes the patient ID, fracture type and case/control flag. There are also separate files for final cases and final controls.

## Extending matching to the other cohorts

The quarterly matching workflow is implemented for hip. Wrist, vertebral and proximal humerus have actions that use a [shared script to extract case attributes](../analysis/s2_matching/shared/dataset_definition_case_matching_attributes.py) on their fracture dates.

The hip workflow generates **26 quarterly snapshots**. Each snapshot is taken on the first day of the month shown.

| Year | Snapshot months | Quarters |
| --- | --- | ---: |
| 2019 | January, April, July, October | 4 |
| 2020 | January, April, July | 3 |
| 2021 | April, October | 2 |
| 2022 | January, April, July, October | 4 |
| 2023 | January, April, July, October | 4 |
| 2024 | January, April, July, October | 4 |
| 2025 | January, April, July, October | 4 |
| 2026 | January | 1 |

The study window is **1 March 2019 to 31 January 2026**. The January 2019 snapshot supplies controls for March cases, and the January 2026 snapshot supplies controls for January cases. The quarters starting October 2020, January 2021 and July 2021 are fully excluded by the COVID date rules. In partially excluded quarters, cohort selection supplies only cases from eligible dates.

The plan is to reuse this schedule and workflow for wrist, vertebral and proximal humerus, with each fracture type’s own history check and list of used controls. Once all four are matched and checked, the proposed handoff is one combined table that keeps the fracture type, matched set ID and index date for every person in a set.
