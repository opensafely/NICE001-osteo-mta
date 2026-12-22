source("analysis/s4_statistical_analysis/model_support.R")
private_support <- list()
# 1. Load libraries and data, define lists of objects to use in modelling

library(tidyverse)
library(survival)

tte_death_dataset <- readRDS("output/6_tte_death_dataset.rds")

fracture_types <- c("hip", "vertebral")
ages <- c("50-59", "60-69", "70-79", "80-89","90-99")
sexes <- c("0", "1")

# Define prediction time points in days
timepoints <- tibble(
  timepoint = c("6 months", "1 year", "5 years"),
  time_days = c(182.625, 365.25, 1826.25)
)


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
  ) %>%
  # Add three rows for each existing model/group combination
  crossing(timepoints)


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
  distinct(age_group, sex_on_index, timepoint, time_days) %>%
  crossing(fracture_status = c(0, 1))


# 5. Fit models and calculate cumulative incidence

set.seed(1123)

# Store model-level statistics
all_model_stats <- tibble()

B <- 1000L
source("analysis/s4_statistical_analysis/model_diagnostics.R")
draw_reports <- list()
boot_audit <- list()
results <- tibble()

# Store likelihood ratio test p-values
lrt_results <- tibble()


for (index_type in fracture_types) {

  # Select index fracture type and corresponding death outcome
  df <- tte_death_dataset %>%
    filter(index_fracture_type == index_type) %>%
    rename(
      time = all_of(paste0(
        "tte_", index_type, "_death_time_to_study_exit"
      )),
      event = all_of(paste0("tte_death_", index_type))
    )


  # Compare Cox models using likelihood ratio test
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


  # Identify matched sets for bootstrap resampling
  ids <- unique(df$match_id)
  set_rows <- split(seq_len(nrow(df)), match(df$match_id, ids))


  # Loop over the two model specifications
  for (model_name in c("Fracture", "Fracture x age x sex")) {

    # Select formula and fit Cox model
    formula <- if (model_name == "Fracture") formula1 else formula2

    original <- new_state()
    model <- record_fit(coxph(formula, data = df, model = TRUE, x = TRUE), original)


    # Extract model-level statistics
    included <- rep(TRUE,nrow(df))
    if (length(model$na.action)) included[as.integer(model$na.action)] <- FALSE
    fit_rows <- df[included,,drop=FALSE]
    stopifnot(nrow(fit_rows)==model$n, sum(fit_rows$event==1)==model$nevent)
    private_support[[length(private_support)+1L]] <- support_counts(
      fit_rows, df[df$index_fracture_indicator==1,,drop=FALSE], index_type, model_name)
    model_stats <- tibble(
      index_fracture_type = index_type,
      n_patients = n_distinct(fit_rows$patient_id),
      n_observations = model$n,
      n_event_people = n_distinct(fit_rows$patient_id[fit_rows$event==1]),
      n_events = model$nevent,
      model_df = sum(!is.na(coef(model))),
      model = model_name
    )

    # Append model statistics to specified file for these
    all_model_stats <- bind_rows(all_model_stats, model_stats)


    # Create objects to store point estimates and bootstrap estimates
    ci <- rep(NA_real_, nrow(groups))
    estimates <- matrix(NA_real_, nrow(groups), B)


    # Loop through original model and bootstrap models
    states <- c(list(original),lapply(seq_len(B),function(j) new_state()))
    for (b in 0:B) {
      state <- states[[b+1L]]

      if (b == 0) {

        # Original model
        fitted_model <- model
        fit_df <- df

      } else {

        # Resample entire matched sets
        sampled_ids <- ids[
          sample.int(length(ids), length(ids), replace = TRUE)
        ]

        boot_df <- df[unlist(set_rows[as.character(match(sampled_ids, ids))], use.names=FALSE), , drop=FALSE]

        # Fit bootstrap model
        fitted_model <- record_fit(coxph(formula, data = boot_df, model = TRUE, x = TRUE), state, recover=TRUE)

        if (is.null(fitted_model)) next

        # Use bootstrap follow-up to check prediction availability
        fit_df <- boot_df
      }


      # Calculate cumulative incidence for each prediction group/time point
      for (i in seq_len(nrow(groups))) {

        # Select current age/sex, fracture-status and time combination
        g <- groups[i, ]


        # Do not predict beyond available follow-up
        if (g$time_days > max(fit_df$time, na.rm = TRUE)) next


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


        # Set fracture status to 0 or 1 for every patient
        d <- d %>%
          mutate(index_fracture_indicator = g$fracture_status)


        # Predict cumulative incidence at the selected time
        prediction <- tryCatch(diagnose_call({

          # Bound the time-by-patient matrix per call.
          chunks <- split(seq_len(nrow(d)), ceiling(seq_len(nrow(d))/256))
          total <- sum(vapply(chunks, function(rows) {
            s <- summary(survfit(fitted_model, newdata=d[rows,,drop=FALSE]),
                         times=g$time_days, extend=FALSE)
            if (length(s$surv) != length(rows)) stop("Incomplete prediction")
            sum(1 - s$surv)
          }, numeric(1)))
          total / nrow(d)

        }, state), error = function(e) NA_real_)


        # Store original or bootstrap estimate
        if (b == 0) {
          ci[i] <- prediction
        } else {
          estimates[i, b] <- prediction
        }
      }
    }


    # 6. Calculate bootstrap statistics

    draw_reports[[length(draw_reports)+1L]] <- report_draws(states,index_type,model_name,ci,estimates)
    boot_audit[[length(boot_audit)+1L]] <- mutate(groups, site=index_type, model=model_name, requested=B, finite=rowSums(is.finite(estimates)), point_ok=is.finite(ci))

    result <- groups %>%
      mutate(
        ci = ci,
        ci_se = apply(estimates, 1, sd, na.rm = TRUE),

        # Return NA if all bootstrap estimates are missing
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
    # Include timepoint in matching variables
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
    ci_no_fracture_0 = ci_0, ci_lo95_0, ci_up95_0, ci_se_0,
    ci_fracture_1 = ci_1, ci_lo95_1, ci_up95_1, ci_se_1
  )


# Append likelihood ratio test p-values
final_results <- final_results %>%
  left_join(lrt_results, by = "index_fracture_type")


# 9. Export results

# Main results
write.csv(
  final_results,
  "output/6_all_death_cox_results.csv",
  row.names = FALSE
)


# Model-level statistics
write.csv(
  all_model_stats,
  "output/6_all_death_cox_model_stats.csv",
  row.names = FALSE
)
write.csv(bind_rows(boot_audit), "output/6_bootstrap_audit.csv", row.names=FALSE)

write_diagnostics(draw_reports, "output/6")

write.csv(bind_rows(private_support), "output/6_support.csv",row.names=FALSE)
