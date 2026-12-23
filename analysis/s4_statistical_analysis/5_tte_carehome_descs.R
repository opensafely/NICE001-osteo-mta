library(lubridate)
# this file does two jobs - it prepares the data for survival analysis
# and also generates a summary table of the time-to-event (tte) of care home admission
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

tte_carehome_dataset <- as_tibble(arrow::read_feather("output/statistical_input.arrow"))
# Incident admission requires community residence on the index date.
# Validate within site because match IDs can recur across fracture sites.
source("analysis/s4_statistical_analysis/0_column_descs.R")
care_sets <- lapply(c("hip","vertebral"), function(site) {
  x <- tte_carehome_dataset[tte_carehome_dataset$index_fracture_type == site, ]
  if (!all(x$care_home_on_index %in% 0:1)) stop("Unknown baseline care home status")
  before <- map_sets(x)
  keep <- x$care_home_on_index == 0
  z <- x[keep, ]
  after <- map_sets(z)
  audit <- data.frame(site=site, cases_in=length(before$a), controls_in=length(before$b),
    cases_excluded=sum(!keep[before$a]), controls_excluded=sum(!keep[before$b]),
    cases_out=length(after$a), controls_out=length(after$b))
  stopifnot(audit$cases_in == audit$cases_out + audit$cases_excluded,
            audit$controls_in == audit$controls_out + audit$controls_excluded)
  list(data=z, audit=audit)
})
tte_carehome_dataset <- bind_rows(lapply(care_sets, "[[", "data"))
write.csv(bind_rows(lapply(care_sets, "[[", "audit")),
          "output/5_eligibility_audit.csv", row.names=FALSE)
rm(care_sets)



# going to generate time to event variables for care home admission

# one for index fracture of hip, one for index fracture of vertebral.
# note that in each analysis a subsequent instance of the other fracture type (but not a repeat of index type)
# triggers censoring, necessititating differetnt time to events and indicator variables for each index type

# because the objective for the care home analysis is to estimate only the 1-year cumulative incidence
# of admissions, will need to match this in the follow up data and specification of events and censoring
# the study end date is going to reset to the minimum of actual study end date and 12 months after index date for each
# patient which will effect the change desired

tte_carehome_dataset <- tte_carehome_dataset %>%
  mutate(study_end = pmin(study_end, index_date %m+% months(12)))

# now specify the follow up variables

tte_carehome_dataset <- tte_carehome_dataset %>%
  mutate(tte_hip_carehome_end_date = pmin(subsequent_vert_frac_date, subsequent_care_home_admission, study_end,
  subsequent_death, subsequent_registration_end, na.rm = TRUE))

tte_carehome_dataset <- tte_carehome_dataset %>%
  mutate(tte_hip_carehome_time_to_study_exit = as.numeric(tte_hip_carehome_end_date - index_date))


tte_carehome_dataset <- tte_carehome_dataset %>%
  mutate(tte_vertebral_carehome_end_date = pmin(subsequent_hip_frac_date, subsequent_care_home_admission, study_end,
  subsequent_death, subsequent_registration_end, na.rm = TRUE))

tte_carehome_dataset <- tte_carehome_dataset %>%
  mutate(tte_vertebral_carehome_time_to_study_exit = as.numeric(tte_vertebral_carehome_end_date - index_date))


# indicator variables for censoring in the survival analysis

tte_carehome_dataset <- tte_carehome_dataset %>%
  mutate(tte_carehome_hip = if_else(!is.na(tte_hip_carehome_end_date) & !is.na(subsequent_care_home_admission) & tte_hip_carehome_end_date == subsequent_care_home_admission, 1, 0))

tte_carehome_dataset <- tte_carehome_dataset %>%
  mutate(tte_carehome_vertebral = if_else(!is.na(tte_vertebral_carehome_end_date) & !is.na(subsequent_care_home_admission) & tte_vertebral_carehome_end_date == subsequent_care_home_admission, 1, 0))



#  simple variable with text descriptive of why each patient censored, note it needs to be done twice for different index fractures
#  as different censoring conditions and times

tte_carehome_dataset <- tte_carehome_dataset %>%
  mutate(censoring_reason = case_when(
    index_fracture_type == "hip" & is.na(tte_hip_carehome_end_date) ~ NA_character_,
    index_fracture_type == "hip" & tte_hip_carehome_end_date == subsequent_death ~ "Death",
    index_fracture_type == "hip" & tte_hip_carehome_end_date == subsequent_vert_frac_date ~ "Vertebral fracture",
    index_fracture_type == "hip" & tte_hip_carehome_end_date == subsequent_care_home_admission ~ "Care home admission",
    index_fracture_type == "hip" & tte_hip_carehome_end_date == subsequent_registration_end ~ "GP registration end",
    index_fracture_type == "hip" & tte_hip_carehome_end_date == study_end ~ "Study end",
    index_fracture_type == "vertebral" & is.na(tte_vertebral_carehome_end_date) ~ NA_character_,
    index_fracture_type == "vertebral" & tte_vertebral_carehome_end_date == subsequent_death ~ "Death",
    index_fracture_type == "vertebral" & tte_vertebral_carehome_end_date == subsequent_hip_frac_date ~ "Hip fracture",
    index_fracture_type == "vertebral" & tte_vertebral_carehome_end_date == subsequent_care_home_admission ~ "Care home admission",
    index_fracture_type == "vertebral" & tte_vertebral_carehome_end_date == subsequent_registration_end ~ "GP registration end",
    index_fracture_type == "vertebral" & tte_vertebral_carehome_end_date == study_end ~ "Study end",
    TRUE ~ NA_character_
  ))


# going to create a table with the total count of patients at risk,
# their mean time to event, and their distribution of reasons for censoring

# once for hip, once for vertebral, then append one to the other

# hip

hip <- tte_carehome_dataset %>%
    filter(index_fracture_type == "hip") %>%
    select(
      patient_id,
      index_fracture_indicator,
      time_to_study_exit = tte_hip_carehome_time_to_study_exit,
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

vertebral <- tte_carehome_dataset %>%
    filter(index_fracture_type == "vertebral") %>%
    select(
      patient_id,
      index_fracture_indicator,
      time_to_study_exit = tte_vertebral_carehome_time_to_study_exit,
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
write.csv(descriptives, "output/5_tte_descriptives.csv",
          row.names = FALSE)

# also going to export the modified data, tte_fracture_dataset,
# which has been prepared for future survival analysis

saveRDS(tte_carehome_dataset, "output/5_tte_carehome_dataset.rds", compress=FALSE)
