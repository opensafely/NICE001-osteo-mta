# Additional pre-modelling checks based on statistical-analysis 38ff9a2.
# Only aggregate fixed metrics. Do not change the cohort or assign model eligibility.
source("analysis/s4_statistical_analysis/0_column_descs.R")
fracture_dates <- c(hip = "subsequent_hip_frac_date", wrist = "subsequent_wrist_frac_date",
                    vertebral = "subsequent_vert_frac_date", humerus = "subsequent_hum_frac_date")
# Match the covariates selected before drop_na() in Patrick's current fracture script.
# Age range is examined separately. Follow-up time and outcomes are not modelled here.
covariates <- c("sex_on_index", "ethnicity", "bmi_on_index", "corticosteroid_use",
                "rheum_sle", "fh_osteoporosis", "alcohol", "smoking", "efi",
                "hosp_admissions_5yrs", "prev_hip_frac", "prev_vert_frac",
                "prev_wrist_frac", "prev_hum_frac", "osteo_meds_use")

# Follow ehrQL's calendar rule. A non-existent day moves to the first valid day
# in the following month. The extraction requires a date strictly AFTER the cutoff.
six_month_limit <- function(d) {
  lubridate::add_with_rollback(d, lubridate::period(month = 6), roll_to_first = TRUE)
}

# Protect small counts and complements. Withhold related non-zero cells together.
mask_counts <- function(n, total) {
  stopifnot(!anyNA(n), all(n >= 0 & n <= total))
  small <- function(z) z > 0 & z <= 7
  vals <- sprintf("%.0f", 5 * floor((as.numeric(n) + 2) / 5))
  if (any(small(n) | small(total - n))) vals[n > 0] <- "[REDACTED]"
  vals
}

event_checks <- function(x, site, role) {
  index <- x$index_date
  repeat_date <- x[[fracture_dates[[site]]]]
  admitted <- x$subsequent_care_home_admission
  reg <- x$subsequent_registration_end
  count <- function(flag) sum(flag, na.rm = TRUE)
  # A control's same-site event need not be a repeat fracture for that individual.
  events <- c(same_site_on_or_before_index = count(repeat_date <= index),
              same_site_after_index_through_six_months =
                count(repeat_date > index & repeat_date <= six_month_limit(index)))
  # Missing registration end means no recorded end within the extraction window.
  # It does not prove continuing registration.
  care <- c(admission_without_recorded_registration_end =
              count(!is.na(admitted) & is.na(reg)),
            admission_before_registration_end = count(admitted < reg),
            admission_on_registration_end = count(admitted == reg),
            admission_after_registration_end = count(admitted > reg))
  data.frame(cohort = site, role = role, metric = c(names(events), names(care)),
             count = c(mask_counts(events, nrow(x)), mask_counts(care, nrow(x))))
}

map_sets <- function(x) {
  is_case <- as.numeric(x$index_fracture_indicator) == 1
  a <- which(is_case)
  b <- which(!is_case)
  ids <- as.character(x$match_id)
  people <- as.character(x$patient_id)
  pos <- match(ids[b], ids[a])
  if (!length(a) || anyDuplicated(ids[a]) || anyNA(pos) ||
      anyDuplicated(people[a]) || anyDuplicated(people[b]) ||
      any(people[b] == people[a[pos]])) stop("Invalid matched-set membership")
  size <- tabulate(pos, nbins = length(a))
  if (any(!size %in% 1:4)) stop("Invalid number of controls")
  for (f in c("index_date", "gp_practice_on_index", "sex_on_index", "care_home_on_index")) {
    z <- as.character(x[[f]])
    # As in stage 3, only compare care-home status where both are recorded.
    if (any(z[b] != z[a[pos]], na.rm = TRUE)) stop("Inconsistent match field: ", f)
  }
  if (any(abs(x$age[b] - x$age[a[pos]]) > 3)) stop("Control outside case age tolerance")
  list(a = a, b = b, pos = pos, size = size)
}

impact <- function(site, sets, keep, scenario) {
  ok <- keep[sets$a]
  left <- tabulate(sets$pos[keep[sets$b]], nbins = length(ok))
  n <- c(case_removed_controls_remain = sum(!ok & left > 0),
         case_and_all_controls_removed = sum(!ok & left == 0),
         case_retained_no_controls = sum(ok & left == 0),
         case_retained_some_controls_lost = sum(ok & left > 0 & left < sets$size),
         intact = sum(ok & left == sets$size))
  stopifnot(sum(n) == length(ok))
  data.frame(cohort = site, scenario = scenario, metric = names(n),
             count = mask_counts(n, length(ok)))
}

run_checks <- function(folder = "output") {
  stopifnot(requireNamespace("bit64", quietly = TRUE))
  old <- options(arrow.int64_downcast = FALSE)
  on.exit(options(old))
  df <- as.data.frame(arrow::read_feather(file.path(folder, "statistical_input.arrow")))
  check_input(df[setdiff(names(df), derived)])
  if (!"age" %in% names(df) || !identical(df$age, as.numeric(df$age_on_index))) stop("Age differs from source")
  events <- sets <- list()
  for (site in names(fracture_dates)) {
    x <- df[df$index_fracture_type == site, , drop = FALSE]
    key <- map_sets(x)
    events[[paste0(site, "_cases")]] <- event_checks(x[key$a, ], site, "cases")
    events[[paste0(site, "_controls")]] <- event_checks(x[key$b, ], site, "controls")
    complete <- Reduce("&", lapply(x[covariates], function(z) !is.na(z)))
    eligible_age <- x$age >= 50 & x$age < 100
    sets[[site]] <- rbind(impact(site, key, complete, "complete_covariates"),
                          impact(site, key, eligible_age, "age_50_to_99_only"),
                          impact(site, key, complete & eligible_age, "both_criteria"))
  }
  write.csv(do.call(rbind, events), file.path(folder, "statistical_input_checks.csv"),
            row.names = FALSE)
  write.csv(do.call(rbind, sets), file.path(folder, "statistical_matched_set_impact.csv"),
            row.names = FALSE)
}
if (sys.nframe() == 0L) run_checks()
