# creating a simple table summarising the format of each variable in the dummy dataset in R
# creates 'summary' CSV file as output  

library('tidyverse')
library('dplyr')

df_input <- read_csv(
  here::here("analysis", "dummy_dataset.csv")

)

glimpse <- function(df) {
  data.frame(
    col_name = colnames(df),
    col_index = 1:ncol(df),
    col_class = sapply(df, class),
    row.names = NULL
  )
}

summary <- glimpse(df_input)

# Aggregated only: event_type, max_episodes, counts of people. No patient_id.
write.csv(summary, "output/0_summary.csv", row.names=TRUE)