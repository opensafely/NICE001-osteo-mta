# Interim integration population. Stage 3 supplies sex-eligible matched rows.
source("analysis/s4_statistical_analysis/0_column_descs.R")

model_groups <- function(x) {
  stopifnot(length(unique(x$index_fracture_type)) == 1L)
  k <- map_sets(x)
  ok <- x$age[k$a] %in% 50:99
  if (!any(ok)) stop("No eligible cases in site")
  keep <- logical(nrow(x))
  keep[k$a] <- ok
  keep[k$b] <- ok[k$pos]
  z <- x[keep, , drop = FALSE]
  # Independently verify exact membership by eligible match ID, including
  # controls outside 50-99. A set with fewer than four controls can be intact.
  eligible_ids <- as.character(x$match_id[k$a[ok]])
  expected <- which(as.character(x$match_id) %in% eligible_ids)
  if (!identical(as.character(z$patient_id), as.character(x$patient_id[expected])) ||
      !identical(as.character(z$match_id), as.character(x$match_id[expected])))
    stop("Retained members differ from eligible matched sets")
  # Use each person's own attained age. The outer labels denote case ages.
  # Control ranges are 47-59 and 90-102 (47-64 and 65-102 for fracture).
  z$age_group <- as.character(cut(z$age, c(47,60,70,80,90,103), right=FALSE,
    labels=c("50-59","60-69","70-79","80-89","90-99")))
  z$age_group2 <- ifelse(z$age < 65, "50-64", "65-99")
  stopifnot(!anyNA(z$age_group), !anyNA(z$age_group2))
  # Counterfactual exclusions only. No control is replaced or removed for age.
  controls <- x$age[k$b]
  strict <- controls %in% 50:99
  left <- tabulate(k$pos[strict], nbins=length(ok))
  audit <- data.frame(site=as.character(x$index_fracture_type[1]),
    cases_in=length(ok), controls_in=length(controls),
    cases_ineligible=sum(!ok), controls_in_dropped_sets=sum(!ok[k$pos]),
    cases_out=sum(ok), controls_out=sum(ok[k$pos]),
    controls_under_50=sum(ok[k$pos] & controls < 50),
    controls_over_99=sum(ok[k$pos] & controls > 99),
    strict_cases_losing_some=sum(ok & left > 0 & left < k$size),
    strict_cases_losing_all=sum(ok & left == 0),
    strict_cases_out=sum(ok & left > 0), strict_controls_out=sum(left[ok]))
  stopifnot(nrow(z) == audit$cases_out + audit$controls_out,
            audit$controls_out == audit$strict_controls_out +
              audit$controls_under_50 + audit$controls_over_99)
  list(data=z, audit=audit)
}

run_preparation <- function(folder="output") {
  stopifnot(requireNamespace("bit64", quietly=TRUE))
  old <- options(arrow.int64_downcast=FALSE)
  on.exit(options(old))
  x <- as.data.frame(arrow::read_feather(file.path(folder,"df_for_stats.arrow")))
  check_input(x)
  schema <- describe_fields(x,"input")
  for (f in id_fields) x[[f]] <- as.character(x[[f]])
  for (f in c(number_fields,binary_fields)) x[[f]] <- as.numeric(x[[f]])
  x$age <- x$age_on_index
  parts <- lapply(c("hip","wrist","vertebral","humerus"), function(site)
    model_groups(x[x$index_fracture_type == site, , drop=FALSE]))
  y <- do.call(rbind, lapply(parts, "[[", "data"))
  write.csv(do.call(rbind, lapply(parts, "[[", "audit")),
    file.path(folder,"model_eligibility_audit.csv"), row.names=FALSE)
  qa_dir <- file.path(folder, "qa/statistical")
  dir.create(qa_dir, recursive=TRUE, showWarnings=FALSE)
  write.csv(rbind(schema,describe_fields(y,"prepared")),
    file.path(qa_dir,"statistical_input_schema.csv"),row.names=FALSE)
  arrow::write_feather(y,file.path(folder,"statistical_input.arrow"),compression="zstd")
}

if (sys.nframe() == 0L) run_preparation()
