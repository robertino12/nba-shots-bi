"""Heatmaps comparables para la distribucion espacial de los tiros."""

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from court import draw_court


_BIN_SIZE = 2
_X_EDGES = np.arange(-25, 25 + _BIN_SIZE, _BIN_SIZE)
_Y_EDGES = np.arange(0, 47 + _BIN_SIZE + 1, _BIN_SIZE)
_X_CENTERS = (_X_EDGES[:-1] + _X_EDGES[1:]) / 2
_Y_CENTERS = (_Y_EDGES[:-1] + _Y_EDGES[1:]) / 2
_DIFFERENCE_COLORS = [
    [0, "#2166AC"],
    [0.5, "#FFFFFF"],
    [1, "#B2182B"],
]


def _shot_distribution(shots: pd.DataFrame) -> np.ndarray:
    required_columns = {"LOC_X", "LOC_Y"}
    missing_columns = required_columns.difference(shots.columns)
    if missing_columns:
        raise ValueError(f"Missing shot coordinate columns: {sorted(missing_columns)}")
    if shots.empty:
        raise ValueError("Cannot build a shot chart from an empty season.")

    coordinates = shots[["LOC_X", "LOC_Y"]].to_numpy(dtype=np.float64)
    if not np.isfinite(coordinates).all():
        raise ValueError("Shot coordinates must be finite numbers.")

    in_half_court = (coordinates[:, 1] >= 0) & (coordinates[:, 1] <= 47)
    counts, _, _ = np.histogram2d(
        coordinates[in_half_court, 0],
        coordinates[in_half_court, 1],
        bins=(_X_EDGES, _Y_EDGES),
    )
    return counts / len(coordinates)


def _heatmap_figure(
    distribution: np.ndarray,
    title: str,
    color_max: float,
    colorscale: str | list[list[float | str]],
    color_min: float = 0,
) -> go.Figure:
    fig = draw_court(go.Figure())
    fig.add_trace(
        go.Heatmap(
            x=_X_CENTERS,
            y=_Y_CENTERS,
            z=distribution.T,
            colorscale=colorscale,
            zmin=color_min,
            zmax=color_max,
            colorbar=dict(title=dict(text="% de tiros"), tickformat=".1%"),
            hovertemplate=(
                "LOC_X: %{x:.1f} pies<br>"
                "LOC_Y: %{y:.1f} pies<br>"
                "% de tiros: %{z:.2%}<extra></extra>"
            ),
        )
    )
    fig.update_layout(
        title=title,
        margin=dict(l=8, r=8, t=48, b=8),
    )
    return fig


def build_shot_heatmaps(
    shots_2004: pd.DataFrame,
    shots_2024: pd.DataFrame,
) -> tuple[go.Figure, go.Figure, go.Figure]:
    """Construye heatmaps de ambas temporadas y su diferencia porcentual."""
    distribution_2004 = _shot_distribution(shots_2004)
    distribution_2024 = _shot_distribution(shots_2024)
    shared_max = max(
        float(distribution_2004.max()),
        float(distribution_2024.max()),
        np.finfo(np.float64).eps,
    )

    heatmap_2004 = _heatmap_figure(
        distribution_2004,
        "Temporada 2003-04",
        shared_max,
        "YlOrRd",
    )
    heatmap_2024 = _heatmap_figure(
        distribution_2024,
        "Temporada 2023-24",
        shared_max,
        "YlOrRd",
    )

    difference = distribution_2024 - distribution_2004
    difference_limit = max(
        float(np.abs(difference).max()),
        np.finfo(np.float64).eps,
    )
    difference_heatmap = _heatmap_figure(
        difference,
        "Cambio en la distribucion: 2024 - 2004",
        difference_limit,
        _DIFFERENCE_COLORS,
        color_min=-difference_limit,
    )
    return heatmap_2004, heatmap_2024, difference_heatmap
