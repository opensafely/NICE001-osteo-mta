# Stack final quarterly matches for baseline and outcome extraction and analysis.
# Each row is a person in a matched set within one fracture cohort.
# The row key is fracture_type + set_id + patient_id. The set's index date
# is the case's fracture date for both the case and its controls.
combine_matched_cohort <- function(paths, read_input = arrow::read_feather) {
  # Keep the fields supplied by the matching finalisation step. The case flag
  # is 1 for the case and 0 for a control. match_counts is the final set size
  # expressed as the number of controls.
  required_columns <- c(
    "patient_id", "index_date", "fracture_type", "age", "sex", "practice",
    "care_home", "set_id", "case", "match_counts"
  )
  # Check each file before stacking so a schema or cohort error names its input.
  quarters <- lapply(paths, function(path) {
    quarter <- data.table::as.data.table(read_input(path))
    if (!setequal(names(quarter), required_columns) ||
        anyDuplicated(names(quarter))) {
      stop("Unexpected columns in ", path, call. = FALSE)
    }
    data.table::setcolorder(quarter, required_columns)

    # Final matching files include the fracture type in their names and rows.
    fracture_type <- sub(
      "^final_matched_combined_(.+)_quarter_[0-9_]+\\.arrow$", "\\1", basename(path)
    )
    if (!all(quarter$fracture_type %in% fracture_type)) {
      stop("Unexpected fracture type in ", path, call. = FALSE)
    }
    # Feather can return different R classes for the same fracture label.
    data.table::set(quarter, j = "fracture_type", value = as.character(quarter$fracture_type))
    quarter
  })
  # Empty Feather files may infer different types. They have no rows to stack.
  nonempty <- vapply(quarters, nrow, integer(1)) > 0L
  if (!any(nonempty)) {
    return(quarters[[1L]])
  }
  matched <- data.table::rbindlist(quarters[nonempty], use.names = TRUE)

  # Final ages are measured on the case date, including quarterly birthdays.
  if (!all(as.numeric(matched$age) %in% 50:99) ||
      !all(as.character(matched$sex) %in% c("male", "female"))) {
    stop("Ineligible age or sex after quarterly matching", call. = FALSE)
  }

  # Check row identifiers before using them to group people into sets.
  if (anyNA(matched$patient_id) || anyNA(matched$set_id) ||
      anyNA(matched$index_date) || !all(matched$case %in% c(0L, 1L))) {
    stop("A matched person has a missing identifier or date, or an invalid role.",
         call. = FALSE)
  }
  if (anyDuplicated(matched, by = c("fracture_type", "set_id", "patient_id"))) {
    stop("A person appears more than once within a matched set.", call. = FALSE)
  }
  # The same person can appear in multiple cohorts and can be both a case
  # and a control in different sets. Controls cannot repeat within a cohort.
  if (anyDuplicated(matched[case == 0L], by = c("fracture_type", "patient_id"))) {
    stop("A control was reused within a fracture cohort.", call. = FALSE)
  }

  # Check each set after stacking all quarters. All members must share the
  # same index date, and match_counts must agree with the actual control count.
  sets <- matched[, .(
    cases = sum(case == 1L),
    controls = sum(case == 0L),
    dates = data.table::uniqueN(index_date),
    counts_agree = all(!is.na(match_counts) & match_counts == sum(case == 0L))
  ), by = .(fracture_type, set_id)]
  if (sets[, any(cases != 1L | controls < 1L | controls > 4L |
                 dates != 1L | !counts_agree)]) {
    stop("A matched set has an invalid case count, control count or index date.",
         call. = FALSE)
  }
  matched
}

main <- function() {
  # Read the file paths from the final matching actions listed in project.yaml.
  # The project generator updates that list when the study quarters change.
  actions <- yaml::read_yaml("project.yaml")$actions
  action <- actions$combine_matched_cohort
  dependencies <- action$needs
  if (length(dependencies) == 0L) {
    stop("No final matching actions were declared.", call. = FALSE)
  }
  paths <- vapply(actions[dependencies], function(dependency) {
    dependency$outputs$highly_sensitive$matched_combined
  }, character(1))
  missing <- paths[!file.exists(paths)]
  if (length(missing)) {
    stop("Missing final matching outputs: ", paste(missing, collapse = ", "), call. = FALSE)
  }

  # Preserve 64-bit patient and set IDs across quarters and in the output.
  options(arrow.int64_downcast = FALSE)
  matched <- combine_matched_cohort(paths)
  # The patient-level table is a highly sensitive input for downstream jobs.
  arrow::write_feather(matched, action$outputs$highly_sensitive$matched_cohort)
}

# Run the action when called as a script. Sourcing it exposes the checks for QA.
if (sys.nframe() == 0L) {
  main()
}
