

# load in libraries that might be useful and the data

library(ggplot2)
library('tidyverse')
library(knitr)

tte_fracture_dataset <- read_csv(
  here::here("analysis", "dummy_dataset_v2.csv")
)

# Start looking at subsequent fracture outcome

# going to generate the necessary time to event variables for each of the post fracture outcomes

tte_fracture_dataset <- tte_fracture_dataset %>%
  mutate(tte_hip_end_date = pmin(subsequent_hip_frac_date, subsequent_vert_frac_date,
  subsequent_wrist_frac_date, subsequent_hum_frac_date, study_end, 
  subsequent_death, subsequent_registration_end)

tte_hip_time
tte_hip_event



outcome_vars <- c("subsequent_death", "subsequent_care_home_admission",
"subsequent_registration_end", "subsequent_hip_frac_date", "subsequent_vert_frac_date",
"subsequent_wrist_frac_date", "subsequent_hum_frac_date")

for (var in outcome_vars) {

dummy_dataset[[var]] <- as.Date(ifelse(
  dummy_dataset$index_fracture_indicator == 1 & (dummy_dataset[[var]] - 50) >= dummy_dataset$index_date,
  dummy_dataset[[var]] - 45,
  dummy_dataset[[var]]
))

}
