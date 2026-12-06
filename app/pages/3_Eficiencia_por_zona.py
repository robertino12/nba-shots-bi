"""Compara el porcentaje de acierto y los puntos por tiro de cada zona."""

import plotly.graph_objects as go
import streamlit as st

from data_access import load_zone_efficiency, render_shot_filters


st.title("Eficiencia por zona")
st.markdown(
    "¿Cómo evolucionó la eficiencia de tiro? El FG% muestra cuántos intentos "
    "entran; los puntos por tiro incorporan el valor adicional de los triples."
)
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

fg_figure = go.Figure()
points_figure = go.Figure()
season_colors = {2004: "#2166AC", 2024: "#B2182B"}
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
            marker_color=season_colors.get(year, "#999999"),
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
            marker_color=season_colors.get(year, "#999999"),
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

st.caption(
    "Las tasas se calculan como cociente de sumas y los intentos del hover "
    "permiten interpretar el tamaño de cada muestra. Campo propio se conserva "
    "como una familia separada."
)
