
# load in libraries that might be useful and the data

library(ggplot2)
library('tidyverse')
library(knitr)
library(survival)
library(gtsummary)
library(broom)
library(emmeans)

tte_fracture_dataset <- read_csv(
  here::here("analysis", "4_tte_fracture_dataset.csv")
)

# now on to the statistical modelling

# for each combination of index fracture and outcome fracture, need to run two models
# one with just a follow up period and index fracture interaction
# one with a follow up period, index fracture, age, and sex all together interaction
# also conduct and report a likelihood ratio test for the benefit of adding this age and sex interaction

# need to make nice table of the two sets of model outputs that are appended together for each combination
# because many of the models may not converge, need to have a mechanism to keep the loop
# running when model fails without compromising structure - trycatch() deployed for this,
# as well as starting with placeholder results tables and only replacing values with models in it which ran.
# if model doesn't run, placeholder results are exported instead.
# 9999 is the default placeholder value which is replaced only if model actually runs

# first index fracture type of hip and outcome fracture of hip

# Select hip cohort, exclude missing values

index_hip_outcome_hip_cox_data <- tte_fracture_dataset %>%
  filter(index_fracture_type == "hip") %>%
  select(
    patient_id, index_fracture_indicator,
    tte_fracture_time_to_study_exit, tte_fracture_hip,
    age_group, sex_on_index, ethnicity, bmi_on_index,
    corticosteroid_use, rheum_sle, fh_osteoporosis,
    alcohol, smoking, efi, hosp_admissions_5yrs,
    prev_hip_frac, prev_vert_frac, prev_wrist_frac,
    prev_hum_frac, osteo_meds_use
  ) %>%
  drop_na() %>%
  mutate(
    across(c(age_group, sex_on_index, ethnicity,
             corticosteroid_use, rheum_sle, fh_osteoporosis,
             alcohol, smoking, prev_hip_frac, prev_vert_frac,
             prev_wrist_frac, prev_hum_frac, osteo_meds_use, index_fracture_indicator), factor),
    time = tte_fracture_time_to_study_exit,
    event = tte_fracture_hip
  ) %>%
  filter(time > 0)


# split the follow up time into two periods, creating two rows per initial record

index_hip_outcome_hip_cox_data_split <- survSplit(
  Surv(time, event) ~ ., data = index_hip_outcome_hip_cox_data,
  cut = c(365),
  start = "tstart", episode = "period"
) %>%
  mutate(period = factor(period, labels =
    c("0-12m", ">12m")))


# create table of placeholder results

# One row per expected comparison
# Define exact ordering
# note all numeric values from model set to 9999
ages <- c("50-59", "60-69", "70-79", "80-89", "90-99")
sexes <- c("0", "1")
periods <- c("0-12m", ">12m")

# Create placeholders in required order
placeholder <- bind_rows(
  tibble(
    model = "Fracture x period",
    age_group = NA_character_,
    sex_on_index = NA_character_,
    period = periods
  ),
  expand_grid(
    model = "Fracture x period x age x sex",
    sex_on_index = sexes,
    age_group = ages,
    period = periods
  )
) %>%
  mutate(
    term = paste("Fracture vs control:", period),
    HR = 9999, lower95 = 9999,
    upper95 = 9999, p.value = 9999
  )


# define a little wrapper around the cox model to return empty if fitting the model fails
# the newly created safe_cox function will be run to generate the Cox model, it's just an if-else command returning NULL if Cox doesn't run

safe_cox <- function(formula) {
  tryCatch(
    coxph(formula, data = index_hip_outcome_hip_cox_data_split),
    error = function(e) NULL
  )
}

# fit the first model

index_hip_outcome_hip_model <- safe_cox(
  Surv(tstart, time, event) ~
    index_fracture_indicator * period +
    age_group + sex_on_index + ethnicity + bmi_on_index +
    corticosteroid_use + rheum_sle + fh_osteoporosis +
    alcohol + smoking + efi + hosp_admissions_5yrs +
    prev_hip_frac + prev_vert_frac + prev_wrist_frac +
    prev_hum_frac + osteo_meds_use
)

# now run the second model - note it is the same but with additional age and sex interactions

index_hip_outcome_hip_model_x <- safe_cox(
  Surv(tstart, time, event) ~
    index_fracture_indicator * period * age_group * sex_on_index +
    ethnicity + bmi_on_index +
    corticosteroid_use + rheum_sle + fh_osteoporosis +
    alcohol + smoking + efi + hosp_admissions_5yrs +
    prev_hip_frac + prev_vert_frac + prev_wrist_frac +
    prev_hum_frac + osteo_meds_use
)

# moving on to extracting output

# list of variables adjusted for in model which will not be included in the output, so need to be removed from emmeans() which follows
# otherwise they'll clog up the output table
# call these nuisance, will use a couple of times below
nuisance <- c(
  "ethnicity", "corticosteroid_use", "rheum_sle",
  "fh_osteoporosis", "alcohol", "smoking",
  "prev_hip_frac", "prev_vert_frac",
  "prev_wrist_frac", "prev_hum_frac", "osteo_meds_use"
)


# extract estimates for specific combinations of interaction of fracture and period (first model) using emmeans()

# again going to have surrounding code to try and avoid errors where model didn't run

# start with first model

index_hip_outcome_hip_results <- if (!is.null(index_hip_outcome_hip_model)) {

  tryCatch(
    emmeans(
      index_hip_outcome_hip_model, ~ index_fracture_indicator | period,
      nuisance = c(nuisance, "age_group", "sex_on_index")
    ) %>%
      contrast("revpairwise") %>%
      summary(infer = TRUE, type = "response") %>%
      as_tibble() %>%
      transmute(
        model = "Fracture x period",
        age_group = "All", sex_on_index = "All",
        period = as.character(period),
        term = paste("Fracture vs control:", period),
        HR = ratio, lower95 = asymp.LCL,
        upper95 = asymp.UCL, p.value
      ),
    error = function(e) NULL
  )
} else NULL


# now the second

index_hip_outcome_hip_results_x <- if (!is.null(index_hip_outcome_hip_model_x)) {

  tryCatch(
    emmeans(
      index_hip_outcome_hip_model_x, ~ index_fracture_indicator | period * age_group * sex_on_index,
      nuisance = nuisance
    ) %>%
      contrast("revpairwise") %>%
      summary(infer = TRUE, type = "response") %>%
      as_tibble() %>%
      transmute(
        model = "Fracture x period x age x sex",
        age_group = as.character(age_group), sex_on_index = as.character(sex_on_index),
        period = as.character(period),
        term = paste("Fracture vs control:", period),
        HR = ratio, lower95 = asymp.LCL,
        upper95 = asymp.UCL, p.value
      ),
    error = function(e) NULL
  )
} else NULL


# p-value for likelihood ratio test between the two models, i.e. test for improvement from addition of the age/sex interaction
# Use 9999 if either model or the test fails
# and further condition setting it to 9999 if it's still na

index_hip_outcome_hip_p_value_x <- if (!is.null(index_hip_outcome_hip_model) && !is.null(index_hip_outcome_hip_model_x)) {
  tryCatch(
    anova(index_hip_outcome_hip_model, index_hip_outcome_hip_model_x, test = "Chisq")[2, "Pr(>|Chi|)"],
    error = function(e) 9999
  )
} else 9999

if (is.na(index_hip_outcome_hip_p_value_x))
  index_hip_outcome_hip_p_value_x <- 9999


# Combine results from the two models
actual <- bind_rows(
  index_hip_outcome_hip_results,
  index_hip_outcome_hip_results_x
)

# Now only modify the placeholder results if some results from the models exist (i.e. object "actual" has a non-zero number of rows)
# the actual replacement of values is done using rows_update()

# this just sets age and sex to NA for the instance where these were previously defined as 'all' in model output - this is just
# to exactly match the expected output in the placeholder table which leaves these NA for the model not stratifying by age and sex
# can change at some point but not broken
if (nrow(actual) > 0) {
  actual <- actual %>%
    mutate(
      age_group = na_if(age_group, "All"),
      sex_on_index = na_if(sex_on_index, "All")
    )
}

# now do the row update, takes placeholder table and insert actual values where they match on the listed characteristics
# Replace placeholders with available estimates
combined_results <- if (nrow(actual) > 0) {
  rows_update(
    placeholder, actual,
    by = c("model", "age_group", "sex_on_index", "period", "term"),
    unmatched = "ignore"
  )
} else {
  placeholder
} 

# now just some formatting and rearranging of columns in the results table
combined_results <- combined_results %>%
  mutate(
    lrt_p_value = index_hip_outcome_hip_p_value_x,
    index_fracture_type = "Hip",
    outcome_fracture_type = "Hip"
  ) %>%
  select(
    index_fracture_type, outcome_fracture_type,
    model, age_group, sex_on_index, term,
    HR, lower95, upper95, p.value, lrt_p_value
  )

# Export
write.csv(combined_results,
          "output/4_index_hip_outcome_hip_combined_results.csv",
          row.names = FALSE)