# Each patient contributes once to each breakdown. The input covers hospital
# candidate-date overflow, and the flags refer to the first 15 hospital dates.
summarise_vertebral_overflow <- function(input) {
  dates <- 1:15
  count_flag <- function(suffix) {
    columns <- paste0("candidate_vertebral_hospital_", dates, "_", suffix)
    flags <- lapply(input[columns], function(column) {
      flags <- toupper(as.character(column))
      if (!all(flags %in% c("TRUE", "FALSE", "T", "F", "1", "0"))) {
        stop("Missing or invalid overflow QA flag for ", suffix, call. = FALSE)
      }
      flags %in% c("TRUE", "T", "1")
    })
    rowSums(as.data.frame(flags))
  }

  primary <- count_flag("has_primary_vertebral_code")
  unknown <- count_flag("unknown_diagnosis_position")
  history <- count_flag("passes_6m_rule")
  eligible <- count_flag("is_eligible_index")

  # Suppress the whole breakdown when a small cell could be recovered
  # from the other categories and the overflow total already shown in Airlock.
  breakdown <- function(check, counts) {
    values <- if (any(counts > 0 & counts <= 7)) {
      rep("[REDACTED]", length(counts))
    } else {
      as.character(5 * floor((counts + 2) / 5))
    }
    data.frame(check, category = names(counts), patients = values)
  }
  date_counts <- function(counts) {
    c("No dates" = sum(counts == 0L), "One date" = sum(counts == 1L),
      "Two or more dates" = sum(counts >= 2L))
  }

  rbind(
    breakdown("Diagnosis position across the first 15 hospital dates", c(
      "Primary diagnosis on all 15 dates" = sum(primary == 15L),
      "Primary diagnosis on some dates" = sum(primary > 0L & primary < 15L & unknown == 0L),
      "Additional diagnosis only" = sum(primary == 0L & unknown == 0L),
      "At least one date with uncertain diagnosis position" = sum(unknown > 0L)
    )),
    breakdown("Dates passing the six-month fracture-history check", date_counts(history)),
    breakdown("Dates passing all index eligibility checks", date_counts(eligible))
  )
}

if (sys.nframe() == 0L) {
  inputs <- read.csv("output/vertebral_overflow_qa_inputs.csv.gz")
  write.csv(summarise_vertebral_overflow(inputs),
            "output/vertebral_overflow_qa_sdc.csv", row.names = FALSE)
}
