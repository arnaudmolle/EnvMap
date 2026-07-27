# EnvMap

EnvMap creates an RGB world map using the Our World in Data energy dataset and a principal component analysis (PCA) on selected energy indicators.

## What this project does

1. downloads the OWID energy dataset from GitHub,
2. filters country energy indicators for a selected year,
3. imputes missing values with medians,
4. standardizes selected variables,
5. fits a PCA model,
6. takes the first three principal components (PC1, PC2, PC3),
7. scales them to red, green, and blue channels,
8. builds an RGB world map, and
9. exports a 3D loadings plot showing how variables contribute to each principal component.

## Data sources

This project uses the OWID energy dataset from the public GitHub repository:

- https://github.com/owid/energy-data

The CSV is fetched directly from raw GitHub content:

- https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.csv

The project also uses country shape data from the R `maps` package.

## PCA to RGB explained

The PCA step transforms the selected energy variables into a new coordinate system where:

- `PC1` explains the largest share of variance,
- `PC2` explains the second-largest share,
- `PC3` explains the third-largest share.

Those first three principal components are each rescaled to the range 0–255 and assigned to the RGB channels:

- red = PC1,
- green = PC2,
- blue = PC3.

That means each country receives a color based on how its energy indicators load onto the first three principal components. Similar color hues imply similar PCA signatures across the chosen variables.

## Reading the loadings

The loadings table and 3D loadings plot show how the original energy variables relate to the principal components.

- Variables with a strong positive loading on `PC1` contribute strongly to the red channel.
- Variables with a strong positive loading on `PC2` contribute strongly to the green channel.
- Variables with a strong positive loading on `PC3` contribute strongly to the blue channel.

If a variable has a large positive or negative loading, it is strongly associated with that component. The plot also displays the percent of variance explained by each component in the axis labels.

## Requirements

You need R installed and the following packages available:

- readr
- dplyr
- tidyr
- stringr
- scales
- ggplot2
- maps
- gridExtra

The R script will install any missing packages automatically when it runs.

## Usage

### Command-line workflow

Run the R analysis from the project root:

```bash
Rscript scripts/energy_pca_map.R 2022
```

Use a different year:

```bash
Rscript scripts/energy_pca_map.R 2021
```

Select a custom subset of variables by passing them as a comma-separated list:

```bash
Rscript scripts/energy_pca_map.R 2022 results coal_consumption,oil_consumption,gas_consumption
```

The script also supports interactive variable selection when run from an R console.

### Streamlit interface

Start the browser app with:

```bash
streamlit run streamlit_app.py
```

The Streamlit app allows you to:

- choose a year,
- select PCA variables from grouped categories,
- run the R backend,
- view the generated map,
- download the PNG map,
- view and download the interactive 3D loadings plot.

## Outputs

The analysis writes files to the `results/` folder:

- `results/energy_pca_colors_YYYY.csv` — country-level RGB color table,
- `results/energy_pca_map_YYYY.png` — generated map image with selected PCA variables shown,
- `results/energy_pca_loadings_YYYY.csv` — PCA loadings used for the 3D plot,
- `results/energy_pca_loadings_YYYY.html` — interactive Plotly loading plot for offline viewing,
- `results/energy_pca_explained_variance_YYYY.csv` — percent variance explained by PC1, PC2, and PC3,
- `results/owid-energy-data.csv` — cached OWID energy dataset.

## How to interpret the results

- The map color of each country is driven by its PCA score on PC1, PC2, and PC3.
- Bright red means a strong PC1 signature, bright green means a strong PC2 signature, and bright blue means a strong PC3 signature.
- Mixed colors indicate a country has contributions from multiple components.
- The 3D loadings plot explains which original variables are most important for each component.

## Notes

This is an exploratory visualization. The RGB map is intended to show broad structure in the energy dataset, not a precise measure of a single indicator.
