# this file does two jobs - it prepares the data for survival analysis
# and also generates a summary table of the time-to-event (tte) for death
# including mean time to censoring, distribution of censoring reason, etc - this is then exported and forms
# part of the analysis outputs

# the modified dataset is then also exported, this is picked up in the subsequent modelling file


# load in libraries that might be useful and the data

library(ggplot2)
library('tidyverse')
library(knitr)
library(survival)
library(gtsummary)
library(broom)
library(emmeans)

tte_death_dataset <- as_tibble(arrow::read_feather("output/statistical_input.arrow"))


# going to generate time to event variables for outcome of death

# one for index fracture of hip, one for index fracture of vertebral.
# note that in each analysis a subsequent instance of the other fracture type (but not a repeat of index type)
# triggers censoring, necessititating differetnt time to events and indicator variables for each index type

# now specify the follow up variables

tte_death_dataset <- tte_death_dataset %>%
  mutate(tte_hip_death_end_date = pmin(subsequent_vert_frac_date, study_end,
  subsequent_death, subsequent_registration_end, na.rm = TRUE))

tte_death_dataset <- tte_death_dataset %>%
  mutate(tte_hip_death_time_to_study_exit = as.numeric(tte_hip_death_end_date - index_date))


tte_death_dataset <- tte_death_dataset %>%
  mutate(tte_vertebral_death_end_date = pmin(subsequent_hip_frac_date, study_end,
  subsequent_death, subsequent_registration_end, na.rm = TRUE))

tte_death_dataset <- tte_death_dataset %>%
  mutate(tte_vertebral_death_time_to_study_exit = as.numeric(tte_vertebral_death_end_date - index_date))


# indicator variables for censoring in the survival analysis

tte_death_dataset <- tte_death_dataset %>%
  mutate(tte_death_hip = if_else(!is.na(tte_hip_death_end_date) & !is.na(subsequent_death) & tte_hip_death_end_date == subsequent_death, 1, 0))

tte_death_dataset <- tte_death_dataset %>%
  mutate(tte_death_vertebral = if_else(!is.na(tte_vertebral_death_end_date) & !is.na(subsequent_death) & tte_vertebral_death_end_date == subsequent_death, 1, 0))



#  simple variable with text descriptive of why each patient censored, note it needs to be done twice for different index fractures
#  as different censoring conditions and times

tte_death_dataset <- tte_death_dataset %>%
  mutate(censoring_reason = case_when(
    index_fracture_type == "hip" & is.na(tte_hip_death_end_date) ~ NA_character_,
    index_fracture_type == "hip" & tte_hip_death_end_date == subsequent_death ~ "Death",
    index_fracture_type == "hip" & tte_hip_death_end_date == subsequent_vert_frac_date ~ "Vertebral fracture",
    index_fracture_type == "hip" & tte_hip_death_end_date == subsequent_registration_end ~ "GP registration end",
    index_fracture_type == "hip" & tte_hip_death_end_date == study_end ~ "Study end",
    index_fracture_type == "vertebral" & is.na(tte_vertebral_death_end_date) ~ NA_character_,
    index_fracture_type == "vertebral" & tte_vertebral_death_end_date == subsequent_death ~ "Death",
    index_fracture_type == "vertebral" & tte_vertebral_death_end_date == subsequent_hip_frac_date ~ "Hip fracture",
    index_fracture_type == "vertebral" & tte_vertebral_death_end_date == subsequent_registration_end ~ "GP registration end",
    index_fracture_type == "vertebral" & tte_vertebral_death_end_date == study_end ~ "Study end",
    TRUE ~ NA_character_
  ))



# going to create a table with the total count of patients at risk,
# their mean time to event, and their distribution of reasons for censoring

# once for hip, once for vertebral, then append one to the other

# hip

hip <- tte_death_dataset %>%
    filter(index_fracture_type == "hip") %>%
    select(
      patient_id,
      index_fracture_indicator,
      time_to_study_exit = tte_hip_death_time_to_study_exit,
      censoring_reason) %>%
    mutate(record_count = 1L) %>% select(-patient_id) %>%
    tbl_summary(
      by = index_fracture_indicator,
      type = list(
        time_to_study_exit ~ "continuous",
        record_count ~ "continuous",
        censoring_reason ~ "categorical"
      ),
      statistic = list(
        record_count ~ "{N_nonmiss}",
        time_to_study_exit ~ "[{min}, {max}], {mean} ({sd})",
        censoring_reason ~ "{n} ({p}%)"
      )
    )

# vertebral

vertebral <- tte_death_dataset %>%
    filter(index_fracture_type == "vertebral") %>%
    select(
      patient_id,
      index_fracture_indicator,
      time_to_study_exit = tte_vertebral_death_time_to_study_exit,
      censoring_reason) %>%
    mutate(record_count = 1L) %>% select(-patient_id) %>%
    tbl_summary(
      by = index_fracture_indicator,
      type = list(
        time_to_study_exit ~ "continuous",
        record_count ~ "continuous",
        censoring_reason ~ "categorical"
      ),
      statistic = list(
        record_count ~ "{N_nonmiss}",
        time_to_study_exit ~ "[{min}, {max}], {mean} ({sd})",
        censoring_reason ~ "{n} ({p}%)"
      )
    )

# combining them all together

merged <- tbl_merge(
  tbls = list(hip, vertebral),
  tab_spanner = c("Hip", "Vertebral")
)

descriptives <- merged %>% as_tibble()

names(descriptives) <- c(
  "Characteristic",
  "Hip: No fracture", "Hip: Fracture",
  "Vertebral: No fracture", "Vertebral: Fracture"
)

# Export
write.csv(descriptives, "output/6_tte_descriptives.csv",
          row.names = FALSE)

# also going to export the modified data, tte_fracture_dataset,
# which has been prepared for future survival analysis

saveRDS(tte_death_dataset, "output/6_tte_death_dataset.rds", compress=FALSE)
