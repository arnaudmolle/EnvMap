import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

try:
    import plotly.graph_objects as go
except ImportError:
    go = None

ROOT = Path(__file__).resolve().parent
RESULTS_DIR = ROOT / "results"
SCRIPT_PATH = ROOT / "scripts" / "energy_pca_map.R"
PLOT_LOADINGS_SCRIPT = ROOT / "scripts" / "plot_loadings.py"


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

if not PLOT_LOADINGS_SCRIPT.exists():
    st.error("The Plotly loading script was not found.")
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
loadings_csv_path = RESULTS_DIR / f"energy_pca_loadings_{year}.csv"
loadings_html_path = RESULTS_DIR / f"energy_pca_loadings_{year}.html"

if map_path.exists():
    st.subheader("RGB map")
    st.image(str(map_path), use_container_width=True)
else:
    st.warning("Map image not found yet.")

if loadings_csv_path.exists():
    st.subheader("3D PCA loadings")
    loadings_df = pd.read_csv(loadings_csv_path)
    if go is not None:
        def normalize_to_255(series):
            minv = series.min()
            maxv = series.max()
            if maxv == minv:
                return np.full(series.shape, 128, dtype=int)
            scaled = (series - minv) / (maxv - minv)
            return np.round(scaled * 255).astype(int)

        r_vals = normalize_to_255(loadings_df["PC1"])
        g_vals = normalize_to_255(loadings_df["PC2"])
        b_vals = normalize_to_255(loadings_df["PC3"])
        point_colors = [f"rgb({r},{g},{b})" for r, g, b in zip(r_vals, g_vals, b_vals)]

        x_min, x_max = loadings_df["PC1"].min(), loadings_df["PC1"].max()
        y_min, y_max = loadings_df["PC2"].min(), loadings_df["PC2"].max()
        z_min, z_max = loadings_df["PC3"].min(), loadings_df["PC3"].max()

        def gradient_plane_xy(x_vals, y_vals, z_const):
            xx, yy = np.meshgrid(x_vals, y_vals)
            colors = [red_green(x, y) for x, y in zip(xx.ravel(), yy.ravel())]
            return go.Scatter3d(
                x=xx.ravel(),
                y=yy.ravel(),
                z=np.full(xx.size, z_const),
                mode="markers",
                marker=dict(size=4, color=colors, opacity=0.28),
                hoverinfo="skip",
                showlegend=False,
            )

        def gradient_plane_xz(x_vals, z_vals, y_const):
            xx, zz = np.meshgrid(x_vals, z_vals)
            colors = [red_blue(x, z) for x, z in zip(xx.ravel(), zz.ravel())]
            return go.Scatter3d(
                x=xx.ravel(),
                y=np.full(xx.size, y_const),
                z=zz.ravel(),
                mode="markers",
                marker=dict(size=4, color=colors, opacity=0.28),
                hoverinfo="skip",
                showlegend=False,
            )

        def gradient_plane_yz(y_vals, z_vals, x_const):
            yy, zz = np.meshgrid(y_vals, z_vals)
            colors = [green_blue(y, z) for y, z in zip(yy.ravel(), zz.ravel())]
            return go.Scatter3d(
                x=np.full(yy.size, x_const),
                y=yy.ravel(),
                z=zz.ravel(),
                mode="markers",
                marker=dict(size=4, color=colors, opacity=0.28),
                hoverinfo="skip",
                showlegend=False,
            )

        x_grid = np.linspace(x_min, x_max, 28)
        y_grid = np.linspace(y_min, y_max, 28)
        z_grid = np.linspace(z_min, z_max, 28)

        def red_green(x, y):
            r = int(((x - x_min) / max(x_max - x_min, 1)) * 255)
            g = int(((y - y_min) / max(y_max - y_min, 1)) * 255)
            return f"rgb({r},{g},0)"

        def red_blue(x, z):
            r = int(((x - x_min) / max(x_max - x_min, 1)) * 255)
            b = int(((z - z_min) / max(z_max - z_min, 1)) * 255)
            return f"rgb({r},0,{b})"

        def green_blue(y, z):
            g = int(((y - y_min) / max(y_max - y_min, 1)) * 255)
            b = int(((z - z_min) / max(z_max - z_min, 1)) * 255)
            return f"rgb(0,{g},{b})"

        plane_xy = gradient_plane_xy(x_grid, y_grid, z_min)
        plane_xz = gradient_plane_xz(x_grid, z_grid, y_min)
        plane_yz = gradient_plane_yz(y_grid, z_grid, x_min)

        fig = go.Figure(
            data=[
                plane_xy,
                plane_xz,
                plane_yz,
                go.Scatter3d(
                    x=loadings_df["PC1"],
                    y=loadings_df["PC2"],
                    z=loadings_df["PC3"],
                    mode="markers+text",
                    text=loadings_df["variable_label"],
                    textposition="top center",
                    marker=dict(size=6, color=point_colors, line=dict(width=1, color="#222222")),
                    hovertemplate="<b>%{text}</b><br>PC1: %{x}<br>PC2: %{y}<br>PC3: %{z}<extra></extra>"
                )
            ]
        )
        fig.update_layout(
            title="3D PCA loadings",
            scene=dict(
                xaxis=dict(title=dict(text="PC1", font=dict(color="red")), tickfont=dict(color="red")),
                yaxis=dict(title=dict(text="PC2", font=dict(color="green")), tickfont=dict(color="green")),
                zaxis=dict(title=dict(text="PC3", font=dict(color="blue")), tickfont=dict(color="blue")),
            ),
            margin=dict(l=0, r=0, b=0, t=40),
            showlegend=False,
        )
        st.plotly_chart(fig, width="stretch", height=720)
    else:
        st.warning("Plotly is not available in the Python environment.")
else:
    st.warning("3D loadings output not found yet.")
