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