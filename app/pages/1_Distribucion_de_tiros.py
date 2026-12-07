"""Compara la proporción de tiros de dos y tres puntos."""

import plotly.graph_objects as go
import streamlit as st

from data_access import (
    load_season_summary,
    load_zone_family_mix,
    render_shot_filters,
)
from story import (
    render_filtered_notice,
    render_next_step,
    render_story_intro,
    season_color,
)


st.title("Distribución de tiros")
filters = render_shot_filters("distribution")
summary = load_season_summary(filters)
family_mix = load_zone_family_mix(filters)

if summary.empty:
    st.info("No hay tiros para los filtros seleccionados.")
    st.stop()

available_years = summary["season_year"].tolist()
if len(available_years) < 2:
    st.info("Los filtros seleccionados solo tienen datos de una temporada.")

summary_by_year = summary.set_index("season_year")
latest_year = available_years[-1]
latest = summary_by_year.loc[latest_year]
previous = summary_by_year.loc[available_years[0]] if len(available_years) > 1 else None
volume_subject = "jugador" if filters.player_name else "equipo"

if previous is not None:
    headline = (
        f"El triple pasó de {previous['pct_three']:.1%} a {latest['pct_three']:.1%} "
        f"de los tiros, y los triples por {volume_subject} y partido de "
        f"{previous['fg3a_per_team_game']:.1f} a {latest['fg3a_per_team_game']:.1f}."
    )
else:
    headline = f"Con estos filtros solo hay datos de {latest_year}."
render_story_intro(
    "Paso 1 de la historia · Qué cambió",
    headline,
    "la parte roja (triples) del gráfico apilado y, debajo, qué familias de "
    "zona pierden peso (media distancia) y cuáles ganan (triples y pintura).",
)
render_filtered_notice(filters)

metric_columns = st.columns(6)
metric_columns[0].metric(
    f"Tiros de 3 · {latest_year}",
    f"{latest['pct_three']:.1%}",
    delta=(
        f"{(latest['pct_three'] - previous['pct_three']) * 100:+.1f} pp"
        if previous is not None
        else None
    ),
)
metric_columns[1].metric(
    f"FG% · {latest_year}",
    f"{latest['fg_pct']:.1%}",
    delta=(
        f"{(latest['fg_pct'] - previous['fg_pct']) * 100:+.1f} pp"
        if previous is not None
        else None
    ),
)
metric_columns[2].metric(
    f"eFG% · {latest_year}",
    f"{latest['efg_pct']:.1%}",
    delta=(
        f"{(latest['efg_pct'] - previous['efg_pct']) * 100:+.1f} pp"
        if previous is not None
        else None
    ),
)
metric_columns[3].metric(
    f"Puntos por tiro · {latest_year}",
    f"{latest['points_per_shot']:.2f}",
    delta=(
        f"{latest['points_per_shot'] - previous['points_per_shot']:+.2f}"
        if previous is not None
        else None
    ),
)
metric_columns[4].metric(
    f"FGA por {volume_subject} y partido · {latest_year}",
    f"{latest['fga_per_team_game']:.1f}",
    delta=(
        f"{latest['fga_per_team_game'] - previous['fga_per_team_game']:+.1f}"
        if previous is not None
        else None
    ),
)
metric_columns[5].metric(
    f"3PA por {volume_subject} y partido · {latest_year}",
    f"{latest['fg3a_per_team_game']:.1f}",
    delta=(
        f"{latest['fg3a_per_team_game'] - previous['fg3a_per_team_game']:+.1f}"
        if previous is not None
        else None
    ),
)

share_figure = go.Figure()
share_figure.add_trace(
    go.Bar(
        name="2 puntos",
        x=summary["season_year"].astype(str),
        y=(1 - summary["pct_three"]) * 100,
        marker_color="#2166AC",
        texttemplate="%{y:.1f}%",
        textposition="inside",
        hovertemplate="%{x}<br>Tiros de 2: %{y:.1f}%<extra></extra>",
    )
)
share_figure.add_trace(
    go.Bar(
        name="3 puntos",
        x=summary["season_year"].astype(str),
        y=summary["pct_three"] * 100,
        marker_color="#B2182B",
        texttemplate="%{y:.1f}%",
        textposition="inside",
        hovertemplate="%{x}<br>Tiros de 3: %{y:.1f}%<extra></extra>",
    )
)
share_figure.update_layout(
    title="Proporción de intentos de 2 y 3 puntos",
    barmode="stack",
    yaxis=dict(title="% de intentos", range=[0, 100], ticksuffix="%"),
    xaxis_title="Temporada",
    height=430,
)

family_order = [
    family
    for family in (
        "Aro",
        "Pintura",
        "Media distancia",
        "Triple de esquina",
        "Triple frontal",
        "Campo propio",
    )
    if family_mix["zone_family"].eq(family).any()
]
family_figure = go.Figure()
for year in sorted(family_mix["season_year"].unique()):
    family_rows = (
        family_mix.loc[family_mix["season_year"].eq(year)]
        .set_index("zone_family")
        .reindex(family_order, fill_value=0)
    )
    family_figure.add_trace(
        go.Bar(
            name=str(year),
            y=family_order,
            x=family_rows["pct_of_season"],
            orientation="h",
            marker_color=season_color(year),
            texttemplate="%{x:.1f}%",
            textposition="outside",
            cliponaxis=False,
            customdata=family_rows["shot_count"],
            hovertemplate=(
                "Familia: %{y}<br>Temporada: "
                + str(year)
                + "<br>Parte de los intentos: %{x:.2f}%"
                + "<br>Intentos: %{customdata:,}<extra></extra>"
            ),
        )
    )
max_family_share = max(family_mix["pct_of_season"].max(), 1)
family_figure.update_layout(
    title="¿Qué parte de todos los tiros corresponde a cada familia?",
    barmode="group",
    xaxis=dict(
        title="% del total de intentos filtrados",
        range=[0, max_family_share * 1.25],
        ticksuffix="%",
    ),
    yaxis=dict(
        title="",
        categoryorder="array",
        categoryarray=family_order,
        autorange="reversed",
    ),
    height=470,
    legend_title="Temporada",
    margin=dict(l=20, r=56, t=56, b=24),
)

st.plotly_chart(share_figure, width="stretch")
st.plotly_chart(family_figure, width="stretch")

st.caption(
    "Cada barra es el porcentaje de todos los tiros de esa temporada y filtros "
    "que pertenece a la familia; no es el porcentaje de acierto. Pasá el cursor "
    "para ver también la cantidad de intentos."
)

render_next_step(
    "pages/2_Desplazamiento_espacial.py",
    "Siguiente: dónde se movieron esos tiros en la cancha",
)
