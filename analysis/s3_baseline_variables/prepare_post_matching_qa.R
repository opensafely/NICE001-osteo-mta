# Internal aggregate QA. Run after combining the eight baseline extracts.
# Counts are per cohort and role. A person may contribute to multiple groups.
# Never print rows, identifiers, free text, dates or unrounded counts.
sites <- c(hip = "hip", vertebral = "vertebral", wrist = "wrist", prox_humerus = "humerus")
roles <- c(cases = 1L, controls = 0L)
binary <- c("corticosteroid_use", "rheum_sle", "fh_osteoporosis", "prev_hip_frac",
            "prev_vert_frac", "prev_wrist_frac", "prev_hum_frac", "osteo_meds_use")
model_vars <- c("age_on_index", "sex_on_index", "ethnicity", "bmi_on_index",
                "alcohol", "smoking", "efi", "hosp_admissions_5yrs", binary)
fractures <- paste0("subsequent_", c("hip", "vert", "wrist", "hum"), "_frac_date")
care <- "subsequent_care_home_admission"
events <- c(fractures, care)
dates <- c("index_date", "study_end", "subsequent_death", "subsequent_registration_end", events)
frailty <- c("fit", "mild frailty", "moderate frailty", "severe frailty")
outputs <- c(population = "qa_post_matching_population.csv",
             completeness = "qa_baseline_completeness.csv",
             distributions = "qa_baseline_distributions.csv",
             frailty = "qa_frailty.csv", followup = "qa_followup.csv")

# Follow the matching QA convention. Protect the complement of a rare flag too.
small <- function(n) n > 0 & n <= 7
protect <- function(n, hide = small(n)) {
  ans <- sprintf("%.0f", 5 * floor((as.numeric(n) + 2) / 5))
  ans[hide | small(n)] <- "[REDACTED]"
  ans
}
flags <- function(counts, total) {
  stopifnot(!anyNA(counts), all(counts >= 0 & counts <= total))
  data.frame(metric = names(counts), category = "yes",
             count = protect(counts, small(total - counts) | small(total)))
}

# Fixed categories avoid exporting source values. Where just one cell would
# be redacted, redact another positive cell to protect against subtraction.
distribution <- function(metric, x, labels) {
  x <- as.character(x)
  x[is.na(x) | x == ""] <- "missing"
  levels <- c(labels, "missing", "other_or_invalid")
  x[!x %in% levels] <- "other_or_invalid"
  n <- tabulate(match(x, levels), nbins = length(levels))
  hide <- small(n) | small(sum(n) - n) | small(sum(n))
  if (sum(hide) == 1L && any(!hide & n > 0)) {
    hide[which.max(ifelse(hide, -1, n))] <- TRUE
  }
  data.frame(metric = metric, category = levels, count = protect(n, hide))
}

bands <- function(metric, x, breaks, labels) {
  distribution(metric, cut(x, breaks, right = FALSE, labels = labels), labels)
}

# A case can have controls up to three years older AND three years younger.
check_sets <- function(x) {
  cases <- which(x$index_fracture_indicator == 1L)
  controls <- which(x$index_fracture_indicator == 0L)
  ids <- as.character(x$match_id)
  pos <- match(ids[controls], ids[cases])
  if (anyNA(ids) || anyDuplicated(ids[cases]) || anyNA(pos) ||
      !all(tabulate(pos, nbins = length(cases)) %in% 1:4)) {
    stop("Invalid matched-set membership within a fracture cohort")
  }
  ref <- cases[pos]
  for (field in c("index_date", "gp_practice_on_index", "sex_on_index")) {
    if (anyNA(x[[field]]) || any(x[[field]][controls] != x[[field]][ref])) {
      stop("Missing or inconsistent matching field: ", field)
    }
  }
  # Missing address information can leave care-home status unavailable.
  a <- x$care_home_on_index[controls]
  b <- x$care_home_on_index[ref]
  if (any(a != b, na.rm = TRUE)) stop("Inconsistent recorded care-home status")
  if (anyNA(x$age_on_index) || any(abs(x$age_on_index[controls] - x$age_on_index[ref]) > 3)) {
    stop("Missing age or control outside the case age tolerance")
  }
}

flow <- function(x, file) {
  src <- arrow::read_feather(file, col_select = c("patient_id", "sex", "set_id"))
  if (!all(src$sex %in% c("male", "female", "unknown", "intersex"))) {
    stop("Unexpected recorded sex in matching inputs")
  }
  keep <- src$sex %in% c("male", "female")
  actual <- as.character(x$patient_id)
  original <- as.character(src$patient_id)
  pos <- match(actual, original)
  if (anyNA(original) || anyNA(actual) || anyDuplicated(original) ||
      anyDuplicated(actual) || anyNA(pos) || !all(keep[pos]) || sum(keep) != nrow(x) ||
      !identical(as.character(src$set_id[pos]), as.character(x$match_id))) {
    stop("Final dataset does not reconcile with eligible matched rows")
  }
  n <- c(matched_input = nrow(src), excluded_sex = sum(!keep), retained = nrow(x))
  hide <- small(n)
  if (any(hide)) hide[1] <- TRUE
  data.frame(metric = c(names(n), "reconciliation_and_set_checks"),
             category = "all", count = c(protect(n, hide), "PASS"))
}

completeness <- function(x) {
  cols <- c(model_vars, "care_home_on_index", "latest_frailty_recorded", "latest_efi_recorded")
  miss <- vapply(x[cols], function(z) sum(is.na(z)), numeric(1))
  names(miss) <- paste0("missing_", names(miss))
  missing_model <- !complete.cases(x[model_vars])
  outside <- x$age_on_index < 50 | x$age_on_index >= 100
  # Separate missingness from the current draft age bands. No time filter here.
  out <- flags(c(miss, ethnicity_unstated = sum(x$ethnicity %in% "Unstated or unknown"),
          missing_any_model_covariate = sum(missing_model),
          complete_covariates_outside_age_bands = sum(!missing_model & outside),
          complete_covariates_in_age_bands = sum(!missing_model & !outside)), nrow(x))
  if (small(sum(!missing_model & outside))) {
    out$count[out$metric == "complete_covariates_in_age_bands"] <- "[REDACTED]"
  }
  out
}

distributions <- function(x) {
  rows <- list(
    bands("age_years", x$age_on_index, c(-Inf, 50, 65, 75, 85, 100, Inf),
          c("under_50", "50-64", "65-74", "75-84", "85-99", "100_plus")),
    bands("bmi", x$bmi_on_index, c(-Inf,18.5,25,30,35,40,Inf),
          c("under_18.5","18.5_to_lt25","25_to_lt30","30_to_lt35","35_to_lt40","40_plus")),
    bands("hospital_admissions_5y", x$hosp_admissions_5yrs, c(0,1,2,5,Inf),
          c("0","1","2-4","5_plus")),
    distribution("sex_on_index", ifelse(x$sex_on_index == 1, "female", "male"), c("male","female")),
    distribution("ethnicity", x$ethnicity, c("White","Mixed","Asian or Asian British",
        "Black or Black British","Chinese or Other Ethnic Groups","Unstated or unknown")),
    distribution("smoking", x$smoking, c("never","former","current")),
    distribution("alcohol", x$alcohol, c("none","trivial (<1 unit/day)","light (1-2 units/day)",
        "moderate (3-6 units/day)","heavy (7-9 units/day)","very heavy (>9 units/day)"))
  )
  for (field in c(binary, "care_home_on_index")) {
    rows[[field]] <- distribution(field, x[[field]], c("0","1"))
  }
  do.call(rbind, rows)
}

frailty_qa <- function(x) {
  comparable <- !is.na(x$efi_calc_cat) & !is.na(x$latest_efi_recorded_cat)
  agree <- comparable & x$efi_calc_cat == x$latest_efi_recorded_cat
  rbind(distribution("calculated_efi", x$efi_calc_cat, frailty),
        distribution("recorded_efi", x$latest_efi_recorded_cat, frailty),
        distribution("recorded_frailty_code", x$latest_frailty_recorded, frailty[-1]),
        distribution("calculated_vs_recorded_efi", ifelse(!comparable, "unavailable",
                     ifelse(agree, "same", "different")), c("same","different","unavailable")),
        flags(c(calculated_outside_0_1 = sum(x$efi < 0 | x$efi > 1, na.rm = TRUE),
                recorded_outside_0_1 = sum(x$latest_efi_recorded < 0 | x$latest_efi_recorded > 1,
                                           na.rm = TRUE)), nrow(x)))
}

followup <- function(x) {
  death <- x$subsequent_death
  reg <- x$subsequent_registration_end
  index <- x$index_date
  end <- x$study_end
  limit <- pmin(end, death, reg, na.rm = TRUE)
  first <- do.call(pmin, c(as.list(x[fractures]), list(na.rm = TRUE)))
  tied <- Reduce(`+`, lapply(x[fractures], function(z) !is.na(z) & z == first))
  counts <- c(death = sum(!is.na(death)), registration_end = sum(!is.na(reg)),
              death_on_index = sum(death == index, na.rm = TRUE),
              invalid_death_date = sum(death < index | death > end, na.rm = TRUE),
              invalid_registration_end = sum(reg <= index | reg > end, na.rm = TRUE),
              earliest_fracture_tie = sum(tied > 1, na.rm = TRUE),
              first_fracture_on_death = sum(first == death, na.rm = TRUE),
              first_fracture_on_registration_end = sum(first == reg, na.rm = TRUE),
              first_fracture_on_or_before_limit = sum(first > index & first <= limit, na.rm = TRUE))
  # QA only. The limit is inclusive. Do not adjudicate competing events or ties.
  for (field in events) {
    z <- x[[field]]
    counts[paste0(field, "_raw")] <- sum(!is.na(z))
    counts[paste0(field, "_on_or_before_limit")] <- sum(z > index & z <= limit, na.rm = TRUE)
    counts[paste0(field, "_after_death")] <- sum(z > death, na.rm = TRUE)
    counts[paste0(field, "_after_registration_end")] <- sum(z > reg, na.rm = TRUE)
    counts[paste0(field, "_outside_study_window")] <- sum(z <= index | z > end, na.rm = TRUE)
  }
  out <- flags(counts, nrow(x))
  for (field in events) {
    raw <- paste0(field, "_raw")
    within <- paste0(field, "_on_or_before_limit")
    if (small(counts[[raw]] - counts[[within]])) out$count[out$metric == raw] <- "[REDACTED]"
  }
  out
}

main <- function() {
  options(arrow.int64_downcast = FALSE)
  stopifnot(requireNamespace("bit64", quietly = TRUE))
  needed <- unique(c("patient_id","match_id","index_fracture_type","index_fracture_indicator",
                     "gp_practice_on_index","care_home_on_index",model_vars,dates,"efi_calc_cat",
                     "latest_efi_recorded","latest_efi_recorded_cat","latest_frailty_recorded"))
  df <- as.data.frame(arrow::read_feather("output/df_for_stats.arrow", col_select = tidyselect::all_of(needed)))
  if (!all(needed %in% names(df)) || anyDuplicated(names(df))) stop("Invalid analysis schema")
  if (!all(vapply(df[dates], inherits, logical(1), "Date")) || anyNA(df$study_end) ||
      anyNA(df$index_date) || any(df$index_date > df$study_end)) stop("Invalid follow-up date fields")
  # Preserve identifiers exactly. Convert only bounded counts and flags.
  for (field in c("index_fracture_indicator","age_on_index","sex_on_index","care_home_on_index",
                  "hosp_admissions_5yrs",binary)) df[[field]] <- as.numeric(df[[field]])
  if (!all(df$index_fracture_type %in% sites) || !all(df$index_fracture_indicator %in% roles) ||
      !all(df$sex_on_index %in% 0:1)) stop("Unexpected cohort, sex or role")
  reports <- setNames(vector("list", length(outputs)), names(outputs))
  for (site in names(sites)) {
    group <- df[df$index_fracture_type == sites[[site]], needed, drop = FALSE]
    check_sets(group)
    for (role in names(roles)) {
      x <- group[group$index_fracture_indicator == roles[[role]], , drop = FALSE]
      path <- paste0("output/baseline_input_", site, "_", role, ".arrow")
      parts <- list(population = flow(x, path), completeness = completeness(x),
                    distributions = distributions(x), frailty = frailty_qa(x), followup = followup(x))
      for (name in names(parts)) {
        reports[[name]] <- rbind(reports[[name]], data.frame(cohort = site, role = role, parts[[name]]))
      }
    }
  }
  dir.create("output/qa/baseline", recursive=TRUE, showWarnings=FALSE)
  for (name in names(outputs)) {
    write.csv(reports[[name]], file.path("output/qa/baseline", outputs[[name]]), row.names = FALSE)
  }
}
if (sys.nframe() == 0L) main()
