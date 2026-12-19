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


# now going to bring forward by 6 months the event dates only of people who had a fracture
# this is to create an association between fracture and higher hazard in the synthetic data
# note the condition this will only be allowed if doesn't bring the subsequent event before the index date

outcome_vars <- c("subsequent_death", "subsequent_care_home_admission",
"subsequent_registration_end", "subsequent_hip_frac_date", "subsequent_vert_frac_date",
"subsequent_wrist_frac_date", "subsequent_hum_frac_date")

for (var in outcome_vars) {

dummy_dataset[[var]] <- as.Date(ifelse(
  dummy_dataset$index_fracture_indicator == 1 & (dummy_dataset[[var]] - 200) >= dummy_dataset$index_date,
  dummy_dataset[[var]] - 180,
  dummy_dataset[[var]]
))

}

# create age variable ahead of categorising patients in age groups
# also going to add 33 years to the age of everyone aged 18-49, 
# to make them 51-84 and match real data which will be ages 50-99

dummy_dataset$age <- as.numeric(dummy_dataset$index_date - dummy_dataset$dob)/365.25

dummy_dataset$age[dummy_dataset$age < 50] <- dummy_dataset$age[dummy_dataset$age < 50] + 35

# going to create a categorical variable for age in line with the planned stratification
# now 50-64 and 65-99 for fracture, 10 year bands for the others

# Create age-group factor
dummy_dataset$age_group <- cut(
  dummy_dataset$age,
  breaks = c(50, 60, 70, 80, 90, 100),
  right = FALSE,
  labels = c(
    "50-59",
    "60-69", 
    "70-79",
    "80-89",  
    "99-99"    
  )
)

# Create age-group factor (2 category)
dummy_dataset$age_group2 <- cut(
  dummy_dataset$age,
  breaks = c(50, 65, 100),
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


# little check to remove matches with cases outside the defined age ranges

dummy_dataset <- dummy_dataset %>%
  group_by(match_id) %>%
  filter(!any(index_fracture_indicator == 1 & (age < 50 | age > 99), na.rm = TRUE)) %>%
  ungroup()

# export

summary_v2 <- glimpse(dummy_dataset)

write.csv(summary_v2, "output/1_summary_v2.csv", row.names=TRUE)


# exporting modified dataset itself as well

dummy_dataset_v2 <- dummy_dataset

write.csv(dummy_dataset_v2, "analysis/dummy_dataset_v2.csv", row.names=TRUE)
