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

# Match the eight Stage 3 flags, pooled across roles within each eligible cohort.
correlation_fields <- c("corticosteroid_use", "rheum_sle", "fh_osteoporosis",
                        "prev_hip_frac", "prev_vert_frac", "prev_wrist_frac",
                        "prev_hum_frac", "osteo_meds_use")

binary_correlations <- function(x, site) {
  stopifnot(nrow(x) > 0L, all(correlation_fields %in% names(x)),
            requireNamespace("bit64", quietly = TRUE))
  # cor() can operate on the underlying bit pattern of an integer64 vector.
  values <- lapply(correlation_fields, function(field) {
    z <- x[[field]]
    if (!(is.numeric(z) || is.logical(z) || inherits(z, "integer64")))
      stop("Unexpected binary type for ", field)
    z <- as.numeric(z)
    if (any(!is.na(z) & !z %in% 0:1)) stop("Invalid binary value for ", field)
    z
  })
  state <- vapply(values, function(z) {
    if (anyNA(z)) return("missing")
    if (min(z) == max(z)) return("constant")
    "ok"
  }, character(1))
  # Keep missing data explicit. Never silently drop observations.
  pairs <- utils::combn(seq_along(values), 2L)
  i <- pairs[1, ]
  j <- pairs[2, ]
  valid <- state[i] == "ok" & state[j] == "ok"
  r <- rep(NA_real_, length(i))
  for (k in which(valid)) {
    r[k] <- stats::cor(values[[i[k]]], values[[j[k]]])
  }
  if (any(!is.finite(r[valid]))) stop("Unexpected non-finite correlation in ", site)
  data.frame(index_fracture_type = site, col1 = correlation_fields[i],
             col2 = correlation_fields[j], col1_status = state[i], col2_status = state[j],
             pearson_r = round(r, 3), strong_corr_flag = abs(r) >= 0.9)
}

run_checks <- function(folder = "output") {
  stopifnot(requireNamespace("bit64", quietly = TRUE))
  old <- options(arrow.int64_downcast = FALSE)
  on.exit(options(old))
  df <- as.data.frame(arrow::read_feather(file.path(folder, "statistical_input.arrow")))
  check_input(df[setdiff(names(df), derived)])
  if (!"age" %in% names(df) || !identical(df$age, as.numeric(df$age_on_index))) stop("Age differs from source")
  events <- list()
  correlations <- list()
  for (site in names(fracture_dates)) {
    x <- df[df$index_fracture_type == site, , drop = FALSE]
    key <- map_sets(x)
    correlations[[site]] <- binary_correlations(x, site)
    stopifnot(all(x$age[key$a] %in% 50:99), all(x$age[key$b] %in% 47:102),
              !anyNA(x$age_group), !anyNA(x$age_group2))
    events[[paste0(site, "_cases")]] <- event_checks(x[key$a, ], site, "cases")
    events[[paste0(site, "_controls")]] <- event_checks(x[key$b, ], site, "controls")
  }
  pairs <- do.call(rbind, correlations)
  stopifnot(nrow(pairs) == 112L)
  qa_dir <- file.path(folder, "qa/statistical")
  dir.create(qa_dir, recursive=TRUE, showWarnings=FALSE)
  write.csv(pairs, file.path(qa_dir, "statistical_binary_correlations.csv"),
            row.names = FALSE)
  write.csv(do.call(rbind, events), file.path(qa_dir, "statistical_input_checks.csv"),
            row.names = FALSE)
}
if (sys.nframe() == 0L) run_checks()
