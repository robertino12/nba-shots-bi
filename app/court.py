"""Dibujo de media cancha NBA para superponer los shot charts."""

from math import acos, pi, sqrt

import numpy as np
import plotly.graph_objects as go


_LINE_COLOR = "#52616B"
_LINE_WIDTH = 1.5


def _add_arc(
    fig: go.Figure,
    radius: float,
    center_y: float,
    start_angle: float,
    end_angle: float,
) -> None:
    angles = np.linspace(start_angle, end_angle, 80)
    points = [
        (radius * np.cos(angle), center_y + radius * np.sin(angle))
        for angle in angles
    ]
    path = "M " + " L ".join(f"{x:.4f},{y:.4f}" for x, y in points)
    fig.add_shape(
        type="path",
        path=path,
        xref="x",
        yref="y",
        line=dict(color=_LINE_COLOR, width=_LINE_WIDTH),
    )


def draw_court(fig: go.Figure) -> go.Figure:
    """Agrega las marcas de media cancha en coordenadas NBA (pies)."""
    fig.add_shape(
        type="rect",
        x0=-25,
        y0=0,
        x1=25,
        y1=47,
        line=dict(color=_LINE_COLOR, width=2),
    )
    fig.add_shape(
        type="rect",
        x0=-8,
        y0=0,
        x1=8,
        y1=19,
        line=dict(color=_LINE_COLOR, width=_LINE_WIDTH),
    )
    fig.add_shape(
        type="circle",
        x0=-6,
        y0=13,
        x1=6,
        y1=25,
        line=dict(color=_LINE_COLOR, width=_LINE_WIDTH),
    )
    fig.add_shape(
        type="circle",
        x0=-0.75,
        y0=4.5,
        x1=0.75,
        y1=6,
        line=dict(color=_LINE_COLOR, width=_LINE_WIDTH),
    )
    fig.add_shape(
        type="line",
        x0=-3,
        y0=4,
        x1=3,
        y1=4,
        line=dict(color=_LINE_COLOR, width=_LINE_WIDTH),
    )

    hoop_y = 5.25
    restricted_radius = 4
    _add_arc(fig, restricted_radius, hoop_y, 0, pi)

    three_point_radius = 23.75
    corner_x = 22
    corner_y = hoop_y + sqrt(three_point_radius**2 - corner_x**2)
    for x in (-corner_x, corner_x):
        fig.add_shape(
            type="line",
            x0=x,
            y0=0,
            x1=x,
            y1=corner_y,
            line=dict(color=_LINE_COLOR, width=_LINE_WIDTH),
        )
    _add_arc(
        fig,
        three_point_radius,
        hoop_y,
        acos(corner_x / three_point_radius),
        acos(-corner_x / three_point_radius),
    )
    _add_arc(fig, 6, 47, pi, 2 * pi)

    fig.update_xaxes(range=[-25, 25], visible=False, showgrid=False, zeroline=False)
    fig.update_yaxes(
        range=[0, 47],
        visible=False,
        showgrid=False,
        zeroline=False,
        scaleanchor="x",
        scaleratio=1,
    )
    return fig
