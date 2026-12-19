# 1. Load libraries and data, define lists of objects to use in modelling

library(tidyverse)
library(survival)

tte_carehome_dataset <- read_csv(
  here::here("analysis", "5_tte_carehome_dataset.csv")
)

fracture_types <- c("hip", "vertebral")
ages <- c("50-59", "60-69", "70-79", "80-89","90-99")
sexes <- c("0", "1")


# 2. Create placeholder results table

placeholder <- crossing(
  index_fracture_type = fracture_types,
  model = c("Fracture", "Fracture x age x sex")
) %>%
  crossing(
    bind_rows(
      tibble(age_group = "Overall", sex_on_index = "Overall"),
      expand_grid(age_group = ages, sex_on_index = sexes)
    )
  )


# 3. Define Cox model formulas

formula1 <- Surv(time, event) ~
  index_fracture_indicator + efi + age_group + sex_on_index +
  prev_hip_frac + prev_vert_frac +
  prev_wrist_frac + prev_hum_frac

formula2 <- Surv(time, event) ~
  index_fracture_indicator * age_group * sex_on_index +
  efi + prev_hip_frac + prev_vert_frac +
  prev_wrist_frac + prev_hum_frac


# 4. Define prediction groups

groups <- placeholder %>%
  distinct(age_group, sex_on_index) %>%
  crossing(fracture_status = c(0, 1))


# 5. Fit models and calculate cumulative incidence

set.seed(1123)

# generate empty tibble which will store model-level statistics output alongside the main results
all_model_stats <- tibble()

B <- 25  # number of boostraps, change to 1000 for final analysis
results <- tibble()

# Store likelihood ratio test p-values
lrt_results <- tibble()

for (index_type in fracture_types) {

  # Select index fracture type and corresponding outcome
  df <- tte_carehome_dataset %>%
    filter(index_fracture_type == index_type) %>%
    rename(
      time = all_of(paste0(
        "tte_", index_type, "_carehome_time_to_study_exit"
      )),
      event = all_of(paste0("tte_carehome_", index_type))
    )

# Compare Cox models using likelihood ratio test ahead of boostrap estimation, store for export
model1 <- coxph(formula1, data = df)
model2 <- coxph(formula2, data = df)
lrt <- anova(model1, model2, test = "Chisq")
lrt_results <- bind_rows(
  lrt_results,
  tibble(
    index_fracture_type = index_type,
    lrt_p = lrt[2, "Pr(>|Chi|)"]
  )
)

  # Identify matched sets, bootstrap will be run on random draws of all records with distinct match_ids
  # not individual patients which would break matching
  ids <- unique(df$match_id)


# looping over the two model specifications
  for (model_name in c("Fracture", "Fracture x age x sex")) {

    # Select formula and fit Cox model
    formula <- if (model_name == "Fracture") formula1 else formula2
    model <- coxph(formula, data = df, model = TRUE, x = TRUE)

    # Extract model-level statistics
    model_stats <- tibble(
      index_fracture_type = index_type,
      n_patients = model$n,
      n_events = model$nevent,
      model_df = sum(!is.na(coef(model))),
      model = model_name
)

     # Append model statistics
     all_model_stats <- bind_rows(all_model_stats, model_stats)

    # Create empty objects with dimensions needed to store point estimates and bootstrap estimates
    ci <- rep(NA_real_, nrow(groups))
    estimates <- matrix(NA_real_, nrow(groups), B)

    # Loop through original model and bootstrap models
    for (b in 0:B) {

      if (b == 0) {

        # Original model
        fitted_model <- model

      } else {

        # Resample entire matched sets
        sampled_ids <- ids[
          sample.int(length(ids), length(ids), replace = TRUE)
        ]

        boot_df <- map_dfr(
          sampled_ids,
          ~ filter(df, match_id == .x)
        )

        # Fit bootstrap model
        fitted_model <- tryCatch(
          coxph(formula, data = boot_df, model = TRUE, x = TRUE),
          error = function(e) NULL
        )

        if (is.null(fitted_model)) next
      }

      # Calculate incidence for each prediction group - think of each row of results table
      for (i in seq_len(nrow(groups))) {

        # create object which is a given row of the groups obejct
        # corresponding to unique combination of age and sex
        g <- groups[i, ]

      # Restrict predictions to patients with an observed index fracture 
        d <- df %>%
          filter(index_fracture_indicator == 1)

      # Restrict to age/sex subgroup where applicable
      if (g$age_group != "Overall") {
        d <- d %>%
          filter(
            age_group == g$age_group,
            sex_on_index == g$sex_on_index
          )
      }

      if (nrow(d) == 0) next

      # Set fracture status to 0 or 1 for every patient, needed for model prediction
      d <- d %>%
        mutate(index_fracture_indicator = g$fracture_status)


        # Predict one-year cumulative incidence
        prediction <- tryCatch({
          s <- summary(
            survfit(fitted_model, newdata = d),
            times = 365.25,
            extend = TRUE
          )
          mean(1 - s$surv)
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
        ci_se = apply(estimates, 1, sd, na.rm = TRUE),
        ci_lo95 = apply(
          estimates, 1, quantile, 0.025, na.rm = TRUE
        ),
        ci_up95 = apply(
          estimates, 1, quantile, 0.975, na.rm = TRUE
        ),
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
    by = c("index_fracture_type", "model",
           "age_group", "sex_on_index")
  ) %>%
  arrange(
    factor(index_fracture_type, levels = fracture_types)
  ) %>%
  select(
    index_fracture_type, model, age_group, sex_on_index,
    ci_no_fracture_0 = ci_0, ci_lo95_0, ci_up95_0, ci_se_0,
    ci_fracture_1 = ci_1, ci_lo95_1, ci_up95_1, ci_se_1
  )

# Append likelihood ratio test p-values
final_results <- final_results %>%
  left_join(lrt_results, by = "index_fracture_type")


# 9. Export results


# main results
write.csv(
  final_results,
  "output/5_all_carehome_cox_results.csv",
  row.names = FALSE
)


# model-level statistics
write.csv(
  all_model_stats,
  "output/5_all_carehome_cox_model_stats.csv",
  row.names = FALSE
)