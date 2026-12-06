# series of checks on the consistency of the data before descriptive and statistical analysis proceeds

# load in libraries that might be useful and the data

library(ggplot2)
library('tidyverse')
library(knitr)

dummy_dataset_v2 <- read_csv(
  here::here("analysis", "dummy_dataset_v2.csv")
)



# for each variable in dataset, going to make a table to summarise its values (simple range for numeric and date,
#  tabs and counts for factors and strings, and a last column showing percentage of missing or empty values)

variable_inspection <- imap_dfr(dummy_dataset_v2, function(x, nm) {
  
  missing_n <- sum(is.na(x))
  missing_pct <- round(mean(is.na(x)) * 100, 1)
  
  if (inherits(x, "Date")) {
    
    tibble(
      variable = nm,
      summary = paste("Range:", min(x, na.rm = TRUE),
                      "to", max(x, na.rm = TRUE)),
      missing_n = missing_n,
      missing_pct = missing_pct
    )
    
  } else if (is.factor(x) || is.character(x)) {
    
    tibble(value = x) %>%
      filter(!is.na(value)) %>%
      count(value, .drop = FALSE) %>%
      transmute(
        variable = nm,
        summary = paste(value, ":", n),
        missing_n = missing_n,
        missing_pct = missing_pct
      )
    
  } else if (is.numeric(x)) {
    
    tibble(
      variable = nm,
      summary = paste("Range:", min(x, na.rm = TRUE),
                      "to", max(x, na.rm = TRUE)),
      missing_n = missing_n,
      missing_pct = missing_pct
    )
  }
})

write.csv(variable_inspection, "output/2_variable_inspection.csv", row.names=TRUE)




# check no one has a fracture of the same type as index within 6 months following index
# produce table 

fracture_check_hip <- dummy_dataset_v2 %>% filter(index_fracture_type == "hip") %>%
  summarise(
    count = sum(
      abs(time_length(interval(index_date, subsequent_hip_frac_date), "month")) < 6,
      na.rm = TRUE)
    ) %>%
  mutate(description = "Number of patients with repeat hip fracture within 6 months") %>%
  select(description, count)

fracture_check_wrist <- dummy_dataset_v2 %>% filter(index_fracture_type == "wrist") %>%
  summarise(
    count = sum(
      abs(time_length(interval(index_date, subsequent_wrist_frac_date), "month")) < 6,
      na.rm = TRUE)
    ) %>%
  mutate(description = "Number of patients with repeat wrist fracture within 6 months") %>%
  select(description, count)

fracture_check_humerus <- dummy_dataset_v2 %>% filter(index_fracture_type == "humerus") %>%
  summarise(
    count = sum(
      abs(time_length(interval(index_date, subsequent_hum_frac_date), "month")) < 6,
      na.rm = TRUE)
    ) %>%
  mutate(description = "Number of patients with repeat humerus fracture within 6 months") %>%
  select(description, count)

fracture_check_vertebral <- dummy_dataset_v2 %>% filter(index_fracture_type == "vertebral") %>%
  summarise(
    count = sum(
      abs(time_length(interval(index_date, subsequent_vert_frac_date), "month")) < 6,
      na.rm = TRUE)
    ) %>%
  mutate(description = "Number of patients with repeat vertebral fracture within 6 months") %>%
  select(description, count)

combined_6_mos_checks <- bind_rows(fracture_check_hip, fracture_check_wrist, 
fracture_check_vertebral, fracture_check_humerus)



# tabulate number of people with subsequent care home admission by whether their GP 
# registration ended before study end or not

care_home_by_registration_end <- dummy_dataset_v2 %>%
  filter(!is.na(subsequent_care_home_admission)) %>%
  mutate(
    description = case_when(
      subsequent_registration_end < study_end ~ "Count admitted to care home and deregistered with initial GP before study end",
      is.na(subsequent_registration_end) |
        subsequent_registration_end >= study_end ~ "Count admitted to care home and still registered with initial GP by study end"
    )
  ) %>%
  count(description, name = "count")

print(care_home_by_registration_end)



# check records with the same match ID have the same sex_on_index, same care_home_on_index, same gp_id as much,
# and their age is all within three years of each other (can do as max minus min should be <= 3 years)

check_matching_criteria_met <- dummy_dataset_v2 %>%
  group_by(match_id) %>%
  summarise(
    count_different_sex_within_match = n_distinct(sex_on_index) == 1,
    count_different_care_home_within_match = n_distinct(care_home_on_index) == 1,
    count_different_gp_within_match = n_distinct(gp_id) == 1,
    count_age_not_within_3y_within_match = all(!is.na(age)) &&
      max(age) - min(age) <= 3,
    .groups = "drop"
  ) %>%
  summarise(across(-match_id, ~sum(!.x))) %>%
  pivot_longer(
    everything(),
    names_to = "description",
    values_to = "count"
  )

print(check_matching_criteria_met)



# check no subsequent fractures or care home admissions occur after the patients' date of death or study end

events_at_invalid_times <- dummy_dataset_v2 %>%
  rowwise() %>%
  mutate(
    last_event = max(c(
      subsequent_care_home_admission,
      subsequent_hip_frac_date,
      subsequent_vert_frac_date,
      subsequent_wrist_frac_date,
      subsequent_hum_frac_date
    ), na.rm = TRUE),
    
    followup_end = min(c(
      study_end,
      subsequent_death
    ), na.rm = TRUE)
  ) %>%
  ungroup() %>%
  summarise(
    description = "Patients with care home admission or subsequent fracture event after death/study end",
    count = sum(last_event > followup_end, na.rm = TRUE)
  )

print(events_at_invalid_times)



# Append checks tables together

data_quality_checks <- bind_rows(combined_6_mos_checks, care_home_by_registration_end, 
check_matching_criteria_met, events_at_invalid_times)

write.csv(data_quality_checks, "output/2_data_quality_checks.csv", row.names=TRUE)
