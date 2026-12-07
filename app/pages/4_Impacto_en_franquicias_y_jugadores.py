"""Muestra qué franquicias y jugadores lideraron el volumen de triples."""

import plotly.graph_objects as go
import streamlit as st

from data_access import (
    load_franchise_impact,
    load_player_impact,
    render_shot_filters,
)
from story import (
    render_filtered_notice,
    render_next_step,
    render_story_intro,
    season_color,
)


st.title("Impacto en franquicias y jugadores")
filters = render_shot_filters(
    "impact",
    include_franchise=False,
    include_player=False,
)
franchises = load_franchise_impact(filters)
players = load_player_impact(filters)

if franchises.empty or players.empty:
    st.info("No hay tiros para los filtros de período seleccionados.")
    st.stop()

league_average = franchises.groupby("season_year")["fg3a_per_game"].mean()
years = league_average.index.tolist()

if len(years) > 1:
    per_franchise = franchises.pivot(
        index="franchise_name",
        columns="season_year",
        values="fg3a_per_game",
    ).dropna()
    change = per_franchise[years[-1]] - per_franchise[years[0]]
    riser = change.idxmax()
    least = change.idxmin()
    leader_old = players.loc[players["season_year"].eq(years[0])].iloc[0]
    leader_new = players.loc[players["season_year"].eq(years[-1])].iloc[0]
    headline = (
        f"Todas las franquicias tiran más triples: la que menos subió ({least}) "
        f"sumó {change[least]:+.1f} por partido y la que más ({riser}), "
        f"{change[riser]:+.1f}. El líder individual pasó de {leader_old['fg3a']:,.0f} "
        f"triples intentados ({leader_old['player_name']}) a "
        f"{leader_new['fg3a']:,.0f} ({leader_new['player_name']})."
    )
    if change.min() <= 0:
        headline = (
            f"La franquicia que más subió fue {riser} ({change[riser]:+.1f} triples "
            f"por partido). El líder individual pasó de {leader_old['fg3a']:,.0f} "
            f"triples intentados ({leader_old['player_name']}) a "
            f"{leader_new['fg3a']:,.0f} ({leader_new['player_name']})."
        )
else:
    headline = "Con estos filtros solo hay datos de una temporada."
render_story_intro(
    "Paso 4 de la historia · Quiénes lo lideraron",
    headline,
    "la escala de los dos rankings: compará el primer equipo de 2004 con el "
    "décimo de 2024. En las tablas, cuántos triples intenta un líder de cada "
    "temporada.",
)
render_filtered_notice(filters)
if len(years) > 1:
    latest, previous = league_average.iloc[-1], league_average.iloc[0]
    st.metric(
        "Promedio de triples por franquicia y partido",
        f"{latest:.1f}",
        delta=f"{latest - previous:+.1f} vs. {years[0]}",
    )

st.subheader("Franquicias: triples por partido")
st.caption(
    "El promedio usa los partidos con tiros que cumplen los filtros de período."
)
team_columns = st.columns(min(len(years), 2))
for column, year in zip(team_columns, years):
    top_franchises = (
        franchises.loc[franchises["season_year"].eq(year)]
        .nlargest(10, "fg3a_per_game")
        .sort_values("fg3a_per_game")
    )
    figure = go.Figure(
        go.Bar(
            x=top_franchises["fg3a_per_game"],
            y=top_franchises["franchise_name"],
            orientation="h",
            marker_color=season_color(year),
            text=top_franchises["fg3a_per_game"].map(lambda value: f"{value:.1f}"),
            textposition="outside",
            cliponaxis=False,
            customdata=top_franchises["games"],
            hovertemplate=(
                "%{y}<br>Triples por partido: %{x:.1f}<br>"
                "Partidos: %{customdata}<extra></extra>"
            ),
        )
    )
    figure.update_layout(
        title=f"Top 10 · {year}",
        xaxis_title="Triples intentados por partido",
        height=520,
        margin=dict(l=8, r=42, t=48, b=24),
    )
    with column:
        st.plotly_chart(figure, width="stretch")

st.subheader("Jugadores: líderes en triples intentados")
player_columns = st.columns(min(len(years), 2))
for column, year in zip(player_columns, years):
    leaders = players.loc[players["season_year"].eq(year)].head(10)
    display = leaders[
        ["player_name", "fga", "fg3a", "fg3a_per_game", "fg3_pct", "efg_pct"]
    ].rename(
        columns={
            "player_name": "Jugador",
            "fga": "FGA",
            "fg3a": "3PA",
            "fg3a_per_game": "3PA/partido",
            "fg3_pct": "3P%",
            "efg_pct": "eFG%",
        }
    )
    with column:
        st.markdown(f"**{year}**")
        st.dataframe(
            display,
            hide_index=True,
            width="stretch",
            column_config={
                "3PA/partido": st.column_config.NumberColumn(format="%.1f"),
                "3P%": st.column_config.NumberColumn(format="%.1%"),
                "eFG%": st.column_config.NumberColumn(format="%.1%"),
            },
        )

st.caption(
    "Los líderes individuales se ordenan por intentos de triple (3PA); 3P% y "
    "eFG% agregan eficiencia para contextualizar el volumen."
)

render_next_step(
    "pages/5_Conclusiones.py",
    "Siguiente: qué hacer con estos hallazgos",
)
