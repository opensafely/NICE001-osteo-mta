library(survival)
library(tidyverse)
library(arrow)
library(broom)
library(janitor)

# Read data
# raw_df <- read_ipc_file("output/statistical_input.arrow")

# For dummy run
raw_df <- read_csv(
    "analysis/s4_statistical_analysis/dummy/4_tte_fracture_dataset.csv",
    col_types = "__ccccDDiiidiiiiccdiiiiiiDDDDDDDDicc_______"
)

# Clean variables 
df <- raw_df |>
  mutate(
    smoking = replace_na(smoking, "4"),
    alcohol = replace_na(alcohol, "7"),
    bmi_on_index = case_when(
      bmi_on_index <= 19 ~ "<= 19",
      bmi_on_index > 19 ~ "> 19",
      is.na(bmi_on_index) ~ "missing"
    )
  ) |>
  mutate(
    across(
      c(index_fracture_indicator, age_group2, bmi_on_index, alcohol, smoking),
      as_factor
    )
  )

# Hip fracture events in hip fracture cohort --------------------------

# Calculate survival time and event status
hip_df <- df |>
  filter(index_fracture_type == "hip") |>
  # Subsequent hip fracture event
  mutate(
    # Get earliest of subsequent fracture date (any of the four), study end date, 
    # death or registration end date
    exit_date = pmin(
      study_end,
      subsequent_death,
      subsequent_registration_end, 
      subsequent_hip_frac_date, 
      subsequent_vert_frac_date, 
      subsequent_wrist_frac_date, 
      subsequent_hum_frac_date,
      na.rm = TRUE
    ),
    # Whether or not a hip fracture event occurred on the exit date
    event = if_else(!is.na(subsequent_hip_frac_date) & (subsequent_hip_frac_date == exit_date), 1, 0),
    # Calculate survival time in days
    time = interval(index_date, exit_date) / ddays(1)
  )

# Split by 0-12 months and >12 months
hip_df_period <- survSplit(
  Surv(time, event) ~ ., 
  data = hip_df,
  cut = c(365.25),
  episode = "period"
) |>
  mutate(period = factor(period))

# Base model: Fracture x period (no age and sex interaction)

hip_hip <- coxph(
  Surv(tstart, time, event) ~ index_fracture_indicator * period + 
    age_group2 + 
    sex_on_index +
    care_home_on_index +
    ethnicity +
    bmi_on_index + 
    corticosteroid_use + 
    rheum_sle + 
    fh_osteoporosis + 
    alcohol + 
    smoking + 
    efi + 
    hosp_admissions_5yrs + 
    prev_hip_frac +
    prev_vert_frac + 
    prev_wrist_frac + 
    prev_hum_frac + 
    osteo_meds_use, 
  data = hip_df_period
)

model_summ <- tidy(
  hip_hip, 
  exponentiate = TRUE, # Return HR, not log HR
  conf.int = TRUE) |> 
  clean_names()

# Check PH assumption
hip_hip$zph <- cox.zph(hip_hip)

# Headline results
hr_case_vs_control_first_12m <- model_summ$estimate[[which(model_summ$term == "index_fracture_indicator1")]]
hr_case_vs_control_after_12m <- hr_case_vs_control_first_12m * model_summ$estimate[[which(model_summ$term == "index_fracture_indicator1:period2")]]

lower_95ci_hr_case_vs_control_first_12m <- model_summ$conf_low[[which(model_summ$term == "index_fracture_indicator1")]]
upper_95ci_hr_case_vs_control_first_12m <- model_summ$conf_high[[which(model_summ$term == "index_fracture_indicator1")]]

vcov_matrix <- vcov(hip_hip)

se_index_fracture_plus_interaction <- sqrt(vcov_matrix["index_fracture_indicator1", "index_fracture_indicator1"] +
                                          vcov_matrix["index_fracture_indicator1:period2", "index_fracture_indicator1:period2"] +
                                          2 * vcov_matrix["index_fracture_indicator1", "index_fracture_indicator1:period2"]
                                          ) 

log_hr_case_vs_control_after_12m <- log(hr_case_vs_control_after_12m) 

lower_95ci_hr_case_vs_control_after_12m <- exp(log_hr_case_vs_control_after_12m - 1.96 * se_index_fracture_plus_interaction)
upper_95ci_hr_case_vs_control_after_12m <- exp(log_hr_case_vs_control_after_12m + 1.96 * se_index_fracture_plus_interaction)

results <- tribble(
  ~index_fracture_type, ~outcome_fracture_type, ~model, ~age_group, ~sex_on_index, ~term, ~HR, ~lower95, ~upper95,
  "hip", "hip", "Fracture x period", NA_character_, NA_character_, "Fracture vs control: 0-12m", hr_case_vs_control_first_12m, lower_95ci_hr_case_vs_control_first_12m, upper_95ci_hr_case_vs_control_first_12m,
  "hip", "hip", "Fracture x period", NA_character_, NA_character_, "Fracture vs control: >12m", hr_case_vs_control_after_12m, lower_95ci_hr_case_vs_control_after_12m, upper_95ci_hr_case_vs_control_after_12m
)

write_csv(results, "analysis/s4_statistical_analysis/dummy/hip_hip_fracture_period_results.csv")
write_csv(model_summ, "analysis/s4_statistical_analysis/dummy/hip_hip_fracture_period_model_summ.csv")