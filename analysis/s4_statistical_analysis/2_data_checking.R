# Additional pre-modelling checks based on statistical-analysis 38ff9a2.
# Only aggregate fixed metrics. Do not change the cohort or assign model eligibility.
source("analysis/s4_statistical_analysis/0_column_descs.R")
fracture_dates <- c(hip = "subsequent_hip_frac_date", wrist = "subsequent_wrist_frac_date",
                    vertebral = "subsequent_vert_frac_date", humerus = "subsequent_hum_frac_date")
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

run_checks <- function(folder = "output") {
  stopifnot(requireNamespace("bit64", quietly = TRUE))
  old <- options(arrow.int64_downcast = FALSE)
  on.exit(options(old))
  df <- as.data.frame(arrow::read_feather(file.path(folder, "statistical_input.arrow")))
  check_input(df[setdiff(names(df), derived)])
  if (!"age" %in% names(df) || !identical(df$age, as.numeric(df$age_on_index))) stop("Age differs from source")
  events <- list()
  for (site in names(fracture_dates)) {
    x <- df[df$index_fracture_type == site, , drop = FALSE]
    key <- map_sets(x)
    stopifnot(all(x$age[key$a] %in% 50:99), all(x$age[key$b] %in% 47:102),
              !anyNA(x$age_group), !anyNA(x$age_group2))
    events[[paste0(site, "_cases")]] <- event_checks(x[key$a, ], site, "cases")
    events[[paste0(site, "_controls")]] <- event_checks(x[key$b, ], site, "controls")
  }
  write.csv(do.call(rbind, events), file.path(folder, "statistical_input_checks.csv"),
            row.names = FALSE)
}
if (sys.nframe() == 0L) run_checks()
