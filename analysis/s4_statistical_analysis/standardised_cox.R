# Scripts 5 and 6 only. Unstratified, fixed-covariate, right-censored Cox models.
# Use one reference curve per fit. The difference in linear predictors cancels
# centring. Average individual risks over the original cases, even on resamples.
standardised_cox <- function(fit, cases, groups) {
  if (attr(fit$y, "type") != "right" || !is.null(fit$strata) ||
      !is.null(fit$offset) || !nrow(cases)) stop("Unsupported Cox prediction input")
  mortality <- "time_days" %in% names(groups)
  times <- if (mortality) groups$time_days else rep(365.25, nrow(groups))
  ans <- rep(NA_real_, nrow(groups))
  ref <- cases[1L, , drop=FALSE]
  curve <- survival::survfit(fit, newdata=ref, se.fit=FALSE)
  stopifnot(length(curve$time)>0L, length(curve$cumhaz)==length(curve$time))
  # Right-continuous step function. Script 5 extends follow-up, script 6 does not.
  h <- c(0, as.numeric(curve$cumhaz))[1L + findInterval(times, curve$time)]
  if (mortality) h[times > max(curve$time)] <- NA_real_
  lp <- function(d) {
    v <- as.numeric(stats::predict(fit, newdata=d, type="lp", na.action=na.pass))
    if (length(v)!=nrow(d) || any(!is.finite(v))) stop("Invalid linear predictors")
    v
  }
  anchor <- lp(ref)
  for (status in c(0,1)) {
    cases$index_fracture_indicator <- rep(status, nrow(cases))
    rr <- exp(lp(cases) - anchor)
    if (any(!is.finite(rr)) || any(rr<=0)) stop("Invalid relative risks")
    for (i in which(groups$fracture_status==status & is.finite(h))) {
      overall <- groups$age_group[i]=="Overall"
      take <- if (overall) TRUE else
        cases$age_group==groups$age_group[i] &
        as.character(cases$sex_on_index)==groups$sex_on_index[i]
      if (any(take)) ans[i] <- mean(-expm1(-h[i] * rr[take]))
    }
  }
  ans
}
