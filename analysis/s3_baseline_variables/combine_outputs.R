library(tidyverse)
library(arrow)

# File names for outputs from get_baseline_variables_and_outcomes.py
input_files <- c(
    "output/baseline_variables_and_outcomes_hip_cases.arrow",
    "output/baseline_variables_and_outcomes_hip_controls.arrow",
    "output/baseline_variables_and_outcomes_vertebral_cases.arrow",
    "output/baseline_variables_and_outcomes_vertebral_controls.arrow",
    "output/baseline_variables_and_outcomes_wrist_cases.arrow",
    "output/baseline_variables_and_outcomes_wrist_controls.arrow",
    "output/baseline_variables_and_outcomes_prox_humerus_cases.arrow",
    "output/baseline_variables_and_outcomes_prox_humerus_controls.arrow"
)

# Read all tables in, row-bind all tables into one big table
df <- map(input_files, \(x) read_ipc_file(x)) |>
    list_rbind()

# Write table
write_ipc_file(df, "output/df_for_stats.arrow", compression="zstd")

# Examine binary variables -----------------------------------------------------
# Very basic check for collinearity

# Variables used in the model that won't be examined here:
# - Variables that will be included regardless for stratification (matching variables): 
#   sex_on_index, age group (age recalculated from dob in stats analysis)
# - Categorical variables with more than two levels: ethnicity, alcohol, smoking
# - Numeric variables: bmi_on_index, efi, hosp_admissions_5yrs

# Binary columns that will be adjusted for in modelling
binary_colnames <- c(
  "corticosteroid_use",
  "rheum_sle",
  "fh_osteoporosis",
  "prev_hip_frac",
  "prev_vert_frac",
  "prev_wrist_frac",
  "prev_hum_frac",
  "osteo_meds_use"
)

# *****
# Check that binary columns do not all have the same value for a given fracture type
# e.g. all cases and controls for hip fracture have rheum_sle == 1
# Flag if all patients in fracture type have this value for this column
check_same_val <- map(binary_colnames, \(x) df |> 
  group_by(index_fracture_type, col1_val = .data[[x]]) |> 
    summarise(n = n(),
              .groups = "drop_last") |> 
    mutate(col1 = x, 
           all_col_this_val = n == sum(n)) |> 
    ungroup() |> 
    select(index_fracture_type, col1, col1_val, all_col_this_val)
  ) |> 
  list_rbind()

# Write file for check before stats
write_csv(check_same_val, "output/before_stats_flag_binary_col_same_val.csv")

# *****
# Check binary column pairs (e.g. prev_hip_frac and osteo_meds_use)

# Generate pair combinations for binary columns
binary_col_pairs <- combn(binary_colnames, 2, simplify = FALSE)

# Check correlation for binary column pairs
# Flag if correlation is strong (Pearson correlation coefficient >= 0.9 or <= -0.9)
# Same as the phi coefficient as both are binary variables
# Gives NA if all the values are the same for a column (e.g. rheum_sle is 1 for everyone)
binary_col_pair_corr <- map(unique(df$index_fracture_type), \(frac_type) {
  
  # Filter to fracture type
  cor_df <- df |> 
    filter(index_fracture_type == frac_type)
  
  # Run through column pairs
  map(binary_col_pairs, \(col_pair) {
  
    # Calculate Pearson correlation coefficient for column pair 
    pearson_r <- cor(cor_df[[col_pair[[1]]]], 
                     cor_df[[col_pair[[2]]]])
    
    # Create result row, flag if strong correlation
    tibble_row(index_fracture_type = frac_type,
               col1 = col_pair[[1]],
               col2 = col_pair[[2]],
               pearson_r = round(pearson_r, 3),
               strong_corr_flag = abs(pearson_r) >= 0.9)
    
  }) |> 
    # Combine column pair results for same fracture type
    list_rbind()
  
  }) |> 
  # Combine results for all fracture types
  list_rbind()

# Write file for check before stats
write_csv(binary_col_pair_corr, "output/before_stats_flag_binary_col_pair_correlation.csv")
