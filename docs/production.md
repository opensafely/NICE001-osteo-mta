# Osteoporosis MTA | TPP production runbook

Use a fresh TPP workspace for the cohort with index-date age and sex eligibility.
Record the workspace, branch, full Git commit, job request, execution time, QA
outcome and next action for each submission. Avoid changing the branch tip during
a stage. A completed job confirms execution only.

See the [output manifest](output_manifest.md) for QA and reporting locations.
Use one revision for downstream work and record it separately from matching.

## Before submitting

From the repository root, check the generated workflow and run the local tests.
These commands use repository fixtures or generated rows.

```bash
set -e
opensafely exec r:v3 Rscript scripts/create_project.R --check
for t in analysis/s1_cohort/*/test_dataset_definition*.py analysis/s2_matching/hip/2024/test_dataset_definition_hip_matching_2024.py
do
  opensafely exec ehrql:v1 assure "$t"
done
opensafely exec python:v2 python test_quarterly_eligibility.py
opensafely exec python:v2 python analysis/s4_statistical_analysis/test_eligibility_sdc.py
opensafely exec python:v2 python analysis/s4_statistical_analysis/test_model_review.py
opensafely exec python:v2 python analysis/s4_statistical_analysis/test_baseline_reporting.py
opensafely exec r:v3 Rscript test_stage4_pipeline.R --compare-cox
```

The generator should report 26 quarters per fracture type and 646 matching actions.
These comprise 26 shared snapshots, five steps per site-quarter across 104
site-quarters, and 100 reservation writers. All 104 finalisations feed the combined
cohort. There is no subsequent quarter to consume the last four reservation files.
To change the schedule, edit the generator or templates, regenerate with
`Rscript scripts/create_project.R` in the same R image and inspect the diff.

## What to select in Jobs

Select only the named actions at each step. Check the planned dependencies before
submission. Avoid a blanket run or forced refresh. QA actions on separate branches
of the workflow need explicit selection. Review the outputs inside the secure
environment before advancing.

### 1. Select index cases

- `prepare_hip_selection_qa`
- `prepare_wrist_selection_qa`
- `prepare_vertebral_selection_qa`
- `prepare_prox_humerus_selection_qa`
- `prepare_vertebral_overflow_qa`

Review selection checks, age bands, candidate overflow and site totals. Cases
must be aged 50–99 inclusive and have sex recorded as male or female.
See the [selection guide](repository_and_cohort_scripts_guide.md).

### 2. Match all four cohorts

Select `prepare_full_period_matching_qa`. It includes `combine_matched_cohort`.
The directory name hip/2024 is historical. Shared scripts cover the full schedule.
A person aged 49 at the snapshot can qualify after turning 50. Both roles must
be aged 50–99 on the index date. Check eligibility again after provisional matching.

Review `full_period_matching_summary_sdc.csv` for quarterly coverage, unmatched
cases, losses during rechecks and retained controls. Investigate unexplained
changes before extracting baseline data. See the [matching guide](matching_process_guide.md).

### 3. Extract baseline variables and outcomes

Select `prepare_post_matching_qa` and `prepare_pre_index_death_qa`. The first
uses eight full extractions, one per role and fracture site. The second makes a
separate death-date check. Review population reconciliation, pre-index deaths,
missingness, distributions, frailty and follow-up. Check registration end dates
against care-home admissions. Leave alcohol and eFI definitions unchanged pending
methods review.

### 4. Check statistical inputs

- `prepare_eligibility_sdc`
- `prepare_baseline_descriptives_sdc`
- `qa_covariate_retention`
- `qa_completeness_profiles`

Review input checks, correlations, eligibility losses and complete-case retention
by site and role. The statistical preparation code can still read legacy inputs
with controls outside 50–99. Production eligibility is enforced upstream. Investigate
any recorded age exclusions in a fresh build. A suppressed count is inconclusive.
For categorical summaries, denominators repeat across categories. Use category
counts and the nonmissing denominator when comparing proportions.

**Handover stopping point.** Record outstanding decisions on missing data,
covariate definitions, same-day outcomes and censoring. Confirm methods and
resource feasibility before requesting the full models.

### 5. Fit agreed models and check results

| Select separately | Work triggered |
|---|---|
| `review_fracture_models` | Subsequent fracture descriptions, Cox models and output review |
| `review_carehome_models` | Care-home admission among those outside care homes at index, including 1,000 bootstrap replicates per model |
| `review_death_models` | Mortality model 6 including 1,000 bootstrap replicates per model |

For descriptions alone select `4_tte_fracture_descs`, `5_tte_carehome_descs`
or `6_tte_death_descs`. The review actions above can launch expensive fits.
Request supplementary mortality actions separately when needed.

- `6a_tte_death_modelling_all` fits period-specific effects with 1,000 bootstrap draws per model. Check `output/qa/diagnostics/6a_model_status.csv` before interpretation.
- `7_tte_death_crude` produces unadjusted Kaplan–Meier estimates for sense checks.

Both depend on `6_tte_death_descs`. Both results tables are highly sensitive.
The review action for script 6 does not cover them. Keep them internal until a
dedicated disclosure review workflow has been implemented and checked.

Check model status files for 5 and 6, fit failures, warnings and invalid predictions.
Reconcile the model populations, time horizons and estimates with supporting
statistics. Independently reproduce a selected hazard ratio. Review suppression,
denominators and contextual information before requesting release through Airlock.
Highly sensitive intermediate outputs stay inside the workflow.

## Restart after changes

Identify the earliest changed input, action or shared helper and explicitly rerun
affected actions and downstream consumers. Confirm the selected revision and
input provenance in Jobs. Preserve unaffected results where valid.

| Change | Earliest work to repeat |
|---|---|
| Case definitions or eligibility | Affected case selection, then matching and downstream analysis |
| Matching criteria or reservations | Affected matching chain from the first changed quarter, then combination and later stages |
| Extracted variables or codelists | Affected full extracts, then recombine, repeat QA and downstream analyses |
| Missingness or transformations with fields already available | Statistical preparation or first affected consumer |
| Censoring or outcome rules with dates available | Affected outcome descriptions, models and review |
| Model specification or bootstrap | Affected fits and review |
| Disclosure rules alone | Affected review actions if underlying results remain valid |
