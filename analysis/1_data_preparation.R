# file is going to format 

# load in libraries that might be useful and the data

library('tidyverse')
library('dplyr')

dummy_dataset <- read_csv(
  here::here("analysis", "dummy_dataset.csv")
)

# going to change all the date variables from character to date

char_vars <- c("dob","index_date", "subsequent_death", "subsequent_care_home_admission",
"subsequent_registration_end", "subsequent_hip_frac_date", "subsequent_vert_frac_date",
"subsequent_wrist_frac_date", "subsequent_hum_frac_date", "study_end")

for (var in char_vars) {
  dummy_dataset[[var]] <- as.Date(dummy_dataset[[var]], format = "%d/%m/%Y")
}



# now going to bring forward by a month from the event dates only of people who had a fracture
# this is to create an association between fracture and higher hazard in the synthetic data

outcome_vars <- c("subsequent_death", "subsequent_care_home_admission",
"subsequent_registration_end", "subsequent_hip_frac_date", "subsequent_vert_frac_date",
"subsequent_wrist_frac_date", "subsequent_hum_frac_date")

for (var in outcome_vars) {

dummy_dataset[[var]] <- as.Date(ifelse(
  dummy_dataset$index_fracture_indicator == 1 & (dummy_dataset[[var]] - 45) >= dummy_dataset$index_date,
  dummy_dataset[[var]] - 30,
  dummy_dataset[[var]]
))

}

# going to create a categorical variable for age in line with the planned stratification
# one big category 18-50, then 10 year chunks from 50 to 100

#to edit and tidy up

# Calculate age at study date
df$age <- as.integer(
  format(df$study_date, "%Y")
) - as.integer(
  format(df$dob, "%Y")
)

# Correct age if birthday had not yet occurred that year
birthday_this_year <- as.Date(
  paste0(format(df$study_date, "%Y"), "-", format(df$dob, "%m-%d"))
)

df$age <- df$age - (df$study_date < birthday_this_year)

# Create age-group factor
df$age_group <- cut(
  df$age,
  breaks = c(18, 50, 60, 70, 80, 90, 100),
  right = FALSE,
  labels = c(
    "18-49",
    "50-59",
    "60-69",
    "70-79",
    "80-89",
    "90-99"
  )
)




# exporting dataset

dummy_dataset_v2 <- dummy_dataset

# Aggregated only: event_type, max_episodes, counts of people. No patient_id.
write.csv(dummy_dataset_v2, "output/dummy_dataset_v2.csv", row.names=TRUE)
