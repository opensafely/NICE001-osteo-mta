# Internal unrounded baseline summaries, adapted from statistical-analysis 38ff9a2.
# Each matched row contributes once. Do not release this file as it stands.
source("analysis/s4_statistical_analysis/0_column_descs.R")

describe_baseline <- function(df) {
  check_input(df[setdiff(names(df), derived)])
  if (!identical(df$age, as.numeric(df$age_on_index))) stop("Age differs from source")
  continuous <- c("age", "bmi_on_index", "efi", "hosp_admissions_5yrs")
  binary <- c("sex_on_index", "care_home_on_index", "corticosteroid_use",
              "rheum_sle", "fh_osteoporosis")
  categorical <- c("ethnicity", "smoking", "alcohol")
  # Keep the same levels for all groups, including categories absent in a group.
  categories <- lapply(df[categorical], function(x) sort(unique(as.character(x)), na.last = NA))
  result <- list()
  for (site in c("hip", "wrist", "humerus", "vertebral")) {
    for (role in 0:1) {
      take <- df$index_fracture_type == site & as.numeric(df$index_fracture_indicator) == role
      total <- sum(take)
      if (!total) stop("Empty cohort/role: ", site, "/", role)
      for (field in c(continuous, binary, categorical)) {
        x <- df[[field]][take]
        y <- x[!is.na(x)]
        n <- length(y)
        level <- NA_character_
        count <- pct <- avg <- spread <- NA_real_
        if (field %in% continuous) {
          if (n) avg <- mean(as.numeric(y))
          if (n > 1) spread <- sd(as.numeric(y))
        } else if (field %in% binary) {
          level <- if (field == "sex_on_index") "female" else "1"
          count <- sum(as.numeric(y) == 1)
        } else {
          level <- categories[[field]]
          if (!length(level)) {
            level <- NA_character_
          } else {
            count <- tabulate(match(as.character(y), level), nbins = length(level))
            stopifnot(sum(count) == n)
          }
        }
        if (n) pct <- 100 * count / n
        result[[length(result) + 1L]] <- data.frame(
          cohort = site, role = if (role == 1) "cases" else "controls",
          variable = field, category = level, total = total, nonmissing = n,
          missing = total - n, missing_pct = 100 * (total - n) / total,
          count = count, percent_nonmissing = pct, mean = avg, sd = spread)
      }
    }
  }
  do.call(rbind, result)
}

run_descriptives <- function(folder = "output") {
  stopifnot(requireNamespace("bit64", quietly = TRUE))
  old <- options(arrow.int64_downcast = FALSE)
  on.exit(options(old))
  df <- as.data.frame(arrow::read_feather(file.path(folder, "statistical_input.arrow")))
  write.csv(describe_baseline(df), file.path(folder, "3_descriptive_results.csv"),
            row.names = FALSE, na = "")
}
if (sys.nframe() == 0L) run_descriptives()
