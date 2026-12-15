# Adapted from statistical-analysis (38ff9a2), script 1. Run from project root.
source("analysis/s4_statistical_analysis/0_column_descs.R")

prepare_input <- function(x) {
  check_input(x)
  # Stage 3 supplies attained age. Leave all original columns and rows intact.
  x$age <- as.numeric(x$age_on_index)
  # Descriptive QA only. Defer the modelling age_group until the team decides
  # how to handle people outside the original two bands.
  x$age_band_qa <- as.character(cut(x$age, breaks = c(-Inf, 50, 65, 100, Inf),
                                    labels = c("under_50", "50-64", "65-99", "100_plus"),
                                    right = FALSE))
  x
}

run_preparation <- function(folder = "output") {
  stopifnot(requireNamespace("bit64", quietly = TRUE))
  old <- options(arrow.int64_downcast = FALSE)
  on.exit(options(old))
  x <- as.data.frame(arrow::read_feather(file.path(folder, "df_for_stats.arrow")))
  prepared <- prepare_input(x)
  schema <- rbind(describe_fields(x, "input"), describe_fields(prepared, "prepared"))
  arrow::write_feather(prepared, file.path(folder, "statistical_input.arrow"),
                       compression = "zstd")
  write.csv(schema, file.path(folder, "statistical_input_schema.csv"), row.names = FALSE)
}

if (sys.nframe() == 0L) run_preparation()
