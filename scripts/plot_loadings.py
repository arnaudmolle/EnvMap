import argparse
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    loadings = pd.read_csv(args.input)
    fig = go.Figure(
        data=[
            go.Scatter3d(
                x=loadings["PC1"],
                y=loadings["PC2"],
                z=loadings["PC3"],
                mode="markers+text",
                text=loadings["variable_label"],
                textposition="top center",
                marker=dict(size=5, color=loadings["color"]),
                hovertemplate="<b>%{text}</b><br>PC1: %{x}<br>PC2: %{y}<br>PC3: %{z}<extra></extra>"
            )
        ]
    )
    fig.update_layout(
        title="3D PCA loadings",
        scene=dict(xaxis_title="PC1", yaxis_title="PC2", zaxis_title="PC3"),
        showlegend=False,
    )
    fig.write_html(args.output, include_plotlyjs="cdn")


if __name__ == "__main__":
    main()
