# 1. Load libraries and data, define modelling objects

library(tidyverse)
library(survival)

tte_death_dataset <- read_csv(
  here::here("analysis", "6_tte_death_dataset.csv")
)

fracture_types <- c("hip", "vertebral")
ages <- c("50-59", "60-69", "70-79", "80-89","90-99")
sexes <- c("0", "1")
periods <- c("0-6m", "6-12m", "1-5yr")

model_names <- c(
  "Fracture x period",
  "Fracture x period x age x sex"
)

timepoints <- tibble(
  timepoint = c("6 months", "1 year", "5 years"),
  time_days = c(182.625, 365.25, 1826.25)
)


# 2. Create placeholder results table

placeholder <- crossing(
  index_fracture_type = fracture_types,
  model = model_names
) %>%
  crossing(
    bind_rows(
      tibble(age_group = "Overall", sex_on_index = "Overall"),
      expand_grid(age_group = ages, sex_on_index = sexes)
    )
  ) %>%
  crossing(timepoints)


# 3. Define Cox model formulas

formula1 <- Surv(tstart, time, event) ~
  index_fracture_indicator * period +
  efi + age_group + sex_on_index +
  prev_hip_frac + prev_vert_frac +
  prev_wrist_frac + prev_hum_frac

formula2 <- Surv(tstart, time, event) ~
  index_fracture_indicator * period * age_group * sex_on_index +
  efi + prev_hip_frac + prev_vert_frac +
  prev_wrist_frac + prev_hum_frac


# 4. Define prediction groups

groups <- placeholder %>%
  distinct(age_group, sex_on_index, timepoint, time_days) %>%
  crossing(fracture_status = c(0, 1))


# 5. Fit models and calculate cumulative incidence

set.seed(1123)

B <- 25 # Change to 1000 for final analysis

results <- tibble()
all_model_stats <- tibble()
lrt_results <- tibble()


for (index_type in fracture_types) {

  # Select data for this fracture type
  df <- tte_death_dataset %>%
    filter(index_fracture_type == index_type) %>%
    select(
      patient_id, match_id,
      index_fracture_indicator, age_group, sex_on_index,
      efi, prev_hip_frac, prev_vert_frac,
      prev_wrist_frac, prev_hum_frac,
      time = all_of(paste0(
        "tte_", index_type, "_death_time_to_study_exit"
      )),
      event = all_of(paste0("tte_death_", index_type))
    ) %>%
    drop_na() %>%
    mutate(
      across(
        c(
          index_fracture_indicator, age_group, sex_on_index,
          prev_hip_frac, prev_vert_frac,
          prev_wrist_frac, prev_hum_frac
        ),
        factor
      )
    ) %>%
    filter(time > 0)


  # Count patients and events before splitting
  n_patients <- n_distinct(df$patient_id)
  n_events <- sum(df$event == 1)


  # Split follow-up into periods
  df_split <- survSplit(
    Surv(time, event) ~ .,
    data = df,
    cut = c(182.625, 365.25),
    start = "tstart",
    end = "time",
    episode = "period"
  ) %>%
    mutate(period = factor(period, labels = periods))


  # Fit original models
  model1 <- tryCatch(
    coxph(formula1, data = df_split, model = TRUE),
    error = function(e) NULL
  )

  model2 <- tryCatch(
    coxph(formula2, data = df_split, model = TRUE),
    error = function(e) NULL
  )


  # Likelihood ratio test
  p_value_x <- NA_real_

  if (!is.null(model1) && !is.null(model2)) {
    p_value_x <- tryCatch(
      anova(model1, model2, test = "Chisq")[2, "Pr(>|Chi|)"],
      error = function(e) NA_real_
    )
  }

  lrt_results <- bind_rows(
    lrt_results,
    tibble(
      index_fracture_type = index_type,
      lrt_p = p_value_x
    )
  )


  # Identify matched sets for bootstrap resampling
  ids <- unique(df$match_id)


  # Loop over model specifications
  for (m in 1:2) {

    model_name <- model_names[m]
    formula <- list(formula1, formula2)[[m]]
    model <- list(model1, model2)[[m]]


    # Store model-level statistics
    model_stats <- tibble(
      index_fracture_type = index_type,
      n_patients = n_patients,
      n_events = n_events,
      model_df = if (is.null(model)) NA_integer_
                 else sum(!is.na(coef(model))),
      model = model_name
    )

    all_model_stats <- bind_rows(
      all_model_stats, model_stats
    )


    # Initialise original and bootstrap estimates
    ci <- rep(NA_real_, nrow(groups))
    estimates <- matrix(NA_real_, nrow(groups), B)


    # Loop through original and bootstrap models
    for (b in 0:B) {

      if (b == 0) {

        fitted_model <- model
        fit_df <- df_split

      } else {

        # Resample entire matched sets
        sampled_ids <- ids[
          sample.int(length(ids), length(ids), replace = TRUE)
        ]

        boot_df <- map_dfr(
          sampled_ids,
          ~ filter(df, match_id == .x)
        )


        # Split bootstrap follow-up into periods
        boot_split <- survSplit(
          Surv(time, event) ~ .,
          data = boot_df,
          cut = c(182.625, 365.25),
          start = "tstart",
          end = "time",
          episode = "period"
        ) %>%
          mutate(
            period = factor(period, levels = 1:3, labels = periods)
          )


        # Fit bootstrap model
        fitted_model <- tryCatch(
          coxph(formula, data = boot_split, model = TRUE),
          error = function(e) NULL
        )

        fit_df <- boot_split
      }


      if (is.null(fitted_model)) next


      # Extract baseline cumulative hazard
      bh <- tryCatch(
        basehaz(fitted_model, centered = FALSE),
        error = function(e) NULL
      )

      if (is.null(bh)) next


      # Calculate baseline hazard increments
      bh$increment <- diff(c(0, bh$hazard))


      # Identify period for each increment
      bh$period <- cut(
        bh$time,
        breaks = c(0, 182.625, 365.25, Inf),
        labels = periods,
        include.lowest = TRUE
      )


      # Loop through prediction groups
      for (i in seq_len(nrow(groups))) {

        group <- groups[i, ]


        # Do not predict beyond available follow-up
        if (group$time_days > max(fit_df$time, na.rm = TRUE)) next


        # Standardise to original index-fracture population
        population <- df %>%
          filter(
            index_fracture_indicator == 1,
            group$age_group == "Overall" |
              age_group == group$age_group,
            group$sex_on_index == "Overall" |
              sex_on_index == group$sex_on_index
          )

        if (nrow(population) == 0) next


        # Initialise individual cumulative hazards
        H <- rep(0, nrow(population))


        # Calculate cumulative hazards across periods
        prediction <- tryCatch({

          for (p in periods) {

            # Set counterfactual fracture status and period
            newdata <- population %>%
              mutate(
                index_fracture_indicator = factor(
                  group$fracture_status,
                  levels = levels(df$index_fracture_indicator)
                ),
                period = factor(p, levels = periods)
              )


            # Calculate individual linear predictors
            lp <- predict(
              fitted_model,
              newdata = newdata,
              type = "lp",
              reference = "zero"
            )


            # Sum baseline hazard increments up to timepoint
            dH0 <- sum(
              bh$increment[
                bh$period == p &
                bh$time <= group$time_days
              ],
              na.rm = TRUE
            )


            # Accumulate individual cumulative hazards
            H <- H + exp(lp) * dH0
          }


          # Convert cumulative hazards to incidence
          mean(1 - exp(-H))

        }, error = function(e) NA_real_)


        # Store original or bootstrap estimate
        if (b == 0) {
          ci[i] <- prediction
        } else {
          estimates[i, b] <- prediction
        }
      }
    }


    # 6. Calculate bootstrap statistics

    result <- groups %>%
      mutate(
        ci = ci,

        ci_se = apply(
          estimates, 1, sd, na.rm = TRUE
        ),

        ci_lo95 = apply(estimates, 1, function(x) {
          if (all(is.na(x))) NA_real_
          else quantile(x, 0.025, na.rm = TRUE)
        }),

        ci_up95 = apply(estimates, 1, function(x) {
          if (all(is.na(x))) NA_real_
          else quantile(x, 0.975, na.rm = TRUE)
        }),

        model = model_name,
        index_fracture_type = index_type
      )


    # Append results
    results <- bind_rows(results, result)
  }
}


# 7. Convert fracture status into separate columns

results <- results %>%
  pivot_wider(
    names_from = fracture_status,
    values_from = c(ci, ci_lo95, ci_up95, ci_se),
    names_glue = "{.value}_{fracture_status}"
  )


# 8. Populate and reorder final results table

final_results <- placeholder %>%
  left_join(
    results,
    by = c(
      "index_fracture_type", "model",
      "age_group", "sex_on_index",
      "timepoint", "time_days"
    )
  ) %>%
  arrange(
    factor(index_fracture_type, levels = fracture_types),
    model, age_group, sex_on_index, time_days
  ) %>%
  select(
    index_fracture_type, model, age_group, sex_on_index,
    timepoint,
    ci_no_fracture_0 = ci_0,
    ci_lo95_0, ci_up95_0, ci_se_0,
    ci_fracture_1 = ci_1,
    ci_lo95_1, ci_up95_1, ci_se_1
  )


# Append likelihood ratio test p-values
final_results <- final_results %>%
  left_join(lrt_results, by = "index_fracture_type")


# 9. Export results

# Main results
write.csv(
  final_results,
  "output/6a_all_death_cox_results.csv",
  row.names = FALSE
)


# Model-level statistics
write.csv(
  all_model_stats,
  "output/6a_all_death_cox_model_stats.csv",
  row.names = FALSE
)