"""Compara la distribución espacial de los tiros entre ambas temporadas."""

import pandas as pd
import streamlit as st

from data_access import (
    load_zone_sectors,
    render_shot_filters,
)
from story import (
    render_filtered_notice,
    render_next_step,
    render_story_intro,
)
from zone_charts import build_zone_comparison


st.title("Desplazamiento espacial de los tiros")
filters = render_shot_filters("spatial")
sectors = load_zone_sectors(filters)

available_years = set(sectors["season_year"].tolist())
if not {2004, 2024}.issubset(available_years):
    st.warning(
        "Los filtros deben incluir tiros de 2004 y 2024 para comparar el "
        "desplazamiento espacial. Probá quitar el filtro de jugador o franquicia."
    )
    st.stop()

sectors_2004 = sectors.loc[sectors["season_year"].eq(2004)].copy()
sectors_2024 = sectors.loc[sectors["season_year"].eq(2024)].copy()
court_2004, court_2024, zone_difference, outside_map_note = build_zone_comparison(
    sectors_2004,
    sectors_2024,
)


def _sector_share(
    season: pd.DataFrame,
    sector_orders: tuple[int, ...],
) -> float:
    selected = season.loc[
        season["zone_sector_order"].isin(sector_orders),
        "pct_of_season",
    ]
    return float(selected.sum())


midrange_2004 = _sector_share(sectors_2004, (3, 4, 5, 6, 7))
midrange_2024 = _sector_share(sectors_2024, (3, 4, 5, 6, 7))
restricted_2004 = _sector_share(sectors_2004, (1,))
restricted_2024 = _sector_share(sectors_2024, (1,))
above_break_2004 = _sector_share(sectors_2004, (9, 10, 11, 13))
above_break_2024 = _sector_share(sectors_2024, (9, 10, 11, 13))

render_story_intro(
    "Paso 2 de la historia · Dónde",
    f"La media distancia pasó de {midrange_2004:.1f}% a {midrange_2024:.1f}% de "
    f"los tiros y el triple sobre el arco, de {above_break_2004:.1f}% a "
    f"{above_break_2024:.1f}%.",
    "las dos canchas lado a lado (el color se apaga entre la pintura y la línea "
    "de tres) y el gráfico de cambio: barras azules = sectores que perdieron "
    "tiros, rojas = sectores que ganaron.",
)
render_filtered_notice(filters)

insights = st.columns(3)
insights[0].metric(
    "Media distancia · 2024",
    f"{midrange_2024:.1f}%",
    delta=f"{midrange_2024 - midrange_2004:+.1f} pp vs. 2004",
    delta_color="normal",
)
insights[1].metric(
    "Restricted Area · 2024",
    f"{restricted_2024:.1f}%",
    delta=f"{restricted_2024 - restricted_2004:+.1f} pp vs. 2004",
    delta_color="off",
)
insights[2].metric(
    "Above the break 3 · 2024",
    f"{above_break_2024:.1f}%",
    delta=f"{above_break_2024 - above_break_2004:+.1f} pp vs. 2004",
)

left, right = st.columns(2)
with left:
    st.plotly_chart(court_2004, width="stretch")
with right:
    st.plotly_chart(court_2024, width="stretch")

st.caption(
    f"{outside_map_note} La escala de color es compartida. Los límites de los "
    "sectores de la cancha son esquemáticos; sus porcentajes son los del ETL."
)
st.plotly_chart(zone_difference, width="stretch")

off_court = sectors.loc[sectors["zone_sector_order"].gt(12)]
off_court_counts = off_court.pivot(
    index="zone_sector",
    columns="season_year",
    values="shot_count",
).fillna(0)
off_court_note = "; ".join(
    f"{sector}: {int(counts.get(2004, 0)):,} (2004), "
    f"{int(counts.get(2024, 0)):,} (2024)"
    for sector, counts in off_court_counts.iterrows()
)
st.caption(
    "Sectores que se muestran fuera de la cancha esquemática —intentos por "
    f"temporada—: {off_court_note}."
)

render_next_step(
    "pages/3_Eficiencia_por_zona.py",
    "Siguiente: por qué tiene sentido tirar desde esas zonas",
)
