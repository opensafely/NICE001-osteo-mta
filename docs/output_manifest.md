# Production output manifest

This layout takes effect when each downstream action runs on the updated revision.
Existing files stay where they were written. No extra reporting action is required.
Do not run all actions to populate the folders.

- Keep case selection, vertebral overflow and full-period matching QA directly in
  `output/`. After matching check `output/full_period_matching_summary_sdc.csv`.
- The existing baseline and statistical actions create the QA subdirectories.
  Model status flags are internal checks. Review them before interpreting results.
- The seven reporting CSVs are candidates for Airlock review. Keep the supporting
  tables with their corresponding estimates. Check status, suppression, populations,
  model selection and uncertainty before requesting release. Scripts 6a and 7
  have no release tables here.
- The listed actions can trigger upstream work, including full bootstraps for
  care-home and mortality review. Check dependencies first. Record the commit
  and request ID for each stage. Check that new outputs correspond to that run.
- Restricted intermediates and their sensitivity levels are unchanged.
  The folder name never grants permission to release data.

## Files by destination

### `output/qa/baseline/`

| File | Existing action |
| --- | --- |
| `before_stats_flag_binary_col_same_val.csv` | `combine_after_extracting_baseline_variables_and_outcomes` |
| `before_stats_flag_binary_col_pair_correlation.csv` | `combine_after_extracting_baseline_variables_and_outcomes` |
| `qa_post_matching_population.csv` | `prepare_post_matching_qa` |
| `qa_baseline_completeness.csv` | `prepare_post_matching_qa` |
| `qa_baseline_distributions.csv` | `prepare_post_matching_qa` |
| `qa_frailty.csv` | `prepare_post_matching_qa` |
| `qa_followup.csv` | `prepare_post_matching_qa` |
| `qa_pre_index_death.csv` | `prepare_pre_index_death_qa` |

### `output/qa/diagnostics/`

| File | Existing action |
| --- | --- |
| `5_model_status.csv` | `5_tte_carehome_modelling_all` |
| `6_model_status.csv` | `6_tte_death_modelling_all` |
| `6a_model_status.csv` | `6a_tte_death_modelling_all` |

### `output/qa/statistical/`

| File | Existing action |
| --- | --- |
| `statistical_input_schema.csv` | `prepare_statistical_input` |
| `statistical_input_checks.csv` | `check_statistical_input` |
| `statistical_binary_correlations.csv` | `check_statistical_input` |
| `model_eligibility_audit_sdc.csv` | `prepare_eligibility_sdc` |
| `qa_covariate_retention.csv` | `qa_covariate_retention` |
| `qa_missingness_overlap.csv` | `qa_covariate_retention` |
| `qa_completeness_profiles.csv` | `qa_completeness_profiles` |

### `output/reporting/baseline/`

| File | Existing action |
| --- | --- |
| `3_descriptive_results_sdc.csv` | `prepare_baseline_descriptives_sdc` |

### `output/reporting/care_home/`

| File | Existing action |
| --- | --- |
| `5_all_carehome_cox_results_sdc.csv` | `review_carehome_models` |

### `output/reporting/mortality/`

| File | Existing action |
| --- | --- |
| `6_all_death_cox_results_sdc.csv` | `review_death_models` |

### `output/reporting/subsequent_fractures/`

| File | Existing action |
| --- | --- |
| `4_all_fracture_cox_results_sdc.csv` | `review_fracture_models` |

### `output/reporting/supporting_information/`

| File | Existing action |
| --- | --- |
| `4_all_fracture_cox_model_stats_sdc.csv` | `review_fracture_models` |
| `5_all_carehome_cox_model_stats_sdc.csv` | `review_carehome_models` |
| `6_all_death_cox_model_stats_sdc.csv` | `review_death_models` |
