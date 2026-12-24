# Local only. Reuse the existing synthetic runner and inspect its temporary files.
source("analysis/s4_statistical_analysis/model_diagnostics.R")
mock <- new_state()
fit <- suppressWarnings(record_fit({
  warning("beta may be infinite")
  list(coefficients=c(1,NA_real_))
},mock))
stopifnot(mock$fit_warning==1L,mock$aliased==1L,!mock$unavailable)
broken <- new_state()
stopifnot(is.null(record_fit(stop("fixture"),broken,recover=TRUE)),
          broken$unavailable, broken$errors==1L)
diagnose_call(warning("model contains interactions"),mock)
stopifnot(mock$curve_warning==1L)
cat("PASS warning classification and failed fit fixture\n")

check_draw_outputs <- function() {
  for (id in c("5","6","6a")) {
    draws <- read.csv(paste0("output/",id,"_draw_diagnostics.csv"))
    status <- read.csv(paste0("output/qa/diagnostics/",id,"_model_status.csv"))
    stopifnot(nrow(draws)==12L, nrow(status)==8L,
              all(table(draws$site,draws$model,draws$draw)==1L),
              setequal(draws$draw,0:2),
              setequal(status$phase,c("original","bootstrap")))
    cat("Script",id,"curve warning count",sum(draws$curve_warning),"\n")
    flagged <- with(draws,fit_warning>0 | fit_failed>0 | errors>0 | infinite>0 |
                          other_warning>0 | invalid_predictions>0 | (!is.na(aliased) & aliased>0))
    if (any(flagged)) print(draws[flagged,],row.names=FALSE)
    cat("PASS diagnostic files for",id,". Inspect flagged draws above.\n")
  }
}

# Insert the inspection before main() cleans up. No production files are modified.
runner <- readLines("test_stage4_pipeline.R",warn=FALSE)
at <- grep("^  bad <- character",runner)
stopifnot(length(at)==1L)
runner <- append(runner,"  check_draw_outputs()",after=at-1L)
eval(parse(text=runner),envir=new.env(parent=globalenv()))
