# Internal only. Count unique people even when a patient appears in two roles.
# Inputs are the actual fit rows and the population used for standardisation.
support_counts <- function(fit_rows, prediction_rows, site, spec, outcome="") {
  stopifnot(!anyNA(fit_rows$patient_id), !anyNA(prediction_rows$patient_id),
            !anyNA(fit_rows$event), all(fit_rows$event %in% 0:1))
  fracture <- nzchar(outcome)
  ages <- if (fracture) c("50-64","65-99") else c("50-59","60-69","70-79","80-89","90-99")
  pick <- function(d, age, sex) {
    if (age == "Overall") return(rep(TRUE,nrow(d)))
    d$age_group == age & as.character(d$sex_on_index) == sex
  }
  count <- function(age,sex,term) {
    i <- pick(fit_rows,age,sex)
    if (fracture) i <- i & as.character(fit_rows$period) == term
    stopifnot(!anyNA(i))
    id <- fit_rows$patient_id[i]
    event <- fit_rows$event[i] == 1
    role <- as.character(fit_rows$index_fracture_indicator[i])
    cases <- prediction_rows$patient_id[pick(prediction_rows,age,sex)]
    n <- function(x) length(unique(x))
    data.frame(site=site,outcome=outcome,model=spec,age=age,sex=sex,period=term,
      people=n(id), event_people=n(id[event]), case_people=n(id[role=="1"]),
      control_people=n(id[role=="0"]), prediction_people=n(cases))
  }
  rows <- list()
  terms <- if (fracture) c("0-12m",">12m") else "all"
  for (term in terms) {
    if (!fracture || spec == "Fracture x period") {
      rows[[length(rows)+1L]] <- count("Overall","Overall",term)
    }
    if (!fracture || spec=="Fracture x period x age x sex") {
      for (a in ages) for (s in c("0","1")) rows[[length(rows)+1L]] <- count(a,s,term)
    }
  }
  do.call(rbind,rows)
}
