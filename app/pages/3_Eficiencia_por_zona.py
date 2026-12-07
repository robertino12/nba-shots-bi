"""Compara el porcentaje de acierto y los puntos por tiro de cada zona."""

import plotly.graph_objects as go
import streamlit as st

from data_access import load_zone_efficiency, render_shot_filters
from story import (
    is_league_view,
    render_filtered_notice,
    render_next_step,
    render_story_intro,
    season_color,
)


st.title("Eficiencia por zona")
filters = render_shot_filters("efficiency")
efficiency = load_zone_efficiency(filters)

if efficiency.empty:
    st.info("No hay tiros para los filtros seleccionados.")
    st.stop()

family_order = (
    efficiency.groupby("zone_family")["shot_count"]
    .sum()
    .sort_values(ascending=False)
    .index.tolist()
)
years = sorted(efficiency["season_year"].unique())
latest_year = years[-1]
latest_points = efficiency.loc[efficiency["season_year"].eq(latest_year)].set_index(
    "zone_family"
)["points_per_shot"]
story_families = [
    family
    for family in ("Aro", "Triple de esquina", "Triple frontal", "Media distancia")
    if family in latest_points.index
]
headline = (
    f"En {latest_year}, puntos por tiro: "
    + "; ".join(f"{family} {latest_points[family]:.2f}" for family in story_families)
    + "."
)
if is_league_view(filters):
    headline += (
        " La media distancia acierta parecido al triple pero vale un punto menos: "
        "la liga movió volumen hacia los tiros que más rinden."
    )
render_story_intro(
    "Paso 3 de la historia · Por qué tiene sentido",
    headline,
    "el gráfico de la derecha. El FG% solo cuenta canastas; los puntos por tiro "
    "suman el valor del triple y muestran qué zona conviene.",
)
render_filtered_notice(filters)

fg_figure = go.Figure()
points_figure = go.Figure()
for year in years:
    season = efficiency.loc[efficiency["season_year"].eq(year)].set_index(
        "zone_family"
    )
    families = [family for family in family_order if family in season.index]
    fg_figure.add_trace(
        go.Bar(
            name=str(year),
            x=families,
            y=season.loc[families, "fg_pct"],
            marker_color=season_color(year),
            customdata=season.loc[families, "shot_count"],
            hovertemplate=(
                "Zona: %{x}<br>FG%: %{y:.1%}<br>"
                "Intentos: %{customdata:,}<extra></extra>"
            ),
        )
    )
    points_figure.add_trace(
        go.Bar(
            name=str(year),
            x=families,
            y=season.loc[families, "points_per_shot"],
            marker_color=season_color(year),
            customdata=season.loc[families, "shot_count"],
            hovertemplate=(
                "Zona: %{x}<br>Puntos por tiro: %{y:.2f}<br>"
                "Intentos: %{customdata:,}<extra></extra>"
            ),
        )
    )

fg_figure.update_layout(
    title="Porcentaje de acierto (FG%) por familia",
    barmode="group",
    yaxis=dict(title="FG%", tickformat=".0%"),
    xaxis_title="Familia de zona",
    height=520,
    legend_title="Temporada",
)
points_figure.update_layout(
    title="Puntos por tiro por familia",
    barmode="group",
    yaxis_title="Puntos por tiro",
    xaxis_title="Familia de zona",
    height=520,
    legend_title="Temporada",
)

left, right = st.columns(2)
with left:
    st.plotly_chart(fg_figure, width="stretch")
with right:
    st.plotly_chart(points_figure, width="stretch")

render_next_step(
    "pages/4_Impacto_en_franquicias_y_jugadores.py",
    "Siguiente: quiénes lideraron el cambio",
)
