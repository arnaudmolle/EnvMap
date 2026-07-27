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
    import plotly.io as pio
except ImportError:
    go = None
    pio = None

ROOT = Path(__file__).resolve().parent
RESULTS_DIR = ROOT / "results"
SCRIPT_PATH = ROOT / "scripts" / "energy_pca_map.R"
PLOT_LOADINGS_SCRIPT = ROOT / "scripts" / "plot_loadings.py"
RAW_DATA_URL = "https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.csv"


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
st.markdown(
    """
    <div style='border-radius: 18px; padding: 18px; background: linear-gradient(135deg, #eef6ff 0%, #ffffff 100%); border: 1px solid #c8dcff; box-shadow: 0 8px 24px rgba(0,0,0,0.04);'>
      <strong>How it works:</strong> choose at least 3 variables and a year, then generate the PCA. The map shows PC1=red, PC2=green, PC3=blue, and the 3D loading chart reveals variable contributions.
      <br><br>
      <small>Data source: Our World in Data energy dataset. Fetched from <a href='https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.csv' target='_blank'>raw GitHub CSV</a> and the GitHub repo at <a href='https://github.com/owid/energy-data' target='_blank'>github.com/owid/energy-data</a>. Country shapes are provided by R's <code>maps</code> package.</small>
      <br><small>Learn more at <a href='https://ourworldindata.org/energy' target='_blank'>ourworldindata.org/energy</a>.</small>
    </div>
    """,
    unsafe_allow_html=True,
)

if not SCRIPT_PATH.exists():
    st.error("The R script was not found.")
    st.stop()

if not PLOT_LOADINGS_SCRIPT.exists():
    st.error("The Plotly loading script was not found.")
    st.stop()

if not RESULTS_DIR.exists():
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

DATA_PATH = RESULTS_DIR / "owid-energy-data.csv"


def rscript_available():
    try:
        completed = subprocess.run(["Rscript", "--version"], capture_output=True, text=True)
        return completed.returncode == 0
    except FileNotFoundError:
        return False

if not DATA_PATH.exists():
    st.info("Downloading the OWID energy dataset and preparing the variable list...")
    try:
        energy = pd.read_csv(RAW_DATA_URL)
        energy.to_csv(DATA_PATH, index=False)
    except Exception as e:
        st.warning("Cannot download the OWID dataset automatically.")
        st.write(
            "The app needs `results/owid-energy-data.csv` to build the variable list. "
            "If R is unavailable in the deployed environment, precompute the dataset locally or via GitHub Actions."
        )
        st.write(f"Error details: {e}")
        st.stop()
else:
    energy = pd.read_csv(DATA_PATH)

R_AVAILABLE = rscript_available()
numeric_columns = [c for c in energy.columns if pd.api.types.is_numeric_dtype(energy[c]) and c != "year"]
available_variables = sorted(numeric_columns)

with st.sidebar:
    run_button = st.button("Run PCA", type="primary")
    st.markdown("<div style='height: 8px'></div>", unsafe_allow_html=True)
    st.header("PCA settings")
    year = st.selectbox(
        "Year",
        options=sorted(pd.unique(energy["year"])),
        index=sorted(pd.unique(energy["year"])).index(2022) if 2022 in pd.unique(energy["year"]) else 0,
        help="Select a year to analyze from the OWID energy dataset."
    )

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

    st.markdown("---")
    st.write(f"**Variables selected:** {len(selected_variables)}")
    st.write(f"**Total numeric fields:** {len(available_variables)}")
    if len(selected_variables) > 0:
        st.caption(
            "Selected variables will be used for the PCA and affect both the map colors and the loading plot."
        )
    st.markdown("---")

if len(selected_variables) < 3:
    st.warning("Please select at least 3 variables before running the PCA.")
    st.stop()

st.markdown(
    """
    <style>
    .stApp, .css-18e3th9, section.main, .block-container {
        background-color: #f7fbff !important;
        color: #0f172a !important;
    }
    .css-1v3fvcr, .css-1adrfps {background: #ffffff !important;}
    .stButton button, .stDownloadButton button {background-color: #3366cc !important; color: #fff !important; font-size: 1.1rem; padding: 0.95rem 0.95rem;}
    a, a:link, a:visited {color: #1d4ed8 !important;}
    </style>
    """,
    unsafe_allow_html=True,
)

if run_button:
    if not R_AVAILABLE:
        st.error("Rscript was not found in the deployed environment.")
        st.warning(
            "The PCA engine requires R at runtime. If you are deploying on Streamlit Cloud, either enable R support in the environment or use GitHub Actions to precompute results."
        )
        st.stop()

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
loadings_png_path = RESULTS_DIR / f"energy_pca_loadings_{year}.png"
explained_variance_csv_path = RESULTS_DIR / f"energy_pca_explained_variance_{year}.csv"

if map_path.exists():

    st.markdown(
        "<div style='border-radius: 16px; padding: 14px; background: #ffffff; box-shadow: 0 16px 40px rgba(15, 50, 80, 0.06);'>",
        unsafe_allow_html=True,
    )
    col1, col2 = st.columns([3, 1])
    with col1:
        st.image(str(map_path), use_container_width=True)
        st.markdown("*Map countries are colored by the first three principal components scaled to red, green, and blue.*")
    with col2:
        st.markdown("**Selected PCA variables**")
        if len(selected_variables) > 0:
            for var in selected_variables:
                st.markdown(f"- {var.replace('_', ' ').title()}")
        else:
            st.markdown("- No variables selected")
        map_bytes = map_path.read_bytes()
        st.download_button(
            "Download map PNG",
            data=map_bytes,
            file_name=f"energy_pca_map_{year}.png",
            mime="image/png",
        )
    st.markdown("</div>", unsafe_allow_html=True)
else:
    st.warning("Map image not found yet.")

if loadings_csv_path.exists():
    st.subheader("3D PCA loadings")
    loadings_df = pd.read_csv(loadings_csv_path)
    explained_variance = None
    if explained_variance_csv_path.exists():
        explained_df = pd.read_csv(explained_variance_csv_path)
        explained_variance = {
            "PC1": explained_df.loc[0, "PC1"],
            "PC2": explained_df.loc[0, "PC2"],
            "PC3": explained_df.loc[0, "PC3"],
        }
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
                    textfont=dict(color="black", size=10),
                    marker=dict(size=6, color=point_colors, line=dict(width=1, color="#222222")),
                    hovertemplate="<b>%{text}</b><br>PC1: %{x}<br>PC2: %{y}<br>PC3: %{z}<extra></extra>"
                )
            ]
        )
        x_label = "PC1"
        y_label = "PC2"
        z_label = "PC3"
        if explained_variance is not None:
            x_label = f"PC1 ({explained_variance['PC1']:.1%})"
            y_label = f"PC2 ({explained_variance['PC2']:.1%})"
            z_label = f"PC3 ({explained_variance['PC3']:.1%})"

        fig.update_layout(
            title="3D PCA loadings",
            title_font=dict(size=22, family="Arial"),
            scene=dict(
                xaxis=dict(title=dict(text=x_label, font=dict(color="red", size=14)), tickfont=dict(color="red")),
                yaxis=dict(title=dict(text=y_label, font=dict(color="green", size=14)), tickfont=dict(color="green")),
                zaxis=dict(title=dict(text=z_label, font=dict(color="blue", size=14)), tickfont=dict(color="blue")),
                xaxis_tickfont=dict(color="#444444"),
                yaxis_tickfont=dict(color="#444444"),
                zaxis_tickfont=dict(color="#444444"),
                bgcolor="#f8fbff",
            ),
            paper_bgcolor="#f9fbff",
            plot_bgcolor="#f9fbff",
            margin=dict(l=10, r=10, b=10, t=60),
            showlegend=False,
        )
        loadings_html = fig.to_html(full_html=True, include_plotlyjs="cdn")
        loadings_html_path.write_text(loadings_html, encoding="utf-8")

        loadings_image = None
        if pio is not None:
            try:
                loadings_image = fig.to_image(format="png", width=1000, height=700)
                loadings_png_path.write_bytes(loadings_image)
            except Exception:
                loadings_image = None

        st.markdown(
            "<div style='border-radius: 16px; padding: 14px; background: #ffffff; box-shadow: 0 16px 40px rgba(15, 50, 80, 0.06);'>",
            unsafe_allow_html=True,
        )
        if loadings_image is not None:
            st.image(loadings_image, use_column_width=True)
            st.info("Interactive WebGL may not be supported in your browser; use the downloaded HTML for the full rotation experience.")
        else:
            st.plotly_chart(fig, width="stretch", height=720)

        col1, col2 = st.columns([3, 1])
        with col1:
            st.markdown("**3D loadings output**")
            st.write("Download the interactive HTML version of the loadings plot for offline viewing.")
        with col2:
            st.download_button(
                "Download loadings HTML",
                data=loadings_html,
                file_name=f"energy_pca_loadings_{year}.html",
                mime="text/html",
                key=f"download_loadings_{year}",
            )
        st.markdown("</div>", unsafe_allow_html=True)
    else:
        st.warning("Plotly is not available in the Python environment.")
else:
    st.warning("3D loadings output not found yet.")

st.markdown(
    """
    <div style='margin-top:32px; padding:18px; border-top:1px solid rgba(100,100,120,0.14); color:#667085;'>
      <strong>Data sources:</strong> OWID energy dataset from <a href='https://github.com/owid/energy-data' target='_blank'>github.com/owid/energy-data</a> and raw CSV from <a href='https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.csv' target='_blank'>raw.githubusercontent.com/owid/energy-data</a>.
      <br>Country boundaries are rendered using R's <code>maps</code> package. Learn more at <a href='https://ourworldindata.org/energy' target='_blank'>ourworldindata.org/energy</a>.
    </div>
    """,
    unsafe_allow_html=True,
)
