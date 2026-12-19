# 1. Load libraries and data

library(tidyverse)
library(survival)

tte_death_dataset <- read_csv(
  here::here("analysis", "6_tte_death_dataset.csv")
)

fracture_types <- c("hip", "vertebral")
ages <- c("50-59", "60-69", "70-79", "80-89","90-99")
sexes <- c("0", "1")

timepoints <- tibble(
  timepoint = c("6 months", "1 year", "5 years"),
  time_days = c(182.625, 365.25, 1826.25)
)


# 2. Define groups for analysis

groups <- bind_rows(
  tibble(age_group = "Overall", sex_on_index = "Overall"),
  expand_grid(age_group = ages, sex_on_index = sexes)
) %>%
  crossing(
    index_fracture_indicator = c(0, 1),
    timepoints
  )

results <- tibble()
all_patient_stats <- tibble()


# 3. Calculate crude cumulative incidence for each fracture type and group

for (index_type in fracture_types) {

  # Select fracture cohort and corresponding death outcome
  df <- tte_death_dataset %>%
    filter(index_fracture_type == index_type) %>%
    rename(
      time = all_of(paste0(
        "tte_", index_type, "_death_time_to_study_exit"
      )),
      event = all_of(paste0("tte_death_", index_type))
    )

  for (i in seq_len(nrow(groups))) {

    g <- groups[i, ]

    # Select fracture status and age/sex group
    d <- df %>%
      filter(index_fracture_indicator == g$index_fracture_indicator)

    if (g$age_group != "Overall") {
      d <- d %>%
        filter(
          age_group == g$age_group,
          sex_on_index == g$sex_on_index
        )
    }

    # Record patient and event counts once per group
    if (g$timepoint == "6 months") {
      all_patient_stats <- bind_rows(
        all_patient_stats,
        tibble(
          index_fracture_type = index_type,
          age_group = g$age_group,
          sex_on_index = g$sex_on_index,
          fracture_status = g$index_fracture_indicator,
          n_patients = nrow(d),
          n_events = sum(d$event == 1, na.rm = TRUE)
        )
      )
    }

    # Return missing estimates for empty groups
    if (nrow(d) == 0) next

    # Fit Kaplan-Meier curve and extract survival estimates
    fit <- survfit(Surv(time, event) ~ 1, data = d)

    s <- summary(
      fit,
      times = g$time_days,
      extend = FALSE
    )

    if (length(s$surv) == 0) next

    # Convert survival to cumulative incidence
    results <- bind_rows(
      results,
      tibble(
        index_fracture_type = index_type,
        age_group = g$age_group,
        sex_on_index = g$sex_on_index,
        fracture_status = g$index_fracture_indicator,
        timepoint = g$timepoint,
        ci = 1 - s$surv,
        ci_lo95 = 1 - s$upper,
        ci_up95 = 1 - s$lower,
        ci_se = s$std.err * s$surv
      )
    )
  }
}


# 4. Arrange fracture and control estimates into separate columns

results <- results %>%
  pivot_wider(
    names_from = fracture_status,
    values_from = c(ci, ci_lo95, ci_up95, ci_se),
    names_glue = "{.value}_{fracture_status}"
  )


# 5. Create final results table, retaining missing groups

placeholder <- crossing(
  index_fracture_type = fracture_types,
  groups %>%
    distinct(age_group, sex_on_index, timepoint)
)

final_results <- placeholder %>%
  left_join(
    results,
    by = c(
      "index_fracture_type", "age_group",
      "sex_on_index", "timepoint"
    )
  ) %>%
    arrange(
    factor(index_fracture_type, levels = fracture_types),
    age_group,
    sex_on_index,
    factor(timepoint, levels = c("6 months", "1 year", "5 years"))
  ) %>%
  select(
    index_fracture_type, age_group, sex_on_index,
    timepoint,
    ci_no_fracture_0 = ci_0,
    ci_lo95_0, ci_up95_0, ci_se_0,
    ci_fracture_1 = ci_1,
    ci_lo95_1, ci_up95_1, ci_se_1
  )


# 6. Export cumulative incidence and patient statistics

write.csv(
  final_results,
  "output/7_all_death_km_results.csv",
  row.names = FALSE
)

write.csv(
  all_patient_stats,
  "output/7_all_death_km_patient_stats.csv",
  row.names = FALSE
)