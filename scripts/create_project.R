# Generate the quarterly matching actions in project.yaml from the study schedule.
# Run from the repository root with Rscript scripts/create_project.R.
# The yaml package is required locally.
main <- function() {
  args <- commandArgs(trailingOnly = TRUE)
  if (length(args) && !identical(args, "--check")) {
    stop("Usage: Rscript scripts/create_project.R [--check]", call. = FALSE)
  }
  check_only <- identical(args, "--check")
  project_path <- "project.yaml"
  hip_dir <- file.path("analysis", "s2_matching", "hip")

  study_start <- as.Date("2019-03-01")
  study_end <- as.Date("2026-01-31")
  # Partial COVID exclusion periods are handled by cohort selection.
  excluded_quarters <- as.Date(c("2020-10-01", "2021-01-01", "2021-07-01"))
  start_month <- 1L + 3L * ((as.integer(format(study_start, "%m")) - 1L) %/% 3L)
  first_anchor <- as.Date(sprintf("%s-%02d-01", format(study_start, "%Y"), start_month))
  anchors <- seq(first_anchor, study_end, by = "3 months")
  starts <- anchors[!anchors %in% excluded_quarters]

  project <- readLines(project_path, warn = FALSE)
  begin <- which(project == "  # BEGIN generated quarterly matching actions")
  end <- which(project == "  # END generated quarterly matching actions")
  if (length(begin) != 1 || length(end) != 1 || begin >= end) {
    stop("Expected one generated quarterly matching section in project.yaml.", call. = FALSE)
  }

  before <- head(project, begin)
  after <- project[seq.int(end, length(project))]
  base <- yaml::yaml.load(paste(c(before, after), collapse = "\n"))
  template <- paste(readLines(file.path(hip_dir, "hip_matching_quarter.template.yaml")),
                    collapse = "\n")
  config_template <- readLines(file.path(hip_dir, "matching_config_hip.template.json"))
  periods <- format(starts, "quarter_%Y_%m_%d")
  blocks <- list()
  configs <- list()
  actions <- list()

  fracture_types <- c("hip", "wrist", "vertebral", "prox_humerus")
  for (fracture_type in fracture_types) {
    case_input_action <- paste0("generate_", fracture_type, "_case_matching_attributes")
    config_dir <- file.path("analysis", "s2_matching", fracture_type)
    python_args <- paste0(" --fracture-type ", fracture_type)
    if (fracture_type == "hip") {
      # Hip already has index-date attributes in its selected case file.
      case_input_action <- "select_hip_index_event"
      config_dir <- file.path(config_dir, "2024")
      python_args <- ""
      ehrql_args <- ""
    } else {
      ehrql_args <- paste0(" --fracture_type ", fracture_type)
    }

    for (index in seq_along(periods)) {
      period <- periods[index]
      start <- format(starts[index], "%Y-%m-%d")
      # Only the previous included quarter of this fracture type supplies reservations.
      previous <- periods[max(1, index - 1)]
      values <- c(fracture_type = fracture_type, case_input_action = case_input_action,
                  config_dir = config_dir, ehrql_fracture_args = ehrql_args,
                  python_fracture_args = python_args, period = period,
                  quarter_start = start, previous_period = previous)
      rendered <- template
      for (key in names(values)) {
        rendered <- gsub(paste0("${", key, "}"), values[[key]], rendered, fixed = TRUE)
      }
      rendered_quarter <- yaml::yaml.load(rendered)
      quarter <- rendered_quarter$actions
      if (fracture_type == fracture_types[1]) {
        # One extract per quarter, used by each fracture type's input action.
        quarter <- c(rendered_quarter$snapshot_actions, quarter)
      }

      if (index == 1) {
        # The first snapshot for this fracture type has no earlier reservations.
        prefixes <- c(paste0("prepare_", fracture_type, "_matching_inputs"),
                      paste0("write_reserved_", fracture_type, "_control_ids"))
        options <- setNames(c("--reserved-controls-file", "--previous"), prefixes)
        writer <- paste0(prefixes[2], "_", period)
        reserved_file <- paste0("output/reserved_", fracture_type, "_control_ids_", period, ".arrow")
        for (prefix in names(options)) {
          name <- paste0(prefix, "_", period)
          action <- quarter[[name]]
          action$needs <- setdiff(action$needs, writer)
          action$run <- sub(paste(options[[prefix]], reserved_file), "", action$run, fixed = TRUE)
          quarter[[name]] <- action
        }
      }

      # Only later quarters consume reservations. Keep the last finalisation.
      if (index == length(periods)) {
        last_writer <- paste0("write_reserved_", fracture_type, "_control_ids_", period)
        stopifnot(last_writer %in% names(quarter))
        quarter[[last_writer]] <- NULL
      }

      actions <- c(actions, quarter)
      # Preserve YAML sequences even when an action has a single dependency.
      actions_for_yaml <- lapply(quarter, function(action) {
        if (!is.null(action$needs)) {
          action$needs <- as.list(action$needs)
        }
        action
      })
      block <- strsplit(yaml::as.yaml(list(actions = actions_for_yaml), indent = 2),
                        "\n", fixed = TRUE)[[1]]
      blocks[[length(blocks) + 1L]] <- c("", paste("  # Matching", fracture_type, "from", start), block[-1])
      config_path <- file.path(config_dir, paste0("matching_config_", fracture_type, "_", period, ".json"))
      config <- gsub("${fracture_type}", fracture_type, config_template, fixed = TRUE)
      configs[[config_path]] <- gsub("${period}", period, config, fixed = TRUE)
    }
  }

  # Give the R action a direct dependency on every final matching output.
  # It reads these same dependencies to build its list of input files.
  finalise_actions <- grep("^finalise_.*_matches_quarter_", names(actions), value = TRUE)
  combine_action <- list(
    run = "r:v2 analysis/s2_matching/shared/combine_matched_cohort.R",
    needs = finalise_actions,
    outputs = list(highly_sensitive = list(
      matched_cohort = "output/combined_matched_cohort.arrow"
    ))
  )
  # Add the handoff to the generated section alongside the matching actions.
  combine_block <- strsplit(yaml::as.yaml(list(actions = list(
    combine_matched_cohort = combine_action
  )), indent = 2), "\n", fixed = TRUE)[[1]]
  blocks[[length(blocks) + 1L]] <- c("", "  # Combine final matches for analysis", combine_block[-1])

  # Stage the input-preparation and finalisation QA counts alongside the combined table.
  prepare_actions <- sub("^finalise_(.*)_matches_", "prepare_\\1_matching_inputs_", finalise_actions)
  qa_action <- list(
    run = "r:v2 analysis/s2_matching/shared/prepare_full_period_matching_qa.R",
    needs = c("combine_matched_cohort", prepare_actions, finalise_actions),
    outputs = list(moderately_sensitive = list(
      matching_summary = "output/full_period_matching_summary_sdc.csv"
    ))
  )
  qa_block <- strsplit(yaml::as.yaml(list(actions = list(
    prepare_full_period_matching_qa = qa_action
  )), indent = 2), "\n", fixed = TRUE)[[1]]
  blocks[[length(blocks) + 1L]] <- c("", "  # Summarise full-period matching for Airlock", qa_block[-1])

  all_actions <- c(base$actions, actions, list(
    combine_matched_cohort = combine_action,
    prepare_full_period_matching_qa = qa_action
  ))
  if (anyDuplicated(names(all_actions))) {
    stop("Generated actions duplicate existing action names.", call. = FALSE)
  }
  missing <- setdiff(unlist(lapply(all_actions, function(action) action$needs)),
                     names(all_actions))
  if (length(missing)) {
    stop("Missing action dependencies: ", paste(missing, collapse = ", "), call. = FALSE)
  }

  updated <- c(before, unlist(blocks, use.names = FALSE), "", after)
  parsed <- yaml::yaml.load(paste(updated, collapse = "\n"))
  if (!identical(parsed$actions[sort(names(all_actions))],
                 all_actions[sort(names(all_actions))])) {
    stop("Generated YAML changed an action while writing the project.", call. = FALSE)
  }

  files <- c(setNames(list(updated), project_path), configs)
  for (path in names(files)) {
    if (file.exists(path) && identical(readLines(path, warn = FALSE), files[[path]])) {
      next
    }
    if (check_only) {
      stop("Generated file is out of date: ", path, call. = FALSE)
    }
    dir.create(dirname(path), recursive = TRUE, showWarnings = FALSE)
    writeLines(files[[path]], path, useBytes = TRUE)
  }
  cat(sprintf("%d quarters per fracture type and %d matching actions.\n", length(starts), length(actions)))
}

main()
