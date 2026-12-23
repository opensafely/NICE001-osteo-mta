# Quarterly fracture matching

The pipeline starts with one selected fracture per case within each fracture type. One snapshot at the start of each quarter supplies potential controls for all four fracture types. Each cohort matches separately and checks its proposed matches again on the case’s actual fracture date. That date is the index date for both the case and its controls.

## Repository layout

| Where | What lives there |
| --- | --- |
| `analysis/s1_cohort/` | Cohort selection code that picks the index fracture for each person. |
| `analysis/s2_matching/` | Matching code. `hip/` holds the templates, `hip/2024/` holds the existing matching scripts now reused across fracture types, and `shared/` holds the case-attribute extract. |
| `analysis/s3_baseline_variables/` | Code for extracting baseline information for the analysis. |
| `scripts/` and `project.yaml` | The R generator and the action list that OpenSAFELY runs. |
| `codelists/` and `local_codelists/` | Clinical code lists used by the extracts. |
| `docs/` and `output/` | Review guides live in `docs/`. The pipeline writes its results to `output/`. |

## Matching steps (jobs in yaml)

The job names below are shortened. In `project.yaml`, `<type>` is the fracture type and each job name ends with its quarter.

| Job name | What it means | Where to look |
| --- | --- | --- |
| `generate_matching_attributes` | **Build the shared control snapshot.** Extracts details on potential controls at the start of the quarter. All four fracture types start from this file. | [Snapshot extract](../analysis/s2_matching/hip/2024/dataset_definition_hip_matching_2024.py) |
| `prepare_<type>_matching_inputs` | **Get the cases and controls ready to match.** Takes the quarter’s cases and the shared snapshot, removes controls already used for this fracture type, and writes two files for the matcher. | [Input preparation](../analysis/s2_matching/hip/2024/prepare_hip_matching_inputs_2024.py) |
| `match_<type>` | **Pick provisional controls.** Finds up to four controls per case using sex, GP practice, care-home status and age within three years. | [Matcher](../osmatching/osmatching.py) and [matching settings](../analysis/s2_matching/hip/matching_config_hip.template.json) |
| `prepare_<type>_matched_controls_for_ehrql` | **Make the list for the recheck.** Gives ehrQL each provisional control’s ID, matched set ID and the date of their case’s fracture. | [Recheck input preparation](../analysis/s2_matching/hip/2024/prepare_hip_matched_controls_for_ehrql_2024.py) |
| `generate_<type>_matched_control_attributes` | **Look up the controls again on the case date.** Gets the details needed to check the match, GP registration and recent fracture history on that date. | [Index-date extract](../analysis/s2_matching/hip/2024/dataset_definition_hip_matched_controls_2024.py) |
| `finalise_<type>_matches` | **Keep the matches that pass.** Applies the index-date checks and keeps each case that still has at least one eligible control. | [Final checks](../analysis/s2_matching/hip/2024/finalise_hip_matches_2024.py) |
| `write_reserved_<type>_control_ids` | **Save the list of used controls.** Runs only when another included quarter follows. Carries final control IDs forward so they cannot be used again for this fracture type. | [Control reservation script](../analysis/s2_matching/hip/2024/write_reserved_control_ids.py) |

The [quarterly template](../analysis/s2_matching/hip/hip_matching_quarter.template.yaml) defines the steps once. [`scripts/create_project.R`](../scripts/create_project.R) fills in the dates and writes the actions into [`project.yaml`](../project.yaml), which OpenSAFELY runs.

## What the code is designed to implement from the SAP

- **Match on the case’s fracture date.** Cases and controls must be 50–99 with recorded sex male or female. A control must be within three years of the case’s age, and match on sex, GP practice and care-home status on that date. Cases need all four matching fields to enter the matcher.
- **Apply the eligibility rules on that same date.** The control must have at least six months at their current GP practice and no recorded fracture of the same type in GP or hospital records from six calendar months before the index date through the index date, inclusive.
- **Keep eligible matched sets.** A case needs at least one eligible control after the recheck. A person can serve as a control for someone else if eligible on that date. The matcher excludes self-matches.
- **Use each final control once per fracture type.** The list of final controls carries forward across quarters, including skipped quarters. A provisional control who fails the recheck can be considered again.

## Final output

`output/final_matched_combined_<fracture_type>_<quarter>.arrow` has one row per person in a matched set. A case with four controls gives five rows with the same set ID and index date. A final set can have one to four controls, depending on how many are found and pass the recheck. The file includes the patient ID, fracture type and case/control flag. There are also separate files for final cases and final controls.

### Full-period QA and baseline extraction

| Action | Output | Use |
| --- | --- | --- |
| `combine_matched_cohort` | `output/combined_matched_cohort.arrow` | Stacks final matched sets across all included quarters and fracture types. |
| `prepare_full_period_matching_qa` | `output/full_period_matching_summary_sdc.csv` | Checks the combined rows against the quarterly outputs and summarises matching in Airlock. |
| `prepare_baseline_cohort_inputs` | `output/baseline_input_<fracture_type>_<role>.arrow` | Writes one full-period case file and one control file per fracture type. Each file has one row per patient. |

The combined table has one row per person in a matched set, identified by `fracture_type`, `set_id` and `patient_id`. A person can appear in more than one set with different index dates. The baseline split retains the matching fields and creates eight patient-level files inside TPP. Use `cases` and `controls` for `<role>` and `hip`, `vertebral`, `wrist` and `prox_humerus` for `<fracture_type>`.

## Quarterly schedule across the cohorts

The same workflow now runs separately for hip, wrist, vertebral and proximal humerus. The three newer cohorts use a [shared script to extract case attributes](../analysis/s2_matching/shared/dataset_definition_case_matching_attributes.py) on their fracture dates. Each cohort uses its own fracture history codelists and keeps its own list of used controls.

The workflow generates **26 quarterly snapshots shared by all four fracture types**. Each snapshot is taken on the first day of the month shown. It includes people aged 49 at the start of the quarter so they can be considered if they turn 50 by the case’s fracture date. The provisional matcher uses the control’s age on that date and keeps the three-year age tolerance. Each snapshot includes a separate fracture-history flag per type for QA. Final eligibility is checked on the actual index date.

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

The proposed downstream handoff is one combined table that keeps the fracture type, matched set ID and index date for every person in a set.
