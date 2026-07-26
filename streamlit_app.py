import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent
RESULTS_DIR = ROOT / "results"
SCRIPT_PATH = ROOT / "scripts" / "energy_pca_map.R"


def group_variables(variables):
    grouped = {
        "Per capita / share": [],
        "Absolute values": [],
        "Other": [],
    }

    for name in variables:
        lower = name.lower()
        if any(token in lower for token in ["per_capita", "share", "ratio", "change_pct", "change_twh"]):
            grouped["Per capita / share"].append(name)
        elif any(token in lower for token in ["consumption", "production", "electricity", "demand", "imports", "emissions", "gdp", "population", "primary_energy"]):
            grouped["Absolute values"].append(name)
        else:
            grouped["Other"].append(name)

    return grouped


st.set_page_config(page_title="Energy PCA Explorer", page_icon="🌍", layout="wide")

st.title("Energy PCA Explorer")
st.write("Select variables from the OWID energy dataset, run a PCA, and visualize the RGB map and 3D loadings.")

if not SCRIPT_PATH.exists():
    st.error("The R script was not found.")
    st.stop()

if not RESULTS_DIR.exists():
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

# Discover available variables from the cached CSV if it exists; otherwise, run the R script once to generate it.
DATA_PATH = RESULTS_DIR / "owid-energy-data.csv"
if not DATA_PATH.exists():
    st.info("Downloading the OWID energy dataset and preparing the variable list...")
    subprocess.run(["Rscript", str(SCRIPT_PATH), "2022", str(RESULTS_DIR)], check=True, capture_output=True, text=True)

energy = pd.read_csv(DATA_PATH)
numeric_columns = [c for c in energy.columns if pd.api.types.is_numeric_dtype(energy[c]) and c != "year"]
available_variables = sorted(numeric_columns)

with st.sidebar:
    st.header("PCA settings")
    year = st.selectbox("Year", options=sorted(pd.unique(energy["year"])), index=sorted(pd.unique(energy["year"])).index(2022) if 2022 in pd.unique(energy["year"]) else 0)

    grouped_variables = group_variables(available_variables)
    selected_variables = []
    for group_name, vars_in_group in grouped_variables.items():
        if not vars_in_group:
            continue
        selected_in_group = st.multiselect(
            f"{group_name}",
            options=vars_in_group,
            default=[v for v in ["coal_consumption", "oil_consumption", "gas_consumption"] if v in vars_in_group],
            help="Choose variables from this group."
        )
        selected_variables.extend(selected_in_group)

    run_button = st.button("Run PCA", type="primary")

if len(selected_variables) < 3:
    st.warning("Please select at least 3 variables before running the PCA.")
    st.stop()

if run_button:
    st.info("Running the R PCA workflow...")
    command = ["Rscript", str(SCRIPT_PATH), str(year), str(RESULTS_DIR), ",".join(selected_variables)]
    completed = subprocess.run(command, capture_output=True, text=True)

    if completed.returncode != 0:
        st.error("The R analysis failed.")
        st.text(completed.stdout)
        st.text(completed.stderr)
        st.stop()

    st.success("PCA completed.")

map_path = RESULTS_DIR / f"energy_pca_map_{year}.png"
loadings_path = RESULTS_DIR / f"energy_pca_loadings_{year}.html"

if map_path.exists():
    st.subheader("RGB map")
    st.image(str(map_path), use_container_width=True)
else:
    st.warning("Map image not found yet.")

if loadings_path.exists():
    st.subheader("3D PCA loadings")
    st.components.v1.html(loadings_path.read_text(encoding="utf-8"), height=700, scrolling=True)
else:
    st.warning("3D loadings output not found yet.")
