# this file does two jobs - it prepares the data for survival analysis
# and also generates a summary table of the time-to-event (tte) subsequent fracture analysis outcomes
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

tte_fracture_dataset <- as_tibble(arrow::read_feather("output/statistical_input.arrow"))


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
    mutate(record_count = 1L) %>% select(-patient_id) %>%
    tbl_summary(
      by = index_fracture_indicator,
      type = list(
        tte_fracture_time_to_study_exit ~ "continuous",
        record_count ~ "continuous",
        censoring_reason ~ "categorical"
      ),
      statistic = list(
        record_count ~ "{N_nonmiss}",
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

# also going to export the modified data, tte_fracture_dataset,
# which has been prepared for future survival analysis

saveRDS(tte_fracture_dataset, "output/4_tte_fracture_dataset.rds", compress=FALSE)



# and finally going to output info summarising the formatting of the prepared dataset too

glimpse <- function(df) {
  data.frame(
    col_name = colnames(df),
    col_index = 1:ncol(df),
    col_class = sapply(df, class),
    row.names = NULL
  )
}

summary_v4 <- glimpse(tte_fracture_dataset)

write.csv(summary_v4, "output/1_summary_v4.csv", row.names=TRUE)
