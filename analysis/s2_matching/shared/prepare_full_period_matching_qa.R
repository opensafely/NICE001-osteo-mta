# Summarise the four full-period matching cohorts for review in Airlock.
# Check the exact quarterly counts against the combined Arrow table before
# pooling by fracture type and applying disclosure control.
read_counts <- function(path, metrics) {
  qa <- read.csv(path, colClasses = c("character", "numeric"))
  if (!identical(names(qa), c("metric", "value")) ||
      anyNA(qa$metric) || anyDuplicated(qa$metric) ||
      !all(metrics %in% qa$metric) ||
      !all(is.finite(qa$value) & qa$value >= 0 & qa$value == floor(qa$value))) {
    stop("Invalid matching QA counts in ", path, call. = FALSE)
  }
  setNames(qa$value, qa$metric)[metrics]
}

read_quarter_counts <- function(actions, finalise) {
  set_size_metrics <- paste0("cases_with_", 1:4, "_final_controls")
  failure_metrics <- paste0("controls_failing_", c(
    "index_date", "age", "sex", "practice", "care_home", "registration", "fracture_history"
  ), "_check")
  final_metrics <- c(
    "provisional_matched_cases", "provisional_matched_controls",
    "controls_passing_all_exact_date_checks", failure_metrics,
    "final_matched_cases", "final_matched_controls", "cases_losing_all_controls",
    set_size_metrics
  )

  prepare <- sub("^finalise_(.*)_matches_", "prepare_\\1_matching_inputs_", finalise)
  prepared <- read_counts(actions[[prepare]]$outputs$highly_sensitive$qa, c(
    "cases_with_complete_index_attributes", "cases_missing_index_attributes"
  ))
  final <- read_counts(actions[[finalise]]$outputs$highly_sensitive$qa, final_metrics)
  ready <- prepared[["cases_with_complete_index_attributes"]]
  provisional <- final[["provisional_matched_cases"]]
  retained <- final[["final_matched_cases"]]
  controls <- final[["final_matched_controls"]]
  missing <- prepared[["cases_missing_index_attributes"]]

  # Each selected case belongs to one outcome, from missing attributes
  # through to having exactly one, two, three or four final controls.
  if (provisional > ready || retained > provisional ||
      provisional - retained != final[["cases_losing_all_controls"]] ||
      retained != sum(final[set_size_metrics]) ||
      controls != sum((1:4) * final[set_size_metrics]) ||
      controls != final[["controls_passing_all_exact_date_checks"]] ||
      controls > final[["provisional_matched_controls"]] ||
      any(final[failure_metrics] > final[["provisional_matched_controls"]] - controls)) {
    stop("Matching counts do not reconcile for ", finalise, call. = FALSE)
  }
  c(
    selected_cases = ready + missing,
    cases_missing_index_attributes = missing,
    cases_without_provisional_match = ready - provisional,
    cases_without_final_match = ready + missing - retained,
    controls_failing_any_exact_date_check = final[["provisional_matched_controls"]] - controls,
    final[setdiff(final_metrics, "controls_passing_all_exact_date_checks")]
  )
}

check_combined_counts <- function(combined, quarters) {
  # Derive the quarter from the shared case/control index date.
  combined <- data.table::as.data.table(combined)
  index_date <- as.Date(combined$index_date)
  quarter_month <- 1L + 3L * ((as.integer(format(index_date, "%m")) - 1L) %/% 3L)
  combined[, key := sprintf("%s_quarter_%s_%02d_01",
                            fracture_type, format(index_date, "%Y"), quarter_month)]
  actual <- combined[, .(
    final_matched_cases = sum(case == 1L),
    final_matched_controls = sum(case == 0L),
    cases_with_1_final_controls = sum(case == 1L & match_counts == 1L),
    cases_with_2_final_controls = sum(case == 1L & match_counts == 2L),
    cases_with_3_final_controls = sum(case == 1L & match_counts == 3L),
    cases_with_4_final_controls = sum(case == 1L & match_counts == 4L)
  ), by = key]
  if (length(setdiff(actual$key, rownames(quarters)))) {
    stop("Combined table contains an unexpected fracture type or quarter.", call. = FALSE)
  }

  # A quarter with no final matches has no rows in the combined table.
  expected <- quarters[, setdiff(names(actual), "key"), drop = FALSE]
  observed <- matrix(0, nrow = nrow(expected), ncol = ncol(expected))
  observed[match(actual$key, rownames(expected)), ] <- as.matrix(actual[, -"key"])
  mismatches <- rowSums(is.na(observed) | observed != expected) > 0L
  if (any(mismatches)) {
    stop("Combined table counts disagree with matching QA for ",
         paste(rownames(expected)[mismatches], collapse = ", "), call. = FALSE)
  }
}

disclosure_control <- function(counts) {
  small <- counts > 0 & counts <= 7
  hide <- small
  case_groups <- c(
    "cases_missing_index_attributes", "cases_without_provisional_match",
    "cases_losing_all_controls", paste0("cases_with_", 1:4, "_final_controls")
  )
  # Totals, stage counts and the weighted control total could expose a small
  # case group through subtraction. Withhold that breakdown as a whole.
  if (any(small[case_groups])) {
    hide[c(case_groups, "selected_cases", "provisional_matched_cases",
           "cases_without_final_match", "final_matched_cases",
           "final_matched_controls")] <- TRUE
  }
  # The provisional/final control difference gives the count failing any check.
  # Avoid exposing a small difference or a suppressed individual check via it.
  if (any(small[startsWith(names(small), "controls_failing_")]) ||
      hide[["final_matched_controls"]]) {
    hide[c("provisional_matched_controls", "controls_failing_any_exact_date_check")] <- TRUE
  }
  ifelse(hide, "[REDACTED]", as.character(5 * floor((counts + 2) / 5)))
}

summarise_full_period <- function(actions, read_combined = function(path) {
  arrow::read_feather(path, col_select = c("fracture_type", "index_date", "case", "match_counts"))
}) {
  action <- actions$prepare_full_period_matching_qa
  finalise <- grep("^finalise_.*_matches_quarter_", action$needs, value = TRUE)
  if (!length(finalise) || anyDuplicated(finalise) ||
      !setequal(finalise, actions$combine_matched_cohort$needs)) {
    stop("Matching QA and the combined table must cover the same finalisation jobs.",
         call. = FALSE)
  }

  quarter_keys <- sub("^finalise_(.*)_matches_", "\\1_", finalise)
  quarters <- do.call(rbind, lapply(finalise, function(name) read_quarter_counts(actions, name)))
  rownames(quarters) <- quarter_keys
  combined <- read_combined(actions$combine_matched_cohort$outputs$highly_sensitive$matched_cohort)
  check_combined_counts(combined, quarters)

  # Pool each cohort before rounding. Check failures can overlap, so report
  # them separately rather than adding them together.
  cohort <- sub("_quarter_.*$", "", quarter_keys)
  pooled <- rowsum(quarters, cohort, reorder = FALSE)
  do.call(rbind, lapply(rownames(pooled), function(fracture) {
    data.frame(
      fracture_type = fracture,
      metric = c("quarters_verified", colnames(pooled)),
      value = c(sum(cohort == fracture), disclosure_control(pooled[fracture, ])),
      row.names = NULL
    )
  }))
}

# Sourcing the script exposes the checks for local tests with dummy inputs.
if (sys.nframe() == 0L) {
  actions <- yaml::read_yaml("project.yaml")$actions
  write.csv(summarise_full_period(actions),
            actions$prepare_full_period_matching_qa$outputs$moderately_sensitive$matching_summary,
            row.names = FALSE)
}
