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

  library(readr)
  library(dplyr)
  library(tidyr)
  library(stringr)
  library(scales)
  library(ggplot2)
  library(maps)
  library(plotly)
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

  if (create_plots) {
    loading_plot_path <- file.path(output_dir, paste0("energy_pca_loadings_", target_year, ".html"))
    loading_plot_3d <- plot_ly(
      loadings,
      x = ~PC1,
      y = ~PC2,
      z = ~PC3,
      type = "scatter3d",
      mode = "markers+text",
      text = ~paste(variable_label, " (", toupper(substr(color_channel, 1, 1)), ")"),
      textposition = "top center",
      marker = list(size = 5),
      color = ~color_channel,
      colors = c("red" = "#d62728", "green" = "#2ca02c", "blue" = "#1f77b4"),
      hovertemplate = paste0("<b>%{text}</b><br>PC1: %{x}<br>PC2: %{y}<br>PC3: %{z}<extra></extra>")
    ) %>%
      layout(
        title = paste("3D PCA loadings for", target_year),
        showlegend = TRUE,
        legend = list(title = list(text = "PC color")),
        scene = list(
          xaxis = list(title = "PC1"),
          yaxis = list(title = "PC2"),
          zaxis = list(title = "PC3")
        )
      )
    htmlwidgets::saveWidget(loading_plot_3d, file = loading_plot_path, selfcontained = FALSE, libdir = file.path(output_dir, "plotly-lib"))
    message("Saved 3D PCA loadings plot to: ", loading_plot_path)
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
      geom_polygon(color = "#7a7a7a", linewidth = 0.12) +
      coord_quickmap() +
      theme_void() +
      theme(
        plot.background = element_rect(fill = "white", color = "white"),
        panel.background = element_rect(fill = "white", color = "white")
      ) +
      scale_fill_identity() +
      labs(
        title = paste("PCA-based RGB map for", target_year),
        subtitle = "First three principal components converted to red, green and blue"
      )
    ggsave(map_path, map_plot, width = 14, height = 8, dpi = 180)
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
