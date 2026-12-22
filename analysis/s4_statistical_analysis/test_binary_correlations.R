source("analysis/s4_statistical_analysis/2_data_checking.R")
a <- bit64::as.integer64(c(0, 0, 1, 1))
b <- bit64::as.integer64(c(0, 1, 0, 1))
x <- data.frame(a, b, a, 1 - as.numeric(a), b, a, b, a)
names(x) <- correlation_fields
stopifnot(inherits(x[[1]], "integer64"))
out <- do.call(rbind, lapply(names(fracture_dates), function(s) binary_correlations(x, s)))
stopifnot(nrow(out) == 112L, !anyDuplicated(out[1:3]), !anyNA(out),
          all(out$pearson_r[1:3] == c(0, 1, -1)),
          all(out$strong_corr_flag[1:3] == c(FALSE, TRUE, TRUE)))
x[[1]] <- 0
x[[2]] <- c(0, 1, NA, 1)
bad <- binary_correlations(x, "hip")
stopifnot(bad$col1_status[1] == "constant", bad$col2_status[1] == "missing",
          sum(is.na(bad$pearson_r)) == 13L, sum(is.na(bad$strong_corr_flag)) == 13L)
x[[1]] <- 2
stopifnot(inherits(try(binary_correlations(x, "hip"), silent = TRUE), "try-error"))
cat("PASS - 112 pairs, integer64 conversion, signed correlations and invalid inputs\n")
