
## data prep

# load in libraries that might be useful and the data

library(tidyverse)
library(survival)
library(emmeans)
library(broom)

tte_fracture_dataset <- read_csv(
  here::here("analysis", "4_tte_fracture_dataset.csv")
)

# define lists of fracture types, age and sex categories, and variables which will be adjusted for but not included in reported output (nuisance)

fracture_types <- c("hip", "wrist", "vertebral", "humerus")

ages <- c("50-64", "65-99")
sexes <- c("0", "1")
periods <- c("0-12m", ">12m")

nuisance <- c(
  "ethnicity", "corticosteroid_use", "rheum_sle",
  "fh_osteoporosis", "alcohol", "smoking",
  "prev_hip_frac", "prev_vert_frac",
  "prev_wrist_frac", "prev_hum_frac", "osteo_meds_use"
)


## modelling

formula2 <- Surv(tstart, time, event) ~
  index_fracture_indicator * period * age_group * sex_on_index +
  ethnicity + bmi_on_index +
  corticosteroid_use + rheum_sle + fh_osteoporosis +
  alcohol + smoking + efi + hosp_admissions_5yrs +
  prev_hip_frac + prev_vert_frac + prev_wrist_frac +
  prev_hum_frac + osteo_meds_use


      df_split <- tte_fracture_dataset %>%
        filter(index_fracture_type == "hip") %>%
        select(
          patient_id, index_fracture_indicator,
          tte_fracture_time_to_study_exit,
          tte_fracture_hip,
          age_group, sex_on_index, ethnicity, bmi_on_index,
          corticosteroid_use, rheum_sle, fh_osteoporosis,
          alcohol, smoking, efi, hosp_admissions_5yrs,
          prev_hip_frac, prev_vert_frac, prev_wrist_frac,
          prev_hum_frac, osteo_meds_use
        ) %>%
        drop_na() %>%
        mutate(
          across(c(
            age_group, sex_on_index, ethnicity,
            corticosteroid_use, rheum_sle, fh_osteoporosis,
            alcohol, smoking, prev_hip_frac, prev_vert_frac,
            prev_wrist_frac, prev_hum_frac, osteo_meds_use,
            index_fracture_indicator
          ), factor),
          time = tte_fracture_time_to_study_exit,
          event = tte_fracture_hip
        ) %>%
        filter(time > 0)


      df_split <-    survSplit(
        Surv(time, event) ~ ., data = df_split,
        cut = 365, start = "tstart", episode = "period"
      ) %>%
        mutate(period = factor(period, labels = periods))

# raw model output

model2 <- coxph(formula2, data = df_split)

print(model2)

test_model_coefs <- tidy(model2, exponentiate = TRUE, conf.int = TRUE)

write.csv(test_model_coefs, "output/z_test_model_coefs.csv", row.names = FALSE)

# emmeans() model output

test_results <-  emmeans(
            model2,
            ~ index_fracture_indicator |
              period * age_group * sex_on_index,
            nuisance = nuisance
          ) %>%
            contrast("revpairwise") %>%
            summary(infer = TRUE, type = "response") %>%
            as_tibble() %>%
            transmute(
              model = "Fracture x period x age x sex",
              age_group = as.character(age_group),
              sex_on_index = as.character(sex_on_index),
              period = as.character(period),
              term = paste("Fracture vs control:", period),
              HR = ratio, lower95 = asymp.LCL,
              upper95 = asymp.UCL, p.value
            )

write.csv(
  test_results,
  "output/z_test_results.csv",
  row.names = FALSE
)