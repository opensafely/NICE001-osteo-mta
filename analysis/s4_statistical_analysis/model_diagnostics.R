# No raw condition strings or patient identifiers are stored in the reports.
diagnose_call <- function(expr, state) {
  withCallingHandlers(expr, warning=function(w) {
    msg <- conditionMessage(w)
    key <- if (grepl("infinite|converg|iterations|singular",msg,ignore.case=TRUE)) {
      "fit_warning"
    } else if (grepl("model contains interactions",msg,fixed=TRUE)) {
      "curve_warning"
    } else "other_warning"
    state[[key]] <- state[[key]] + 1L
    # Avoid thousands of copies of the same baseline curve warning.
    if (key=="curve_warning") tryInvokeRestart("muffleWarning")
  }, error=function(e) {state$errors <- state$errors + 1L})
}

new_state <- function() {
  x <- new.env(parent=emptyenv())
  for (k in c("fit_warning","curve_warning","other_warning","errors")) x[[k]] <- 0L
  x
}

record_fit <- function(expr, state, recover=FALSE) {
  force(state)
  fit <- if (recover) tryCatch(diagnose_call(expr, state),error=function(e) NULL) else diagnose_call(expr, state)
  state$unavailable <- is.null(fit)
  state$aliased <- if (is.null(fit)) NA_integer_ else sum(is.na(coef(fit)))
  state$infinite <- if (is.null(fit)) FALSE else any(is.infinite(coef(fit)))
  fit
}

report_draws <- function(states, site, spec, ci, estimates) {
  get_int <- function(k) vapply(states,function(z) as.integer(z[[k]]),integer(1))
  v <- cbind(ci,estimates)
  stopifnot(length(states)==ncol(v))
  data.frame(site=site, model=spec, draw=seq_along(states)-1L,
    fit_failed=get_int("unavailable"), fit_warning=get_int("fit_warning"),
    infinite=get_int("infinite"), aliased=get_int("aliased"),
    curve_warning=get_int("curve_warning"), other_warning=get_int("other_warning"),
    errors=get_int("errors"), invalid_predictions=colSums(!is.finite(v) | v<0 | v>1))
}

write_diagnostics <- function(rows, prefix) {
  all <- do.call(rbind,rows)
  stopifnot(!anyDuplicated(all[c("site","model","draw")]))
  write.csv(all,paste0(prefix,"_draw_diagnostics.csv"),row.names=FALSE)
  # Fixed model/phase status indicators only. No event counts, estimates or IDs.
  phase <- ifelse(all$draw==0,"original","bootstrap")
  flags <- lapply(split(all,list(all$site,all$model,phase),drop=TRUE),function(z) {
    data.frame(site=z$site[1],model=z$model[1],
      phase=if(z$draw[1]==0) "original" else "bootstrap",
      fit_failed=any(z$fit_failed>0), fit_warning=any(z$fit_warning>0),
      infinite=any(z$infinite>0), aliased=any(z$aliased>0,na.rm=TRUE),
      curve_warning=any(z$curve_warning>0),other_warning=any(z$other_warning>0),
      errors=any(z$errors>0),invalid_predictions=any(z$invalid_predictions>0))
  })
  status_dir <- file.path(dirname(prefix), "qa/diagnostics")
  dir.create(status_dir, recursive=TRUE, showWarnings=FALSE)
  write.csv(do.call(rbind,flags),
            file.path(status_dir,paste0(basename(prefix),"_model_status.csv")),row.names=FALSE)
}
