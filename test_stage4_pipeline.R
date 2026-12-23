# From the repository root: opensafely exec r:v3 Rscript test_stage4_pipeline.R
# Uses only generated rows. No reads or writes to the repository output directory.
main <- function() {
  src <- "analysis/s4_statistical_analysis"
  root <- tempfile("synthetic_stage4_")
  dest <- file.path(root,src)
  stopifnot(dir.create(dest,recursive=TRUE))
  files <- list.files(src,pattern="[.]R$",full.names=TRUE)
  stopifnot(length(files)>0,all(file.copy(files,dest)))
  old <- setwd(root)
  on.exit({setwd(old); unlink(root,recursive=TRUE)},add=TRUE)
  dir.create("output")
  for (p in c("arrow","bit64","lubridate","tidyverse","survival","emmeans","knitr","gtsummary","broom")) {
    if (!requireNamespace(p,quietly=TRUE)) stop("Package unavailable in r:v3: ",p)
  }
  models <- list.files(src,pattern="^(5|6|6a)_.*modelling_all[.]R$",full.names=TRUE)
  stopifnot(length(models)==3L)
  for (f in models) {
    s <- readLines(f,warn=FALSE)
    ix <- grep("^B <- if .*1000L *$",s)
    stopifnot(length(ix)==1L)
    s[ix] <- "B <- 2L"
    if ("--compare-cox" %in% commandArgs(trailingOnly=TRUE) &&
        grepl("^[56]_",basename(f))) {
      ix <- grep("standardised_cox.R",s,fixed=TRUE)
      stopifnot(length(ix)==1L)
      s <- append(s, 'source("analysis/s4_statistical_analysis/test_standardised_cox.R")', after=ix)
    }
    writeLines(s,f)
  }
  set.seed(2101)
  # Each site has 1,200 sets of one case and two controls, plus an ineligible set.
  # Reuse set numbers across sites to check site-specific matching.
  fixture <- function(site) {
    m <- 1201L
    n <- m*3L
    rep3 <- function(v) rep(v,each=3L)
    flag <- function() rbinom(n,1,.3)
    id <- rep3(seq_len(m))
    role <- rep(c(1L,0L,0L),m)
    age <- rep3(c(rep(c(50,64,75,85,99),240),100)) + rep(c(0,-3,3),m)
    date <- as.Date("2018-01-01")
    event <- function(prob,lo,hi) date + ifelse(runif(n)<prob,sample(lo:hi,n,TRUE),NA_integer_)
    data.frame(patient_id=paste0(site,seq_len(n)),match_id=as.character(id),
      gp_practice_on_index=as.character(id %% 100),index_fracture_type=site,
      age_on_index=age,sex_on_index=rep3(seq_len(m) %% 2),
      care_home_on_index=as.integer(id %% 50 == 0),index_date=date,study_end=date+2350,
      index_fracture_indicator=role,ethnicity=sample(c("White","Other"),n,TRUE),
      bmi_on_index=sample(c(18,24,26,NA_real_),n,TRUE),
      alcohol=sample(c("none","light (1-2 units/day)",NA_character_),n,TRUE),
      smoking=sample(c("never","current",NA_character_),n,TRUE),
      efi=sample(0:20,n,TRUE)/36,hosp_admissions_5yrs=rpois(n,2),
      corticosteroid_use=flag(),rheum_sle=flag(),fh_osteoporosis=flag(),
      prev_hip_frac=flag(),prev_vert_frac=flag(),prev_wrist_frac=flag(),
      prev_hum_frac=flag(),osteo_meds_use=flag(),
      subsequent_death=event(.62,1,2230),
      subsequent_registration_end=event(.1,30,2210),
      subsequent_care_home_admission=event(.3,1,360),
      subsequent_hip_frac_date=event(.24,190,990),
      subsequent_vert_frac_date=event(.24,190,990),
      subsequent_hum_frac_date=event(.24,190,990),
      subsequent_wrist_frac_date=event(.24,190,990),stringsAsFactors=FALSE)
  }
  x <- do.call(rbind,lapply(c("hip","vertebral","wrist","humerus"),fixture))
  arrow::write_feather(x,"output/df_for_stats.arrow")
  cat("Synthetic matched rows:",nrow(x),"\n")
  csv <- function(name) read.csv(file.path("output",name),stringsAsFactors=FALSE)
  run <- function(script,outputs=character()) {
    cat("\nRUN",script,"\n")
    rc <- system2(file.path(R.home("bin"),"Rscript"),c("--vanilla",file.path(src,script)))
    if (rc != 0L) stop("Script failed: ",script)
    for (p in outputs) {
      if (!file.exists(p) || file.size(p)==0) stop("Missing or empty: ",p)
      if (grepl("[.]csv$",p) && !nrow(read.csv(p))) stop("No rows: ",p)
    }
    cat("PASS execution and output files:",script,"\n")
  }
  run("test_model_input.R")
  run("1_data_preparation.R",c("output/statistical_input.arrow","output/model_eligibility_audit.csv","output/statistical_input_schema.csv"))
  a <- csv("model_eligibility_audit.csv")
  stopifnot(nrow(a)==4,all(a$cases_out==1200),all(a$controls_out==2400),
    all(a$cases_ineligible==1),all(a$controls_under_50==240),
    all(a$controls_over_99==240),all(a$strict_cases_losing_all==0),
    all(a$strict_cases_losing_some==480),all(a$strict_controls_out==1920))
  y <- arrow::read_feather("output/statistical_input.arrow")
  stopifnot(nrow(y)==14400, sum(is.na(y$alcohol))>0,
    all(y$age_group[y$age==102]=="90-99"), all(y$age_group[y$age==47]=="50-59"))
  cat("PASS eligibility audit and Arrow handover\n")
  run("2_data_checking.R",c("output/statistical_input_checks.csv"))
  run("3_descriptive_results.R",c("output/3_descriptive_results.csv"))
  run("4_tte_fracture_descs.R",c("output/4_tte_descriptives.csv","output/1_summary_v4.csv","output/4_tte_fracture_dataset.rds"))
  run("4_tte_fracture_modelling_all.R",c("output/4_all_fracture_cox_results.csv","output/4_all_fracture_cox_model_stats.csv"))
  run("5_tte_carehome_descs.R",c("output/5_tte_descriptives.csv","output/5_tte_carehome_dataset.rds"))
  ca <- csv("5_eligibility_audit.csv")
  ch <- readRDS("output/5_tte_carehome_dataset.rds")
  stopifnot(nrow(ca)==2, all(ca$cases_excluded==24), all(ca$controls_excluded==48),
            nrow(ch)==7056, all(ch$care_home_on_index==0))
  run("5_tte_carehome_modelling_all.R",c("output/5_all_carehome_cox_results.csv","output/5_all_carehome_cox_model_stats.csv","output/5_bootstrap_audit.csv"))
  if ("--qa-interactions" %in% commandArgs(trailingOnly=TRUE)) {
    for (i in c("4","5")) {
      rc <- system2(file.path(R.home("bin"),"Rscript"),
                    c("--vanilla",file.path(src,"qa_interactions.R"),i))
      stopifnot(rc==0L)
      f <- csv(paste0("qa",i,"_fit_flags.csv"))
      z <- csv(paste0("qa",i,"_support_flags.csv"))
      stopifnot(!any(f$fit_failed),is.logical(z$support_review),
                !anyNA(z$support_review), !any(c("people","events","patient_id") %in% names(z)))
    }
    z <- csv("qa4_contrasts.csv")
    ref <- z$spec!="add_care_home"
    stopifnot(sum(ref)==60L,all(z$hr_reproduced[ref]),
              sum(!ref)==48L,!anyNA(z$care_home_shift[!ref]))
    cat("PASS interaction QA and all 60 reference contrasts\n")
    return(invisible(NULL))
  }
  run("6_tte_death_descs.R",c("output/6_tte_descriptives.csv","output/6_tte_death_dataset.rds"))
  run("6_tte_death_modelling_all.R",c("output/6_all_death_cox_results.csv","output/6_all_death_cox_model_stats.csv","output/6_bootstrap_audit.csv"))
  run("6a_tte_death_modelling_all.R",c("output/6a_all_death_cox_results.csv","output/6a_all_death_cox_model_stats.csv","output/6a_bootstrap_audit.csv"))
  run("7_tte_death_crude.R",c("output/7_all_death_km_results.csv","output/7_all_death_km_patient_stats.csv"))
  bad <- character()
  for (i in c("4","5","6","6a","7")) {
    f <- list.files("output",pattern=paste0("^",i,"_all_.*_results[.]csv$"))
    stopifnot(length(f)==1L)
    z <- csv(f)
    expected <- c("4"=160,"5"=44,"6"=132,"6a"=132,"7"=66)[[i]]
    keys <- switch(i,"4"=6,"5"=4,"6"=5,"6a"=5,"7"=4)
    stopifnot(nrow(z)==expected,!anyDuplicated(z[seq_len(keys)]))
    if (i=="4") {
      v <- as.matrix(z[c("HR","lower95","upper95")])
      invalid <- sum(!is.finite(v)|v==9999|v<=0)
    } else {
      v <- as.matrix(z[c("ci_no_fracture_0","ci_fracture_1")])
      invalid <- sum(!is.finite(v)|v<0|v>1)
    }
    cat(f,nrow(z),"rows, flagged estimate cells:",invalid,"\n")
    if (invalid) bad <- c(bad,i)
    if (i %in% c("5","6","6a")) {
      a <- csv(paste0(i,"_bootstrap_audit.csv"))
      stopifnot(all(a$requested==2),nrow(a)==2*expected)
      failures <- sum(!a$point_ok|a$finite!=2)
      cat("Incomplete predictions:",failures,"\n")
      if (failures) bad <- c(bad,i)
    }
  }
  if (length(bad)) stop("Review estimates for scripts ",paste(unique(bad),collapse=", "))
  cat("PASS Stage 4 synthetic smoke test. Two draws only. Review warnings separately.\n")
}
main()
