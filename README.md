# EnvMap

This project builds a simple RGB map from the Our World in Data energy dataset by:

1. downloading the OWID energy CSV,
2. selecting a year of energy consumption data per country,
3. standardizing the energy variables,
4. running a PCA,
5. converting the first three principal components into RGB values,
6. writing a color table and a map image for visualization.

## Data source

This project downloads the public OWID energy dataset from the official GitHub repository:

- https://github.com/owid/energy-data

The CSV file is fetched directly from GitHub raw content:

- https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.csv

The dataset is maintained by Our World in Data, which publishes the energy research portal here:

- https://ourworldindata.org/energy

Country boundary data for the map is drawn from the R `maps` package.

## What the script does

The R script in [scripts/energy_pca_map.R](scripts/energy_pca_map.R) will:

- fetch the OWID energy dataset,
- choose a target year (default: 2022),
- use a broad set of numeric OWID energy indicators for the PCA,
- let you choose a custom subset of variables (minimum 3) from the command line or interactively,
- scale the values,
- fit a PCA model,
- transform the first three principal components into RGB color codes,
- export a CSV with country-level colors, a PNG map, and an interactive 3D loading plot.

## Requirements

You need an R installation with the following packages available:

- readr
- dplyr
- tidyr
- stringr
- scales
- ggplot2
- maps

The script will install missing packages automatically when it is run.

## Usage

### Command-line workflow

From the project root, run:

```bash
Rscript scripts/energy_pca_map.R 2022
```

You can also choose a different year:

```bash
Rscript scripts/energy_pca_map.R 2021
```

To select a custom subset of variables for the PCA, pass them as a comma-separated list after the output folder:

```bash
Rscript scripts/energy_pca_map.R 2022 results coal_consumption,oil_consumption,gas_consumption
```

### Streamlit interface

A browser-based Streamlit app is also available:

```bash
streamlit run streamlit_app.py
```

The Streamlit app lets you:

- choose a year,
- select the variables to be included in the PCA,
- run the R analysis,
- view the RGB map and the 3D PCA loadings in the browser.

You can also choose the variables that enter the PCA explicitly. For example:

```bash
Rscript scripts/energy_pca_map.R 2022 results coal_consumption oil_consumption solar_consumption
```

If you run the script interactively in an R console, it will prompt you to select variables from a numbered list. At least 3 variables are required.

## Outputs

The script writes files into a results directory:

- results/energy_pca_colors_YYYY.csv
- results/energy_pca_map_YYYY.png
- results/owid-energy-data.csv

## Notes

The PCA color mapping is a simple exploratory visualization. It is meant as a starting point for building more advanced geographical and statistical views of the energy dataset.
