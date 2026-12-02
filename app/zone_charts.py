"""Comparaciones agregadas de las zonas del TP."""

from math import acos, ceil, degrees, sqrt

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.colors import sample_colorscale

from court import draw_court

_ZONE_ORDER = [
    "Aro - zona restringida",
    "Aro - pintura sin zona restringida",
    "Media distancia - esquina izquierda",
    "Media distancia - ala izquierda",
    "Media distancia - centro",
    "Media distancia - ala derecha",
    "Media distancia - esquina derecha",
    "Triple - esquina izquierda",
    "Triple - ala izquierda",
    "Triple - frontal",
    "Triple - ala derecha",
    "Triple - esquina derecha",
    "Triple - sector sin identificar",
    "Campo propio - Backcourt",
]

_MID_RANGE_SECTORS = {
    "Left Side": "Media distancia - esquina izquierda",
    "Left Side Center": "Media distancia - ala izquierda",
    "Center": "Media distancia - centro",
    "Right Side Center": "Media distancia - ala derecha",
    "Right Side": "Media distancia - esquina derecha",
}
_ABOVE_BREAK_SECTORS = {
    "Left Side Center": "Triple - ala izquierda",
    "Center": "Triple - frontal",
    "Right Side Center": "Triple - ala derecha",
    "Back Court": "Triple - sector sin identificar",
}
_COURT_ZONE_ORDER = _ZONE_ORDER[:12]
_COURT_ZONE_LABELS = {
    "Aro - zona restringida": (0, 7.3, "Aro restringido"),
    "Aro - pintura sin zona restringida": (0, 14.4, "Pintura no RA"),
    "Media distancia - esquina izquierda": (-17, 12.5, "MD esq. I"),
    "Media distancia - ala izquierda": (-12, 21.5, "MD ala I"),
    "Media distancia - centro": (0, 23.5, "MD centro"),
    "Media distancia - ala derecha": (12, 21.5, "MD ala D"),
    "Media distancia - esquina derecha": (17, 12.5, "MD esq. D"),
    "Triple - esquina izquierda": (-22.5, 4, "3P esq."),
    "Triple - ala izquierda": (-15, 33, "3P ala I"),
    "Triple - frontal": (0, 36, "3P frontal"),
    "Triple - ala derecha": (15, 33, "3P ala D"),
    "Triple - esquina derecha": (22.5, 4, "3P esq."),
}
_COURT_MAP_RESOLUTION = 0.25
_HOOP_Y = 5.25
_THREE_POINT_RADIUS = 23.75
_CORNER_X = 22


def _zone_shares(shots: pd.DataFrame) -> pd.Series:
    required_columns = {"BASIC_ZONE", "ZONE_NAME"}
    missing_columns = required_columns.difference(shots.columns)
    if missing_columns:
        raise ValueError(f"Missing zone columns: {sorted(missing_columns)}")
    if shots.empty:
        raise ValueError("Cannot compare zones for an empty season.")

    basic_zone = shots["BASIC_ZONE"]
    zone_name = shots["ZONE_NAME"]
    labels = pd.Series(index=shots.index, dtype="object")
    labels.loc[basic_zone.eq("Restricted Area")] = "Aro - zona restringida"
    labels.loc[basic_zone.eq("In The Paint (Non-RA)")] = (
        "Aro - pintura sin zona restringida"
    )
    labels.loc[basic_zone.eq("Left Corner 3")] = "Triple - esquina izquierda"
    labels.loc[basic_zone.eq("Right Corner 3")] = "Triple - esquina derecha"
    labels.loc[basic_zone.eq("Backcourt")] = "Campo propio - Backcourt"

    for source_name, label in _MID_RANGE_SECTORS.items():
        labels.loc[basic_zone.eq("Mid-Range") & zone_name.eq(source_name)] = label
    for source_name, label in _ABOVE_BREAK_SECTORS.items():
        labels.loc[basic_zone.eq("Above the Break 3") & zone_name.eq(source_name)] = (
            label
        )

    unclassified = labels.isna()
    if unclassified.any():
        pairs = (
            shots.loc[unclassified, ["BASIC_ZONE", "ZONE_NAME"]]
            .drop_duplicates()
            .to_dict("records")
        )
        raise ValueError(f"Unclassified BASIC_ZONE/ZONE_NAME combinations: {pairs}")

    return (
        labels.value_counts(normalize=True)
        .reindex(_ZONE_ORDER, fill_value=0)
        .mul(100)
    )


def _format_percentage(value: float) -> str:
    if 0 < value < 0.05:
        return "<0.1%"
    return f"{value:.1f}%"


def _court_zone_grid() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Genera sectores esquemáticos; los porcentajes oficiales salen del CSV."""
    x_values = np.arange(
        -25 + _COURT_MAP_RESOLUTION / 2,
        25,
        _COURT_MAP_RESOLUTION,
    )
    y_values = np.arange(
        _COURT_MAP_RESOLUTION / 2,
        47,
        _COURT_MAP_RESOLUTION,
    )
    x_grid, y_grid = np.meshgrid(x_values, y_values)
    zone_grid = np.full(x_grid.shape, "", dtype=object)
    radius = np.hypot(x_grid, y_grid - _HOOP_Y)
    angle = np.degrees(np.arctan2(np.abs(y_grid - _HOOP_Y), x_grid))

    in_paint = (np.abs(x_grid) <= 8) & (y_grid <= 19)
    zone_grid[in_paint] = "Aro - pintura sin zona restringida"
    zone_grid[radius <= 4] = "Aro - zona restringida"

    corner_y = _HOOP_Y + sqrt(_THREE_POINT_RADIUS**2 - _CORNER_X**2)
    in_corner_three = (np.abs(x_grid) >= _CORNER_X) & (y_grid <= corner_y)
    zone_grid[in_corner_three & (x_grid < 0)] = "Triple - esquina izquierda"
    zone_grid[in_corner_three & (x_grid > 0)] = "Triple - esquina derecha"

    corner_angle = degrees(acos(_CORNER_X / _THREE_POINT_RADIUS))
    wing_boundary = corner_angle + (180 - 2 * corner_angle) / 3
    front_boundary = 180 - wing_boundary
    above_break = (radius >= _THREE_POINT_RADIUS) & ~in_corner_three
    zone_grid[above_break & (angle < wing_boundary)] = "Triple - ala derecha"
    zone_grid[
        above_break & (angle >= wing_boundary) & (angle < front_boundary)
    ] = "Triple - frontal"
    zone_grid[above_break & (angle >= front_boundary)] = "Triple - ala izquierda"

    mid_range = zone_grid == ""
    mid_range_boundaries = (0, 36, 72, 108, 144, 180)
    mid_range_labels = (
        "Media distancia - esquina derecha",
        "Media distancia - ala derecha",
        "Media distancia - centro",
        "Media distancia - ala izquierda",
        "Media distancia - esquina izquierda",
    )
    for lower, upper, label in zip(
        mid_range_boundaries,
        mid_range_boundaries[1:],
        mid_range_labels,
    ):
        zone_grid[mid_range & (angle >= lower) & (angle < upper)] = label

    return x_values, y_values, zone_grid


def _build_court_figure(
    shares: pd.Series,
    season: str,
    color_max: float,
    x_values: np.ndarray,
    y_values: np.ndarray,
    zone_grid: np.ndarray,
) -> go.Figure:
    percentage_grid = np.full(zone_grid.shape, np.nan)
    for zone in _COURT_ZONE_ORDER:
        percentage_grid[zone_grid == zone] = shares[zone]

    fig = draw_court(go.Figure())
    fig.add_trace(
        go.Heatmap(
            x=x_values,
            y=y_values,
            z=percentage_grid,
            colorscale="YlOrRd",
            zmin=0,
            zmax=color_max,
            showscale=True,
            colorbar=dict(
                title=dict(text="% de intentos"),
                ticksuffix="%",
            ),
            hoverongaps=False,
            hovertemplate=(
                "Zona: %{customdata}<br>"
                "% de intentos: %{z:.1f}%<extra></extra>"
            ),
            customdata=zone_grid,
        )
    )
    for zone, (x, y, label) in _COURT_ZONE_LABELS.items():
        value = float(shares[zone])
        color_position = min(value / color_max, 1)
        fill_color = sample_colorscale("YlOrRd", [color_position])[0]
        text_color = "#FFFFFF" if value >= color_max * 0.58 else "#1F2933"
        fig.add_annotation(
            x=x,
            y=y,
            text=f"{label}<br>{_format_percentage(value)}",
            showarrow=False,
            align="center",
            font=dict(size=7.5, color=text_color),
            bgcolor=fill_color,
            bordercolor="rgba(82, 97, 107, 0.55)",
            borderwidth=0.5,
            borderpad=2,
        )

    fig.update_layout(
        title=f"Distribución de intentos · {season}",
        height=520,
        margin=dict(l=8, r=48, t=48, b=12),
        plot_bgcolor="#F8FAFC",
    )
    return fig


def build_zone_comparison(
    shots_2004: pd.DataFrame,
    shots_2024: pd.DataFrame,
) -> tuple[go.Figure, go.Figure, go.Figure, str]:
    """Compara ambas temporadas sobre la cancha y muestra el cambio en puntos porcentuales."""
    shares_2004 = _zone_shares(shots_2004)
    shares_2024 = _zone_shares(shots_2024)

    visible_max = max(
        float(shares_2004.loc[_COURT_ZONE_ORDER].max()),
        float(shares_2024.loc[_COURT_ZONE_ORDER].max()),
    )
    color_max = max(5, ceil(visible_max / 5) * 5)
    x_values, y_values, zone_grid = _court_zone_grid()
    court_2004 = _build_court_figure(
        shares_2004,
        "2004",
        color_max,
        x_values,
        y_values,
        zone_grid,
    )
    court_2024 = _build_court_figure(
        shares_2024,
        "2024",
        color_max,
        x_values,
        y_values,
        zone_grid,
    )

    difference = shares_2024 - shares_2004
    limit = max(float(np.abs(difference).max()), np.finfo(np.float64).eps)
    colors = [
        "#999999"
        if abs(value) < 0.05
        else "#B2182B" if value > 0 else "#2166AC"
        for value in difference
    ]
    delta_labels = [
        "0.0 pp" if abs(value) < 0.05 else f"{value:+.1f} pp"
        for value in difference
    ]
    difference_figure = go.Figure(
        go.Bar(
            x=difference.to_numpy(),
            y=_ZONE_ORDER,
            orientation="h",
            marker_color=colors,
            text=delta_labels,
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{y}<br>%{x:+.2f} puntos porcentuales<extra></extra>",
        )
    )
    difference_figure.update_layout(
        title="Cambio 2024 - 2004",
        height=720,
        margin=dict(l=12, r=70, t=52, b=24),
        showlegend=False,
    )
    difference_figure.update_xaxes(
        title="Cambio en puntos porcentuales",
        range=[-limit * 1.15, limit * 1.15],
        zeroline=True,
        zerolinewidth=1,
        zerolinecolor="#52616B",
    )
    difference_figure.update_yaxes(
        categoryorder="array",
        categoryarray=_ZONE_ORDER,
        autorange="reversed",
    )
    outside_map_note = (
        "Fuera del esquema: triple sin sector "
        f"{_format_percentage(float(shares_2004['Triple - sector sin identificar']))} "
        f"(2004) y "
        f"{_format_percentage(float(shares_2024['Triple - sector sin identificar']))} "
        "(2024); Backcourt "
        f"{_format_percentage(float(shares_2004['Campo propio - Backcourt']))} "
        f"(2004) y "
        f"{_format_percentage(float(shares_2024['Campo propio - Backcourt']))} "
        "(2024)."
    )
    return court_2004, court_2024, difference_figure, outside_map_note
