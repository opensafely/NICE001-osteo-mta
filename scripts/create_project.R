# Generate the quarterly hip actions in project.yaml from the study schedule.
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
  begin <- which(project == "  # BEGIN generated hip matching actions")
  end <- which(project == "  # END generated hip matching actions")
  if (length(begin) != 1 || length(end) != 1 || begin >= end) {
    stop("Expected one generated hip matching section in project.yaml.", call. = FALSE)
  }

  before <- head(project, begin)
  after <- project[seq.int(end, length(project))]
  base <- yaml::yaml.load(paste(c(before, after), collapse = "\n"))
  template <- paste(readLines(file.path(hip_dir, "hip_matching_quarter.template.yaml")),
                    collapse = "\n")
  config_template <- readLines(file.path(hip_dir, "matching_config_hip.template.json"))
  periods <- format(starts, "quarter_%Y_%m_%d")
  blocks <- vector("list", length(periods))
  configs <- vector("list", length(periods))
  actions <- list()

  for (index in seq_along(periods)) {
    period <- periods[index]
    start <- format(starts[index], "%Y-%m-%d")
    previous <- periods[max(1, index - 1)]

    rendered <- gsub("${period}", period, template, fixed = TRUE)
    rendered <- gsub("${quarter_start}", start, rendered, fixed = TRUE)
    rendered <- gsub("${previous_period}", previous, rendered, fixed = TRUE)
    quarter <- yaml::yaml.load(rendered)$actions

    if (index == 1) {
      # The first snapshot has no reservation file from an earlier quarter.
      options <- c(prepare_hip_matching_inputs = "--reserved-controls-file",
                   write_reserved_hip_control_ids = "--previous")
      writer <- paste0("write_reserved_hip_control_ids_", period)
      reserved_file <- paste0("output/reserved_hip_control_ids_", period, ".arrow")
      for (prefix in names(options)) {
        name <- paste0(prefix, "_", period)
        action <- quarter[[name]]
        action$needs <- setdiff(action$needs, writer)
        action$run <- sub(paste(options[[prefix]], reserved_file), "", action$run, fixed = TRUE)
        quarter[[name]] <- action
      }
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
    blocks[[index]] <- c("", paste("  # Hip matching from", start), block[-1])
    configs[[index]] <- gsub("${period}", period, config_template, fixed = TRUE)
  }

  all_actions <- c(base$actions, actions)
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

  config_paths <- file.path(hip_dir, "2024", paste0("matching_config_hip_", periods, ".json"))
  files <- c(setNames(list(updated), project_path), setNames(configs, config_paths))
  for (path in names(files)) {
    if (file.exists(path) && identical(readLines(path, warn = FALSE), files[[path]])) {
      next
    }
    if (check_only) {
      stop("Generated file is out of date: ", path, call. = FALSE)
    }
    writeLines(files[[path]], path, useBytes = TRUE)
  }
  cat(sprintf("%d hip quarters and %d matching actions.\n", length(starts), length(actions)))
}

main()
