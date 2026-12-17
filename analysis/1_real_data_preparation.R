# file is going to format the raw dummy data file, and also manipulate the outcome event dates and patient ages
# before analysis is run to match what we'll expect in the real data

# load in libraries that might be useful and the data

library('tidyverse')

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



# going to create a categorical variable for age in line with the planned stratification
# now 50-64 and 65-99 - note actual range will be set wider to catch matches +-3 years
# within the age of a case aged 50-99

# Create age-group factor
dummy_dataset$age_group <- cut(
  dummy_dataset$age,
  breaks = c(45, 65, 105),
  right = FALSE,
  labels = c(
    "50-64",
    "65-99"
  )
)

# going to make and output a new table describing the data frame following the changes

glimpse <- function(df) {
  data.frame(
    col_name = colnames(df),
    col_index = 1:ncol(df),
    col_class = sapply(df, class),
    row.names = NULL
  )
}

summary_v2 <- glimpse(dummy_dataset)

write.csv(summary_v2, "output/1_summary_v2.csv", row.names=TRUE)


# exporting modified dataset itself as well

dummy_dataset_v2 <- dummy_dataset

write.csv(dummy_dataset_v2, "analysis/dummy_dataset_v2.csv", row.names=TRUE)
