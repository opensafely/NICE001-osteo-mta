# Libraries and data

library(tidyverse)
library(survival)

tte_carehome_dataset <- read_csv(
  here::here("analysis", "5_tte_carehome_dataset.csv")
)

fracture_types <- c("hip", "vertebral")
ages <- c("50-64", "65-99")
sexes <- c("0", "1")


# Placeholder results

groups <- bind_rows(
  tibble(age_group = "Overall", sex_on_index = "Overall"),
  expand_grid(age_group = ages, sex_on_index = sexes)
) %>%
  crossing(fracture_status = c("0", "1"))

placeholder <- expand_grid(
  model = c("Fracture", "Fracture x age x sex"),
  groups
) %>%
  mutate(
    ci = 9999, ci_lo95 = 9999,
    ci_up95 = 9999, ci_se = 9999
  )


# Model formulas

formula1 <- Surv(time, event) ~
  index_fracture_indicator + efi + age_group + sex_on_index
  prev_hip_frac + prev_vert_frac +
  prev_wrist_frac + prev_hum_frac

formula2 <- Surv(time, event) ~
  index_fracture_indicator * age_group * sex_on_index +
  efi + prev_hip_frac + prev_vert_frac +
  prev_wrist_frac + prev_hum_frac

