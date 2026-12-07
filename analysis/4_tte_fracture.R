

# load in libraries that might be useful and the data

library(ggplot2)
library('tidyverse')
library(knitr)
library(survival)
library(gtsummary)

tte_fracture_dataset <- read_csv(
  here::here("analysis", "dummy_dataset_v2.csv")
)


# going to generate the necessary time to event variables for each of the post fracture outcomes

# NB censoring dates are actually the same for each of the four fracture outcomes, because analysis of each censors for any other fracture
# but whether the event happened or not on the censoring date does vary depending on the outcome we're looking at

# create time to event variables for descriptive and survival analysis

tte_fracture_dataset <- tte_fracture_dataset %>%
  mutate(tte_fracture_end_date = pmin(subsequent_hip_frac_date, subsequent_vert_frac_date,
  subsequent_wrist_frac_date, subsequent_hum_frac_date, study_end, 
  subsequent_death, subsequent_registration_end, na.rm = TRUE))

tte_fracture_dataset <- tte_fracture_dataset %>%
  mutate(tte_fracture_time_to_study_exit = as.numeric(tte_fracture_end_date - index_date))

# indicator variables for censoring in the survival analysis

tte_fracture_dataset <- tte_fracture_dataset %>%
  mutate(tte_fracture_hip = if_else(!is.na(tte_fracture_end_date) & !is.na(subsequent_hip_frac_date) & tte_fracture_end_date == subsequent_hip_frac_date, 1, 0))

tte_fracture_dataset <- tte_fracture_dataset %>%
  mutate(tte_fracture_vertebral = if_else(!is.na(tte_fracture_end_date) & !is.na(subsequent_vert_frac_date) & tte_fracture_end_date == subsequent_vert_frac_date, 1, 0))

tte_fracture_dataset <- tte_fracture_dataset %>%
  mutate(tte_fracture_wrist = if_else(!is.na(tte_fracture_end_date) & !is.na(subsequent_wrist_frac_date) & tte_fracture_end_date == subsequent_wrist_frac_date, 1, 0))

tte_fracture_dataset <- tte_fracture_dataset %>%
  mutate(tte_fracture_humerus = if_else(!is.na(tte_fracture_end_date) & !is.na(subsequent_hum_frac_date) & tte_fracture_end_date == subsequent_hum_frac_date, 1, 0))

#  simple variable with text descriptive of why each patient censored

tte_fracture_dataset <- tte_fracture_dataset %>%
  mutate(censoring_reason = case_when(
    is.na(tte_fracture_end_date) ~ NA_character_,
    tte_fracture_end_date == subsequent_death ~ "Death",
    tte_fracture_end_date == subsequent_hip_frac_date ~ "Hip fracture",
    tte_fracture_end_date == subsequent_vert_frac_date ~ "Vertebral fracture",
    tte_fracture_end_date == subsequent_wrist_frac_date ~ "Wrist fracture",
    tte_fracture_end_date == subsequent_hum_frac_date ~ "Humerus fracture",
    tte_fracture_end_date == subsequent_registration_end ~ "GP registration end",
    tte_fracture_end_date == study_end ~ "Study end",
    TRUE ~ NA_character_
  ))


# going to create a table with the total count of patients at risk, 
# their mean time to event, and their distribution of reasons for censoring

#  Define fracture types

fracture_types <- c("hip", "wrist", "vertebral", "humerus")

for (fracture in fracture_types) {

assign(fracture, tte_fracture_dataset %>%
    filter(index_fracture_type == fracture) %>%
    select(
      patient_id,
      index_fracture_indicator,
      tte_fracture_time_to_study_exit,
      censoring_reason) %>%
    tbl_summary(
      by = index_fracture_indicator,
      type = list(
        tte_fracture_time_to_study_exit ~ "continuous",
        patient_id ~ "continuous",
        censoring_reason ~ "categorical"
      ),
      statistic = list(
        patient_id ~ "{N_nonmiss}",           
        tte_fracture_time_to_study_exit ~ "[{min}, {max}], {mean} ({sd})", 
        censoring_reason ~ "{n} ({p}%)"
      )
    ))
}

# combining them all together

merged <- tbl_merge(
  tbls = list(hip, wrist, humerus, vertebral),
  tab_spanner = c("Hip", "Wrist", "Humerus", "Vertebral")
)

descriptives <- merged %>% as_tibble()

names(descriptives) <- c(
  "Characteristic",
  "Hip: No fracture", "Hip: Fracture",
  "Wrist: No fracture", "Wrist: Fracture",
  "Humerus: No fracture", "Humerus: Fracture",
  "Vertebral: No fracture", "Vertebral: Fracture"
)

# Export
write.csv(descriptives, "output/4_tte_descriptives.csv",
          row.names = FALSE)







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
             prev_wrist_frac, prev_hum_frac, osteo_meds_use), factor),
    time = tte_fracture_time_to_study_exit,
    event = tte_event_fracture_hip
  ) %>%
  filter(time > 0)

  # split the follow up time into four periods

index_hip_outcome_hip_cox_data_split <- survSplit(
  Surv(time, event) ~ ., data = index_hip_outcome_hip_cox_data,
  cut = c(182, 365, 730, 1095, 1460, 1825, 3650),
  start = "tstart", episode = "period"
) %>%
  mutate(period = factor(period, labels =
    c("0-6m", "6-12m", "12-18m", "18-24m", "24-36m","36-48m","48-60m", ">5 years")))

    # fit the model

cox_model <- coxph(
  Surv(tstart, time, event) ~
    index_fracture_indicator +
    index_fracture_indicator:period +
    age_group + sex_on_index + ethnicity + bmi_on_index +
    corticosteroid_use + rheum_sle + fh_osteoporosis +
    alcohol + smoking + efi + hosp_admissions_5yrs +
    prev_hip_frac + prev_vert_frac + prev_wrist_frac +
    prev_hum_frac + osteo_meds_use +
    strata(period),
  data = cox_split,
  id = patient_id
)