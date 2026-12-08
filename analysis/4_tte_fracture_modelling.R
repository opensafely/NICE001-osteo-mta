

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

  # split the follow up time into four periods

index_hip_outcome_hip_cox_data_split <- survSplit(
  Surv(time, event) ~ ., data = index_hip_outcome_hip_cox_data,
  cut = c(182, 365, 730, 1095, 1460, 1825, 3650),
  start = "tstart", episode = "period"
) %>%
  mutate(period = factor(period, labels =
    c("0-6m", "6-12m", "12-24m", "24-36m", "36-48m","48-60m", ">5 years")))

    # fit the model

index_hip_outcome_hip_model <- coxph(
  Surv(tstart, time, event) ~
    index_fracture_indicator +
    index_fracture_indicator * period +
    age_group + sex_on_index + ethnicity + bmi_on_index +
    corticosteroid_use + rheum_sle + fh_osteoporosis +
    alcohol + smoking + efi + hosp_admissions_5yrs +
    prev_hip_frac + prev_vert_frac + prev_wrist_frac +
    prev_hum_frac + osteo_meds_use, 
  data = index_hip_outcome_hip_cox_data_split
)

# extract estimates for specific combinations of interactions of fracture and period 

index_hip_outcome_hip_results_x <- emmeans(
  index_hip_outcome_hip_model,
  ~ index_fracture_indicator | period,
  nuisance = c(
    "age_group", "sex_on_index", "ethnicity",
    "corticosteroid_use", "rheum_sle", "fh_osteoporosis",
    "alcohol", "smoking", "prev_hip_frac",
    "prev_vert_frac", "prev_wrist_frac",
    "prev_hum_frac", "osteo_meds_use"
  )
) %>%
  contrast(method = "revpairwise") %>%
  summary(infer = TRUE, type = "response") %>%
  as_tibble() %>%
  transmute(term = paste("Fracture vs control:", period),
            HR = ratio, lower95 = asymp.LCL,
            upper95 = asymp.UCL, p.value)

# Export
write.csv(index_hip_outcome_hip_results_x, "output/4_tte_index_hip_outcome_hip_results.csv",
          row.names = FALSE)
