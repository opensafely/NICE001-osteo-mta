library(tidyverse)
library(arrow)
if (!("write_ipc_file" %in% getNamespaceExports("arrow"))) write_ipc_file <- arrow::write_feather
if (!("read_ipc_file" %in% getNamespaceExports("arrow"))) read_ipc_file <- arrow::read_feather

options(arrow.int64_downcast = FALSE)
fractures <- c("hip", "vertebral", "wrist", "prox_humerus")
fields <- c(patient_id = "patient_id", match_id = "set_id",
            index_date = "index_date", index_fracture_type = "fracture_type",
            index_fracture_indicator = "case", gp_practice_on_index = "practice",
            sex_on_index = "sex")

check_extract <- function(fracture, role) {
  suffix <- paste0(fracture, "_", role, ".arrow")
  fail <- function(reason) stop(suffix, " - ", reason, call. = FALSE)
  input <- read_ipc_file(paste0("output/baseline_input_", suffix),
                         col_select = unname(fields))
  out <- read_ipc_file(paste0("output/baseline_variables_and_outcomes_", suffix))
  if (anyDuplicated(names(out)) || !all(names(fields) %in% names(out))) {
    fail("missing or duplicated columns")
  }
  if (anyNA(input) || anyDuplicated(as.character(input$patient_id)) ||
      !all(input$fracture_type == fracture) ||
      !all(input$case == as.integer(role == "cases")) ||
      !all(input$sex %in% c("male", "female", "unknown", "intersex"))) {
    fail("invalid matching input")
  }

  # Retain the pre-exclusion set membership to detect partially removed sets.
  sets <- data.frame(id = as.character(input$set_id), sex = as.character(input$sex))
  eligible <- input[input$sex %in% c("male", "female"), ]
  eligible$sex <- as.integer(eligible$sex == "female")
  ids <- as.character(out$patient_id)
  pos <- match(ids, as.character(eligible$patient_id))
  if (anyNA(ids) || anyDuplicated(ids) || anyNA(pos) || length(ids) != nrow(eligible)) {
    fail("eligible patient IDs differ")
  }
  for (field in names(fields)) {
    expected <- as.character(eligible[[fields[[field]]]][pos])
    if (!identical(as.character(out[[field]]), expected)) {
      fail(paste("mismatch in", field))
    }
  }
  list(rows = out, sets = sets)
}

check_cohort <- function(fracture) {
  cases <- check_extract(fracture, "cases")
  controls <- check_extract(fracture, "controls")
  i <- match(controls$sets$id, cases$sets$id)
  if (anyDuplicated(cases$sets$id) || anyNA(i) ||
      !all(tabulate(i, nbins = nrow(cases$sets)) %in% 1:4) ||
      any(controls$sets$sex != cases$sets$sex[i])) {
    stop(fracture, " - inconsistent matched sets", call. = FALSE)
  }
  list(cases$rows, controls$rows)
}

exports <- do.call(c, lapply(fractures, check_cohort))
if (!all(vapply(exports, function(x) identical(names(x), names(exports[[1]])), logical(1)))) {
  stop("Baseline extract columns differ", call. = FALSE)
}
df <- bind_rows(exports)
rm(exports)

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
check_same_val <- map(binary_colnames, function(x) df %>%
  group_by(index_fracture_type, col1_val = .data[[x]]) %>%
    summarise(n = n(),
              .groups = "drop_last") %>%
    mutate(col1 = x,
           all_col_this_val = n == sum(n)) %>%
    ungroup() %>%
    select(index_fracture_type, col1, col1_val, all_col_this_val)
  ) %>%
  bind_rows()

# Write file for check before stats
dir.create("output/qa/baseline", recursive=TRUE, showWarnings=FALSE)
write_csv(check_same_val, "output/qa/baseline/before_stats_flag_binary_col_same_val.csv")

# *****
# Check binary column pairs (e.g. prev_hip_frac and osteo_meds_use)

# Generate pair combinations for binary columns
binary_col_pairs <- combn(binary_colnames, 2, simplify = FALSE)

# Check correlation for binary column pairs
# Flag if correlation is strong (Pearson correlation coefficient >= 0.9 or <= -0.9)
# Same as the phi coefficient as both are binary variables
# Gives NA if all the values are the same for a column (e.g. rheum_sle is 1 for everyone)
binary_col_pair_corr <- map(unique(df$index_fracture_type), function(frac_type) {

  # Filter to fracture type
  cor_df <- df %>%
    filter(index_fracture_type == frac_type)

  # Run through column pairs
  map(binary_col_pairs, function(col_pair) {

    # Calculate Pearson correlation coefficient for column pair
    pearson_r <- cor(cor_df[[col_pair[[1]]]],
                     cor_df[[col_pair[[2]]]])

    # Create result row, flag if strong correlation
    tibble_row(index_fracture_type = frac_type,
               col1 = col_pair[[1]],
               col2 = col_pair[[2]],
               pearson_r = round(pearson_r, 3),
               strong_corr_flag = abs(pearson_r) >= 0.9)

  }) %>%
    # Combine column pair results for same fracture type
    bind_rows()

  }) %>%
  # Combine results for all fracture types
  bind_rows()

# Write file for check before stats
write_csv(binary_col_pair_corr, "output/qa/baseline/before_stats_flag_binary_col_pair_correlation.csv")

# Use the statistical scripts' fracture label only at the handover.
df$index_fracture_type <- as.character(df$index_fracture_type)
df$index_fracture_type[df$index_fracture_type == "prox_humerus"] <- "humerus"
write_ipc_file(df, "output/df_for_stats.arrow", compression = "zstd")
