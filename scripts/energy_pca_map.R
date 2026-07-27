#!/usr/bin/env Rscript

suppressPackageStartupMessages({
  if (!requireNamespace("readr", quietly = TRUE)) install.packages("readr", repos = "https://cloud.r-project.org")
  if (!requireNamespace("dplyr", quietly = TRUE)) install.packages("dplyr", repos = "https://cloud.r-project.org")
  if (!requireNamespace("tidyr", quietly = TRUE)) install.packages("tidyr", repos = "https://cloud.r-project.org")
  if (!requireNamespace("stringr", quietly = TRUE)) install.packages("stringr", repos = "https://cloud.r-project.org")
  if (!requireNamespace("scales", quietly = TRUE)) install.packages("scales", repos = "https://cloud.r-project.org")
  if (!requireNamespace("ggplot2", quietly = TRUE)) install.packages("ggplot2", repos = "https://cloud.r-project.org")
  if (!requireNamespace("maps", quietly = TRUE)) install.packages("maps", repos = "https://cloud.r-project.org")
  if (!requireNamespace("plotly", quietly = TRUE)) install.packages("plotly", repos = "https://cloud.r-project.org")
  if (!requireNamespace("gridExtra", quietly = TRUE)) install.packages("gridExtra", repos = "https://cloud.r-project.org")

  library(readr)
  library(dplyr)
  library(tidyr)
  library(stringr)
  library(scales)
  library(ggplot2)
  library(maps)
  library(plotly)
  library(gridExtra)
})

load_energy_data <- function(output_dir = "results") {
  if (!dir.exists(output_dir)) dir.create(output_dir, recursive = TRUE)

  raw_url <- "https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.csv"
  data_path <- file.path(output_dir, "owid-energy-data.csv")

  if (!file.exists(data_path)) {
    message("Downloading OWID energy data from GitHub...")
    download.file(raw_url, data_path, quiet = TRUE)
  }

  message("Reading data from ", data_path)
  energy <- read_csv(data_path, show_col_types = FALSE)

  if (!"year" %in% names(energy)) {
    stop("The downloaded dataset does not contain a year column.")
  }

  energy
}

get_available_energy_variables <- function(energy) {
  numeric_columns <- names(energy)[sapply(energy, is.numeric)]
  candidate_variables <- setdiff(numeric_columns, c("year"))
  candidate_variables[order(candidate_variables)]
}

select_variables_for_pca <- function(available_names, requested = NULL) {
  if (!is.null(requested)) {
    requested <- trimws(unlist(strsplit(requested, ",", fixed = TRUE)))
    requested <- requested[requested != ""]
    if (length(requested) > 0) {
      invalid <- setdiff(requested, available_names)
      if (length(invalid) > 0) {
        stop("Unknown variable(s): ", paste(invalid, collapse = ", "))
      }
      if (length(requested) < 3) {
        stop("Please choose at least 3 variables for the PCA.")
      }
      return(requested)
    }
  }

  if (interactive() && isatty(stdin())) {
    cat("Choose variables for PCA (minimum 3):\n")
    for (i in seq_along(available_names)) {
      cat("  ", i, ". ", available_names[i], "\n")
    }
    cat("Enter numbers separated by commas, for example 1,3,5. Press Enter to use all available variables.\n")
    response <- trimws(readline(prompt = "Variables: "))
    if (response == "") {
      return(available_names)
    }

    selected_numbers <- as.integer(strsplit(response, ",")[[1]])
    if (any(is.na(selected_numbers)) || any(selected_numbers < 1) || any(selected_numbers > length(available_names))) {
      stop("Invalid selection. Choose numbers from the list above.")
    }

    selected <- available_names[selected_numbers]
    if (length(selected) < 3) {
      stop("Please choose at least 3 variables for the PCA.")
    }
    return(selected)
  }

  available_names
}

run_energy_pca_analysis <- function(target_year = 2022, output_dir = "results", selected_variables = NULL, create_plots = TRUE, return_results = FALSE) {
  energy <- load_energy_data(output_dir)

  available_years <- sort(unique(energy$year))
  if (!target_year %in% available_years) {
    target_year <- max(available_years, na.rm = TRUE)
    message("Requested year was not available, using the latest available year: ", target_year)
  }

  available_variables <- get_available_energy_variables(energy)
  if (length(available_variables) < 3) {
    stop("The dataset does not contain enough energy variables for PCA. Expected at least 3 candidates.")
  }

  selected <- select_variables_for_pca(available_variables, requested = if (is.null(selected_variables)) NULL else paste(selected_variables, collapse = ","))
  if (length(selected) < 3) {
    stop("Please choose at least 3 variables for the PCA.")
  }

  message("Using the following variables for PCA: ", paste(selected, collapse = ", "))

  pca_input <- energy %>%
    filter(year == target_year, !is.na(iso_code)) %>%
    select(country, iso_code, all_of(selected)) %>%
    mutate(across(all_of(selected), as.numeric)) %>%
    distinct(country, .keep_all = TRUE)

  if (nrow(pca_input) < 10) {
    stop("Not enough countries with complete data for PCA. Try a different year or inspect the dataset.")
  }

  impute_median <- function(x) {
    med <- median(x, na.rm = TRUE)
    if (is.na(med)) med <- 0
    x[is.na(x)] <- med
    x
  }

  pca_matrix <- pca_input %>%
    mutate(across(all_of(selected), impute_median)) %>%
    select(all_of(selected))

  scaled_matrix <- scale(pca_matrix, center = TRUE, scale = TRUE)
  pca_model <- prcomp(scaled_matrix, center = FALSE, scale. = FALSE)

  pc_scores <- as.data.frame(pca_model$x[, 1:3])
  colnames(pc_scores) <- c("PC1", "PC2", "PC3")

  rgb_table <- pc_scores %>%
    mutate(
      PC1_scaled = rescale(PC1, to = c(0, 255)),
      PC2_scaled = rescale(PC2, to = c(0, 255)),
      PC3_scaled = rescale(PC3, to = c(0, 255)),
      r = round(PC1_scaled),
      g = round(PC2_scaled),
      b = round(PC3_scaled),
      hex = rgb(r, g, b, maxColorValue = 255)
    )

  results <- bind_cols(pca_input, rgb_table)

  if (create_plots) {
    results_path <- file.path(output_dir, paste0("energy_pca_colors_", target_year, ".csv"))
    write_csv(results, results_path)
    message("Saved PCA color table to: ", results_path)
  }

  loadings <- as.data.frame(pca_model$rotation[, 1:3])
  loadings$variable <- rownames(loadings)
  loadings <- loadings %>%
    rename(PC1 = 1, PC2 = 2, PC3 = 3) %>%
    mutate(
      variable_label = str_replace_all(variable, "_", " "),
      color_channel = case_when(
        abs(PC1) >= abs(PC2) & abs(PC1) >= abs(PC3) ~ "red",
        abs(PC2) >= abs(PC3) ~ "green",
        TRUE ~ "blue"
      ),
      color = case_when(
        color_channel == "red" ~ "#d62728",
        color_channel == "green" ~ "#2ca02c",
        TRUE ~ "#1f77b4"
      )
    )

  explained_variance <- tibble::tibble(
    PC1 = (pca_model$sdev[1]^2) / sum(pca_model$sdev^2),
    PC2 = (pca_model$sdev[2]^2) / sum(pca_model$sdev^2),
    PC3 = (pca_model$sdev[3]^2) / sum(pca_model$sdev^2)
  )

  if (create_plots) {
    loading_plot_path <- file.path(output_dir, paste0("energy_pca_loadings_", target_year, ".csv"))
    loading_export <- loadings %>%
      select(variable_label, PC1, PC2, PC3, color_channel) %>%
      mutate(
        color = case_when(
          color_channel == "red" ~ "#d62728",
          color_channel == "green" ~ "#2ca02c",
          TRUE ~ "#1f77b4"
        )
      )
    write_csv(loading_export, loading_plot_path)
    message("Saved 3D PCA loadings data to: ", loading_plot_path)

    explained_variance_path <- file.path(output_dir, paste0("energy_pca_explained_variance_", target_year, ".csv"))
    write_csv(explained_variance, explained_variance_path)
    message("Saved explained variance summary to: ", explained_variance_path)
  }

  name_lookup <- tibble::tribble(
    ~country, ~map_name,
    "Czechia", "Czech Republic",
    "United States", "USA",
    "Russia", "Russia",
    "South Korea", "South Korea",
    "North Korea", "North Korea",
    "Democratic Republic of Congo", "Democratic Republic of the Congo",
    "Democratic Republic of the Congo", "Democratic Republic of the Congo",
    "Republic of the Congo", "Republic of Congo",
    "Côte d'Ivoire", "Ivory Coast",
    "Cote d'Ivoire", "Ivory Coast",
    "Eswatini", "Swaziland",
    "Bahamas", "Bahamas",
    "Timor", "Timor-Leste",
    "Timor-Leste", "Timor-Leste"
  )

  map_data <- map_data("world") %>%
    mutate(region = str_replace(region, "\\s*\\(.*\\)", ""))

  map_join <- results %>%
    transmute(country = country, hex = hex) %>%
    left_join(name_lookup, by = "country") %>%
    mutate(map_name = if_else(!is.na(map_name), map_name, country))

  map_plot_data <- map_data %>%
    left_join(map_join, by = c("region" = "map_name")) %>%
    mutate(fill = if_else(is.na(hex), "#f5f5f5", hex))

  if (create_plots) {
    map_path <- file.path(output_dir, paste0("energy_pca_map_", target_year, ".png"))
    map_plot <- ggplot(map_plot_data, aes(long, lat, group = group, fill = fill)) +
      geom_polygon(color = "#f0f0f0", linewidth = 0.18) +
      coord_quickmap(expand = FALSE) +
      theme_minimal() +
      theme(
        plot.background = element_rect(fill = "#f4f8ff", color = NA),
        panel.background = element_rect(fill = "#f4f8ff", color = NA),
        panel.grid = element_blank(),
        axis.text = element_blank(),
        axis.title = element_blank(),
        axis.ticks = element_blank(),
        legend.position = "none",
        plot.title = element_text(size = 24, face = "bold", color = "#1f3550"),
        plot.subtitle = element_text(size = 14, color = "#4f5d76", margin = margin(b = 10)),
        plot.caption = element_text(size = 10, color = "#6e7d95", margin = margin(t = 12))
      ) +
      scale_fill_identity() +
      labs(
        title = paste("Energy use indicator: a PCA based map for", target_year),
        subtitle = "First three principal components converted to red, green and blue",
        caption = "Gray countries indicate missing data or unavailable ISO match."
      )

    selected_table <- data.frame(Variable = str_replace_all(selected, "_", " "), stringsAsFactors = FALSE)
    table_theme <- gridExtra::ttheme_minimal(
      core = list(fg_params = list(fontsize = 10, col = "#1f3550")),
      colhead = list(fg_params = list(fontsize = 11, fontface = "bold", col = "#1f3550")),
      rowhead = NULL
    )
    table_grob <- gridExtra::tableGrob(selected_table, rows = NULL, theme = table_theme)

    full_plot <- arrangeGrob(
      map_plot,
      table_grob,
      ncol = 1,
      heights = c(0.78, 0.22)
    )

    ggsave(map_path, full_plot, width = 14, height = 10, dpi = 220)
    message("Saved PCA map plot to: ", map_path)
  }

  if (return_results) {
    return(list(
      results = results,
      loadings = loadings,
      pca_model = pca_model,
      map_plot = if (create_plots) map_plot else NULL,
      loading_plot_3d = if (create_plots) loading_plot_3d else NULL,
      selected_variables = selected,
      target_year = target_year
    ))
  }

  if (file.exists("Rplots.pdf")) {
    file.remove("Rplots.pdf")
  }

  message("Finished. The first three principal components were translated into RGB colors for each country.")
  invisible(NULL)
}

if (sys.nframe() == 0) {
  args <- commandArgs(trailingOnly = TRUE)
  target_year <- if (length(args) >= 1 && grepl("^[0-9]{4}$", args[1])) as.integer(args[1]) else 2022
  output_dir <- if (length(args) >= 2 && !grepl("^--", args[2])) args[2] else "results"
  selected_variables <- NULL
  if (length(args) >= 3) {
    selected_variables <- paste(args[3:length(args)], collapse = ",")
  }

  run_energy_pca_analysis(target_year = target_year, output_dir = output_dir, selected_variables = selected_variables)
}
