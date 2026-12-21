source("analysis/s4_statistical_analysis/1_data_preparation.R")
for (f in list.files("analysis/s4_statistical_analysis",pattern="[.]R$",full.names=TRUE)) parse(file=f)
x <- data.frame(index_fracture_type="hip", match_id=rep(1:5,c(3,3,2,2,2)),
 patient_id=as.character(1:12), index_fracture_indicator=c(1,0,0,1,0,0,1,0,1,0,1,0),
 age=c(50,47,50,99,102,99,100,99,50,49,64,65), sex_on_index=1,
 index_date=as.Date("2020-03-01"),gp_practice_on_index="p",care_home_on_index=0)
r <- model_groups(x)
stopifnot(identical(r$data$patient_id,as.character(c(1:6,9:12))),
  identical(r$data$age_group,rep(c("50-59","90-99","50-59","60-69"),c(3,3,2,2))),
  identical(tail(r$data$age_group2,2),c("50-64","65-99")),
  r$audit$cases_out==4, r$audit$controls_out==6,
  r$audit$controls_under_50==2, r$audit$controls_over_99==1,
  r$audit$strict_cases_losing_some==2, r$audit$strict_cases_losing_all==1,
  r$audit$strict_controls_out==3, r$audit$strict_cases_out==3,
  r$audit$cases_ineligible==1)
bad <- x
bad$age[2] <- 46
stopifnot(inherits(try(model_groups(bad),silent=TRUE),"try-error"))
x$age[1:3] <- c(70,67,73)
stopifnot(model_groups(x)$audit$controls_out==6)
cat("PASS R parsing and matched-set eligibility fixtures\n")
# Bootstrap duplicates must repeat all members in draw order.
ids <- c("009","102","999")
keys <- ids[c(2,1,1,3,2,3)]
draw <- ids[c(1,3,1)]
set_rows <- split(seq_along(keys), match(keys, ids))
stopifnot(identical(unlist(set_rows[as.character(match(draw, ids))],use.names=FALSE),
                    unlist(lapply(draw, function(i) which(keys==i)), use.names=FALSE)))
cat("PASS repeated matched-set draws\n")
