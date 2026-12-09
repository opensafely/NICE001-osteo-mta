# load in libraries that might be useful and the data

library(tidyverse)
library(survival)
library(emmeans)

tte_fracture_dataset <- read_csv(
  here::here("analysis", "4_tte_fracture_dataset.csv")
)

# define lists of fracture types, age and sex categories, and variables which will be adjusted for but not included in reported output (nuisance)

fracture_types <- c("hip", "wrist", "vertebral", "humerus")

ages <- c("50-59", "60-69", "70-79", "80-89", "90-99")
sexes <- c("0", "1")
periods <- c("0-12m", ">12m")

nuisance <- c(
  "ethnicity", "corticosteroid_use", "rheum_sle",
  "fh_osteoporosis", "alcohol", "smoking",
  "prev_hip_frac", "prev_vert_frac",
  "prev_wrist_frac", "prev_hum_frac", "osteo_meds_use"
)


# now on to the statistical modelling

# for each combination of index fracture and outcome fracture, need to run two models
# one with just a follow up period and index fracture interaction
# one with a follow up period, index fracture, age, and sex all together interaction
# also conduct and report a likelihood ratio test for the benefit of adding this age and sex interaction

# need to make nice table of the two sets of model outputs that are appended together for each combination
# because many of the models may not converge, need to have a mechanism to keep the loop
# running when model fails without compromising structure - trycatch() deployed for this,
# as well as starting with placeholder results tables and only replacing values with models in it which ran.
# if model doesn't run, placeholder results are exported instead.
# 9999 is the default placeholder value which is replaced only if model actually runs

# bit convoluted but this structure makes it easy to document instances where models didn't run in the output
# In the HE if a complex model fails, the simpler model will be the default option


# creating a placeholder table
# Same row structure for every fracture combination

placeholder <- bind_rows(
  tibble(
    model = "Fracture x period",
    age_group = NA_character_,
    sex_on_index = NA_character_,
    period = periods
  ),
  expand_grid(
    model = "Fracture x period x age x sex",
    sex_on_index = sexes,
    age_group = ages,
    period = periods
  )
) %>%
  mutate(
    term = paste("Fracture vs control:", period),
    HR = 9999, lower95 = 9999,
    upper95 = 9999, p.value = 9999
  )


  # defining the model formulas  

  # Model 1: Fracture x period
formula1 <- Surv(tstart, time, event) ~
  index_fracture_indicator * period +
  age_group + sex_on_index + ethnicity + bmi_on_index +
  corticosteroid_use + rheum_sle + fh_osteoporosis +
  alcohol + smoking + efi + hosp_admissions_5yrs +
  prev_hip_frac + prev_vert_frac + prev_wrist_frac +
  prev_hum_frac + osteo_meds_use

# Model 2: Fracture x period x age x sex
formula2 <- Surv(tstart, time, event) ~
  index_fracture_indicator * period * age_group * sex_on_index +
  ethnicity + bmi_on_index +
  corticosteroid_use + rheum_sle + fh_osteoporosis +
  alcohol + smoking + efi + hosp_admissions_5yrs +
  prev_hip_frac + prev_vert_frac + prev_wrist_frac +
  prev_hum_frac + osteo_meds_use

# loop through all 16 combinations of index fracture and outcome fracture

all_results <- list()

for (index_type in fracture_types) {
  for (outcome_type in fracture_types) {

    # Select the appropriate subsequent fracture outcome
    outcome_var <- paste0("tte_fracture_", outcome_type)

    # Start with placeholder results
    combined_results <- placeholder
    p_value_x <- 9999

    # Prepare data for modelling
    # note outcome_var is a string defined above so needs additional formula to
    # include in variable list

    df_split <- tryCatch({

      df <- tte_fracture_dataset %>%
        filter(index_fracture_type == index_type) %>%
        select(
          patient_id, index_fracture_indicator,
          tte_fracture_time_to_study_exit,
          all_of(outcome_var),
          age_group, sex_on_index, ethnicity, bmi_on_index,
          corticosteroid_use, rheum_sle, fh_osteoporosis,
          alcohol, smoking, efi, hosp_admissions_5yrs,
          prev_hip_frac, prev_vert_frac, prev_wrist_frac,
          prev_hum_frac, osteo_meds_use
        ) %>%
        drop_na() %>%
        mutate(
          across(c(
            age_group, sex_on_index, ethnicity,
            corticosteroid_use, rheum_sle, fh_osteoporosis,
            alcohol, smoking, prev_hip_frac, prev_vert_frac,
            prev_wrist_frac, prev_hum_frac, osteo_meds_use,
            index_fracture_indicator
          ), factor),
          time = tte_fracture_time_to_study_exit,
          event = .data[[outcome_var]]
        ) %>%
        filter(time > 0)

    #split follow-up in 0-12months and 12+ months, this splits each record in two
    #needed for subsequent modelling which evalautes these two periods separately
      survSplit(
        Surv(time, event) ~ ., data = df,
        cut = 365, start = "tstart", episode = "period"
      ) %>%
        mutate(period = factor(period, labels = periods))

    }, error = function(e) NULL)

    # Run models where data preparation df is not null, again using tryCatch() to get errors
    if (!is.null(df_split)) {

      model1 <- tryCatch(
        coxph(formula1, data = df_split),
        error = function(e) NULL
      )

      model2 <- tryCatch(
        coxph(formula2, data = df_split),
        error = function(e) NULL
      )

      # First model results - emmeans() to extract hazard ratios for each combination of period, fracture,
      # and (for model 2 only) age and sex too. Note exclusion of nuisance parameters (age and sex nuisance in)
      # first model only as not included in output.
      results1 <- if (!is.null(model1)) {
        tryCatch(
          emmeans(
            model1, ~ index_fracture_indicator | period,
            nuisance = c(nuisance, "age_group", "sex_on_index")
          ) %>%
            contrast("revpairwise") %>%
            summary(infer = TRUE, type = "response") %>%
            as_tibble() %>%
            transmute(
              model = "Fracture x period",
              age_group = NA_character_,
              sex_on_index = NA_character_,
              period = as.character(period),
              term = paste("Fracture vs control:", period),
              HR = ratio, lower95 = asymp.LCL,
              upper95 = asymp.UCL, p.value
            ),
          error = function(e) NULL
        )
      } else NULL

      # Done for model 1, now for model 2
      results2 <- if (!is.null(model2)) {
        tryCatch(
          emmeans(
            model2,
            ~ index_fracture_indicator |
              period * age_group * sex_on_index,
            nuisance = nuisance
          ) %>%
            contrast("revpairwise") %>%
            summary(infer = TRUE, type = "response") %>%
            as_tibble() %>%
            transmute(
              model = "Fracture x period x age x sex",
              age_group = as.character(age_group),
              sex_on_index = as.character(sex_on_index),
              period = as.character(period),
              term = paste("Fracture vs control:", period),
              HR = ratio, lower95 = asymp.LCL,
              upper95 = asymp.UCL, p.value
            ),
          error = function(e) NULL
        )
      } else NULL

      # Likelihood ratio test, with accompanying code to return 9999 iuf either model hasn't run
      # tests that hypothesis that model 2 fits the data significantly better than model 1
      # output will be later appended to results table as  final column, is stored in p_value_x
      if (!is.null(model1) && !is.null(model2)) {
        p_value_x <- tryCatch(
          anova(model1, model2, test = "Chisq")[2, "Pr(>|Chi|)"],
          error = function(e) 9999
        )
      }

      if (is.na(p_value_x)) p_value_x <- 9999

      # Replace placeholders with successful estimates

      # first going to combine results from the two models
      actual <- bind_rows(results1, results2)

      # "nrow(actual) >0": says only run this bit if there's anything in "actual" results
      if (nrow(actual) > 0) {

      # just in case any missing or infinite values in model output, set these to 9999
        actual <- actual %>%
          mutate(
            across(
              c(HR, lower95, upper95, p.value),
              ~ if_else(is.finite(.x), .x, 9999)
            )
          ) %>% # keep only distinct rows from the data, this shouldn't be needed but included just in case     
          distinct(
            model, age_group, sex_on_index,
            period, term, .keep_all = TRUE
          )
      # now do the row update, takes placeholder table and insert actual values where they match on the listed characteristics
      # Replace placeholders with available estimates
        combined_results <- rows_update(
          placeholder, actual,
          by = c("model", "age_group", "sex_on_index",
                 "period", "term"),
          unmatched = "ignore"
        )
      }
    }

    # Add fracture identifiers and store results, "all_results" here starts as an empty list 
    # index_type, outcome_type here index which combination is being put in the loop
    all_results[[paste(index_type, outcome_type, sep = "_")]] <-
      combined_results %>%
      mutate(
        index_fracture_type = index_type,
        outcome_fracture_type = outcome_type,
        lrt_p_value = p_value_x
      ) %>%
      select(
        index_fracture_type, outcome_fracture_type,
        model, age_group, sex_on_index, term,
        HR, lower95, upper95, p.value, lrt_p_value
      )
  }
}


final_results <- bind_rows(all_results)

write.csv(
  final_results,
  "output/4_all_fracture_cox_results.csv",
  row.names = FALSE
)