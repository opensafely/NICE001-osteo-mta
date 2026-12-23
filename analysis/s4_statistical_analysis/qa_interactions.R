# Development only. No writes to primary model outputs.
library(tidyverse)
library(survival)
mode <- commandArgs(trailingOnly=TRUE)
stopifnot(length(mode)==1L, mode %in% c("4","5"))
reports <- list()
# Fixed categories only. Do not export condition text or data-derived labels.
fit_check <- function(form, dat, site, outcome, spec, draw=0L) {
  flags_names <- integer()
  flags <- c(possible_infinite=FALSE, nonconvergence=FALSE, singular=FALSE,
             other_warning=FALSE, interaction_warning=FALSE, exposure_warning=FALSE, three_way_warning=FALSE)
  fit <- tryCatch(withCallingHandlers(coxph(form, data=dat),warning=function(w) {
    msg <- tolower(conditionMessage(w))
    hits <- c(grepl("infinite",msg),grepl("did not converge|ran out|iteration limit",msg),
              grepl("singular",msg))
    flags[1:3] <<- flags[1:3] | hits
    if (!any(hits)) flags[4] <<- TRUE
    # survival reports coefficient positions in "before variable ... ;" warnings.
    if (grepl("before variable",msg)) {
      nums <- sub(";.*","",sub(".*before variables? *","",msg))
      flags_names <<- c(flags_names, suppressWarnings(as.integer(strsplit(nums,"[, ]+")[[1]])))
    }
    invokeRestart("muffleWarning")
  }), error=function(e) NULL)
  bad <- is.null(fit)
  alias <- period_only <- nonfinite <- FALSE
  if (!bad) {
    b <- coef(fit)
    alias <- anyNA(b)
    period_only <- alias && all(grepl("^period[^:]+$",names(b)[is.na(b)]))
    nonfinite <- any(is.infinite(b))
    nm <- names(b)[intersect(seq_along(b),flags_names)]
    flags[5] <- any(grepl(":",nm,fixed=TRUE))
    flags["exposure_warning"] <- any(grepl("index_fracture_indicator",nm,fixed=TRUE))
    flags["three_way_warning"] <- any(grepl(":.+:",nm))
  }
  reports[[length(reports)+1L]] <<- data.frame(site=site,outcome=outcome,spec=spec,
    phase=if(draw==0) "original" else "bootstrap", fit_failed=bad,
    as.list(flags),infinite_coef=nonfinite,aliased=alias,only_period_aliased=period_only)
  fit
}
# One row per comparison group, restricted detailed counts. A person can appear
# in both roles. Never add role totals to obtain a distinct overall population.
support <- function(x,site,outcome,ages,periods) {
  stopifnot(!anyNA(x$patient_id),all(x$event %in% 0:1))
  counts <- x %>% transmute(age=as.character(age_group),sex=as.character(sex_on_index),
    role=as.character(index_fracture_indicator),period=as.character(period),
    id=patient_id,event=event) %>%
    group_by(age,sex,role,period) %>%
    summarise(people=n_distinct(id),events=n_distinct(id[event==1]),.groups="drop")
  keys <- expand_grid(age=ages,sex=c("0","1"),role=c("0","1"),period=periods)
  stopifnot(nrow(anti_join(counts,keys,by=names(keys)))==0L)
  left_join(keys,counts,by=names(keys)) %>%
    mutate(site=site,outcome=outcome,people=replace_na(people,0L),
           events=replace_na(events,0L))
}
cells <- list()
if (mode=="4") {
tte_fracture_dataset <- readRDS("output/4_tte_fracture_dataset.rds")

tte_fracture_dataset <- tte_fracture_dataset %>%
  mutate(bmi_on_index = case_when(
    is.na(bmi_on_index) ~ "1",
    bmi_on_index <= 19 ~ "2",
    bmi_on_index > 19 ~ "3"
  ))

tte_fracture_dataset <- tte_fracture_dataset %>%
  mutate(
    alcohol = replace_na(as.character(alcohol), "7"),
    smoking = replace_na(as.character(smoking), "4")
  )

tte_fracture_dataset$age_group <- tte_fracture_dataset$age_group2

fracture_types <- c("hip", "wrist", "vertebral", "humerus")

ages <- c("50-64", "65-99")
sexes <- c("0", "1")
periods <- c("0-12m", ">12m")

formula1 <- Surv(tstart, time, event) ~
  index_fracture_indicator * period +
  age_group + sex_on_index + ethnicity + bmi_on_index +
  corticosteroid_use + rheum_sle + fh_osteoporosis +
  alcohol + smoking + efi + hosp_admissions_5yrs +
  prev_hip_frac + prev_vert_frac + prev_wrist_frac +
  prev_hum_frac + osteo_meds_use

formula2 <- Surv(tstart, time, event) ~
  index_fracture_indicator * period * age_group * sex_on_index +
  ethnicity + bmi_on_index +
  corticosteroid_use + rheum_sle + fh_osteoporosis +
  alcohol + smoking + efi + hosp_admissions_5yrs +
  prev_hip_frac + prev_vert_frac + prev_wrist_frac +
  prev_hum_frac + osteo_meds_use

  saved <- read.csv("output/4_all_fracture_cox_results.csv",stringsAsFactors=FALSE)
  checks <- list()
  # Refit same-site pairs plus the two hip/vertebral cross-site comparisons.
  for (index_type in fracture_types) {
    targets <- if(index_type %in% c("hip","vertebral")) c("hip","vertebral") else index_type
    for (outcome_type in targets) {
      outcome_var <- paste0("tte_fracture_",outcome_type)
      df <- tte_fracture_dataset %>%
        filter(index_fracture_type == index_type) %>%
        select(
          patient_id, index_fracture_indicator, care_home_on_index,
          tte_fracture_time_to_study_exit,
          all_of(outcome_var),
          age_group, sex_on_index, ethnicity, bmi_on_index,
          corticosteroid_use, rheum_sle, fh_osteoporosis,
          alcohol, smoking, efi, hosp_admissions_5yrs,
          prev_hip_frac, prev_vert_frac, prev_wrist_frac,
          prev_hum_frac, osteo_meds_use
        ) %>%
        drop_na() %>%
        mutate(
          across(c(
            age_group, sex_on_index, ethnicity, bmi_on_index,
            corticosteroid_use, rheum_sle, fh_osteoporosis,
            alcohol, smoking, prev_hip_frac, prev_vert_frac,
            prev_wrist_frac, prev_hum_frac, osteo_meds_use,
            index_fracture_indicator
          ), factor),
          time = tte_fracture_time_to_study_exit,
          event = .data[[outcome_var]]
        ) %>%
        filter(time > 0)

      df_split <- survSplit(
        Surv(time, event) ~ .,
        data = df,
        cut = 365,
        start = "tstart",
        episode = "period"
      ) %>%
        mutate(period = factor(period, labels = periods))

      cells[[length(cells)+1L]] <- support(df_split,index_type,outcome_type,ages,periods)
      # The standalone period term is constant within each event risk set.
      # Track its alias separately from aliases affecting exposure contrasts.
      stopifnot(all(df_split$care_home_on_index %in% 0:1))
      for (spec in c("simple","interaction","add_care_home")) {
        form <- if(spec=="simple") formula1 else formula2
        if(spec=="add_care_home") form <- update(form, . ~ . + care_home_on_index)
        fit <- fit_check(form,df_split,index_type,outcome_type,spec)
        label <- if(spec=="simple") "Fracture x period" else "Fracture x period x age x sex"
        rows <- saved[saved$index_fracture_type==index_type &
                      saved$outcome_fracture_type==outcome_type & saved$model==label,]
        stopifnot(nrow(rows)==(if(spec=="simple") 2L else 8L))
        for (j in seq_len(nrow(rows))) {
          r <- rows[j,]
          term_period <- sub("^Fracture vs control: ","",r$term)
          # Reconstruct the contrast directly, without emmeans. All other
          # covariates cancel because they are identical in both new rows.
          ok <- NA
          shifted <- NA
          if (!is.null(fit) && is.finite(r$HR) && r$HR>0 && r$HR!=9999) {
            nd <- df_split[c(1,1),,drop=FALSE]
            nd$period[] <- term_period
            nd$index_fracture_indicator[] <- c("0","1")
            if(spec!="simple") {
              nd$age_group[] <- r$age_group
              nd$sex_on_index[] <- as.character(r$sex_on_index)
            }
            mm <- model.matrix(delete.response(terms(fit)),data=nd,contrasts.arg=fit$contrasts)
            b <- coef(fit)
            stopifnot(all(names(b) %in% colnames(mm)))
            delta <- mm[2,names(b)]-mm[1,names(b)]
            active <- delta!=0
            if(all(is.finite(b[active]))) {
              log_change <- sum(delta[active]*b[active])-log(r$HR)
              if(spec=="add_care_home") shifted <- abs(log_change)>log(1.2) else
                ok <- abs(log_change)<1e-6
            }
          }
          checks[[length(checks)+1L]] <- data.frame(site=index_type,outcome=outcome_type,
            spec=spec,period=term_period,age=if(spec=="simple") "Overall" else r$age_group,
            sex=if(spec=="simple") "Overall" else as.character(r$sex_on_index),
            hr_reproduced=ok,care_home_shift=shifted)
        }
        rm(fit)
      }
    }
  }
  stopifnot(length(checks)==108L)
  write.csv(bind_rows(checks),"output/qa4_contrasts.csv",row.names=FALSE)
} else {
  tte_carehome_dataset <- readRDS("output/5_tte_carehome_dataset.rds")
  ages <- c("50-59","60-69","70-79","80-89","90-99")
formula1 <- Surv(time, event) ~
  index_fracture_indicator + efi + age_group + sex_on_index +
  prev_hip_frac + prev_vert_frac +
  prev_wrist_frac + prev_hum_frac

formula2 <- Surv(time, event) ~
  index_fracture_indicator * age_group * sex_on_index +
  efi + prev_hip_frac + prev_vert_frac +
  prev_wrist_frac + prev_hum_frac

  # Two-way terms only. Diagnostic comparator, never used for reported risks.
  pairwise <- Surv(time,event) ~ (index_fracture_indicator + age_group + sex_on_index)^2 +
    efi + prev_hip_frac + prev_vert_frac + prev_wrist_frac + prev_hum_frac
  set.seed(1123)
  for (index_type in c("hip","vertebral")) {
  df <- tte_carehome_dataset %>%
    filter(index_fracture_type == index_type) %>%
    rename(
      time = all_of(paste0(
        "tte_", index_type, "_carehome_time_to_study_exit"
      )),
      event = all_of(paste0("tte_carehome_", index_type))
    )

    stopifnot(all(df$care_home_on_index==0), !anyNA(df$match_id))
    keep <- complete.cases(df[,all.vars(formula2)])
    x <- df[keep,]
    x$period <- "1y"
    cells[[length(cells)+1L]] <- support(x,index_type,"carehome",ages,"1y")
    ids <- unique(df$match_id)
    set_rows <- split(seq_len(nrow(df)),match(df$match_id,ids))
    for (spec in c("simple","interaction")) {
      form <- if(spec=="simple") formula1 else formula2
      for (b in 0:5) {
        dat <- df
        if (b>0L) {
          sampled <- ids[sample.int(length(ids),length(ids),replace=TRUE)]
          dat <- df[unlist(set_rows[as.character(match(sampled,ids))],use.names=FALSE),,drop=FALSE]
        }
        invisible(fit_check(form,dat,index_type,"carehome",spec,b))
        if (spec=="interaction")
          invisible(fit_check(pairwise,dat,index_type,"carehome","two_way",b))
      }
    }
  }
}
prefix <- paste0("output/qa",mode)
detail <- bind_rows(cells)
write.csv(detail,paste0(prefix,"_counts.csv"),row.names=FALSE)
# One pooled flag across roles, no counts or identification of the smaller arm.
screen <- detail %>% group_by(site,outcome,period,age,sex) %>%
  summarise(support_review=any(events<10 | people-events<10),.groups="drop")
status <- bind_rows(reports) %>% group_by(site,outcome,spec,phase) %>%
  summarise(across(everything(),any),.groups="drop")
stopifnot(nrow(screen)==(if(mode=="4") 48L else 20L),nrow(status)==(if(mode=="4") 18L else 12L))
write.csv(screen,paste0(prefix,"_support_flags.csv"),row.names=FALSE)
write.csv(status,paste0(prefix,"_fit_flags.csv"),row.names=FALSE)
