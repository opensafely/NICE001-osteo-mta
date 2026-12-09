# generate summary statistics for selected analysis variables for checking, stratifed by index fracture type
# and whether patient has index fracture or is a match. 
# This table does not generate summaries for the variable for analysis outcomes - those are summarised later 

# load in potentially useful libraries and the data

library(ggplot2)
library('tidyverse')
library(knitr)
library(gtsummary)
library(gt)

dummy_dataset_v2 <- read_csv(
  here::here("analysis", "dummy_dataset_v2.csv")
)

# 1. Define fracture types
fracture_types <- c("hip", "wrist", "vertebral", "humerus")

# using tbl_summary after filtering by fracture type to generate summary stats for selected variables, 
# stratifying by whether patient is a fracture or control

for (fracture in fracture_types) {

assign(fracture, dummy_dataset_v2 %>%
    filter(index_fracture_type == fracture) %>%
    select(
      index_fracture_indicator,
      age, sex_on_index, ethnicity, bmi_on_index,
      care_home_on_index, corticosteroid_use,
      rheum_sle, fh_osteoporosis, alcohol,
      smoking, efi, hosp_admissions_5yrs) %>%
    tbl_summary(
      by = index_fracture_indicator,
      type = list(
        c(age, bmi_on_index, efi, hosp_admissions_5yrs) ~ "continuous",
        c(ethnicity, smoking, alcohol) ~ "categorical",
        c(sex_on_index, care_home_on_index, corticosteroid_use,
          rheum_sle, fh_osteoporosis) ~ "dichotomous"
      ),
      value = all_dichotomous() ~ 1,
      statistic = list(
        all_continuous() ~ "{mean} ({sd})",
        all_categorical() ~ "{n} ({p}%)",
        all_dichotomous() ~ "{p}%"
      ),
      digits = all_categorical() ~ 1,
      missing_stat = "{N_miss} ({p_miss}%)"      
    ) %>%
    add_n(statistic = "{N_nonmiss}") %>%
    bold_labels() 
)
}
# combining them all together

merged <- tbl_merge(
  tbls = list(hip, wrist, humerus, vertebral),
  tab_spanner = c("Hip", "Wrist", "Humerus", "Vertebral")
)

# tidying up, assigning informative column names
descriptives <- merged %>% as_tibble()

names(descriptives) <- c(
  "Characteristic",
  "Hip: N nonmissing", "Hip: No fracture", "Hip: Fracture",
  "Wrist: N nonmissing", "Wrist: No fracture", "Wrist: Fracture",
  "Humerus: N nonmissing", "Humerus: No fracture", "Humerus: Fracture",
  "Vertebral: N nonmissing", "Vertebral: No fracture", "Vertebral: Fracture"
)

# Export
write.csv(descriptives, "output/3_descriptive_results.csv",
          row.names = FALSE)
