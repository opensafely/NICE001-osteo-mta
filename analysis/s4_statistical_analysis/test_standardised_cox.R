# Optional synthetic regression check. Sourced only in the temporary test copy.
fast_cox <- standardised_cox
standardised_cox <- function(fit, cases, groups) {
  fast_time <- system.time(actual <- fast_cox(fit, cases, groups))[["elapsed"]]
  mortality <- "time_days" %in% names(groups)
  reference_time <- system.time(expected <- vapply(seq_len(nrow(groups)), function(i) {
    g <- groups[i, ]
    t <- if (mortality) g$time_days else 365.25
    if (mortality && t > max(fit$y[,1])) return(NA_real_)
    d <- cases
    if (g$age_group != "Overall") {
      d <- d[d$age_group==g$age_group & d$sex_on_index==g$sex_on_index, , drop=FALSE]
    }
    if (!nrow(d)) return(NA_real_)
    d$index_fracture_indicator <- rep(g$fracture_status, nrow(d))
    chunks <- split(seq_len(nrow(d)), ceiling(seq_len(nrow(d))/256))
    sum(vapply(chunks, function(rows) {
      s <- summary(survival::survfit(fit, newdata=d[rows,,drop=FALSE]),
                   times=t, extend=!mortality)
      stopifnot(length(s$surv)==length(rows))
      sum(1-s$surv)
    }, numeric(1))) / nrow(d)
  }, numeric(1)))[["elapsed"]]
  stopifnot(identical(is.na(expected),is.na(actual)), any(is.finite(actual)))
  delta <- max(abs(actual-expected), na.rm=TRUE)
  if (!is.finite(delta) || delta>1e-10) stop("Prediction mismatch")
  message("PASS Cox comparison, max absolute difference ", delta,
          ", original seconds ", reference_time, ", fast seconds ", fast_time)
  actual
}
