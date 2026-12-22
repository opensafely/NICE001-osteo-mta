# Adapted from statistical-analysis (38ff9a2), script 0.
# Sourced by script 1. Export only names, positions and classes for known fields.
id_fields <- c("patient_id", "match_id", "gp_practice_on_index")
date_fields <- c("index_date", "study_end", "subsequent_death",
                 "subsequent_care_home_admission", "subsequent_registration_end",
                 "subsequent_hip_frac_date", "subsequent_vert_frac_date",
                 "subsequent_wrist_frac_date", "subsequent_hum_frac_date")
binary_fields <- c("index_fracture_indicator", "sex_on_index", "care_home_on_index",
                   "corticosteroid_use", "rheum_sle", "fh_osteoporosis", "prev_hip_frac",
                   "prev_vert_frac", "prev_wrist_frac", "prev_hum_frac", "osteo_meds_use")
number_fields <- c("age_on_index", "bmi_on_index", "efi", "hosp_admissions_5yrs")
text_fields <- c("index_fracture_type", "ethnicity", "smoking", "alcohol")
required <- c(id_fields, date_fields, binary_fields, number_fields, text_fields)
optional <- c("dob", "efi_calc_cat", "latest_frailty_recorded",
              "latest_efi_recorded", "latest_efi_recorded_cat")
derived <- c("age", "age_group", "age_group2")

check_input <- function(x) {
  if (!nrow(x)) stop("Empty statistical input")
  if (anyDuplicated(names(x))) stop("Duplicate column names")
  missing <- setdiff(required, names(x))
  if (length(missing)) stop("Missing fields: ", paste(missing, collapse = ", "))
  if (any(derived %in% names(x))) stop("Derived field already present")
  for (f in id_fields) {
    z <- x[[f]]
    # Never convert floating-point identifiers back to text after precision loss.
    if (!(inherits(z, "integer64") || is.integer(z) || is.character(z)) ||
        is.factor(z) || anyNA(z) || (is.character(z) && any(!nzchar(trimws(z))))) {
      stop("Unsafe or missing identifier: ", f)
    }
  }
  for (f in intersect(c(date_fields, "dob"), names(x))) {
    if (!inherits(x[[f]], "Date")) stop("Expected Date: ", f)
  }
  if (anyNA(x$index_date) || anyNA(x$study_end) || any(x$index_date > x$study_end)) {
    stop("Invalid index or study end")
  }
  for (f in text_fields) {
    if (!is.character(x[[f]]) && !is.factor(x[[f]])) stop("Expected category: ", f)
  }
  if (!all(x$index_fracture_type %in% c("hip", "wrist", "vertebral", "humerus"))) {
    stop("Unexpected fracture label")
  }
  for (f in c(number_fields, binary_fields)) {
    z <- x[[f]]
    if (!(is.numeric(z) || inherits(z, "integer64") ||
          (f %in% binary_fields && is.logical(z)))) stop("Expected numeric field: ", f)
    v <- as.numeric(z)
    if (any(!is.na(v) & !is.finite(v))) stop("Non-finite value: ", f)
    if (f %in% binary_fields && any(!is.na(v) & !v %in% 0:1)) stop("Invalid binary: ", f)
  }
  a <- as.numeric(x$age_on_index)
  if (anyNA(a) || any(a < 0 | a != floor(a))) stop("Invalid age on index")
  if (anyNA(x$index_fracture_indicator) || anyNA(x$sex_on_index)) stop("Missing role or sex")
  invisible(TRUE)
}

describe_fields <- function(x, stage) {
  fields <- intersect(names(x), c(required, optional, derived))
  data.frame(stage = stage, col_name = fields, col_index = match(fields, names(x)),
             col_class = vapply(x[fields], function(z) paste(class(z), collapse = "/"),
                                character(1)), row.names = NULL)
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
