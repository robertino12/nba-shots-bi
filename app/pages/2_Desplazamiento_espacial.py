"""Comparacion espacial de los tiros entre 2004 y 2024."""

from pathlib import Path

import pandas as pd
import streamlit as st

from shot_charts import build_shot_heatmaps
from zone_charts import build_zone_comparison


@st.cache_data
def load_season_shots() -> tuple[pd.DataFrame, pd.DataFrame]:
    raw_data = Path(__file__).resolve().parents[2] / "data" / "raw"
    shots_2004 = pd.read_csv(
        raw_data / "NBA_2004_Shots.csv",
        usecols=["LOC_X", "LOC_Y", "BASIC_ZONE", "ZONE_NAME"],
    )
    shots_2024 = pd.read_csv(
        raw_data / "NBA_2024_Shots.csv",
        usecols=["LOC_X", "LOC_Y", "BASIC_ZONE", "ZONE_NAME"],
    )
    return shots_2004, shots_2024


st.title("Desplazamiento espacial de los tiros")
st.markdown(
    "Los colores y porcentajes muestran qué parte de todos los intentos corresponde "
    "a cada zona del TP. Las dos canchas usan la misma escala; izquierda y derecha "
    "siguen la perspectiva del jugador que tira."
)

season_2004, season_2024 = load_season_shots()
court_2004, court_2024, zone_difference, outside_map_note = build_zone_comparison(
    season_2004,
    season_2024,
)
heatmap_2004, heatmap_2024, difference_heatmap = build_shot_heatmaps(
    season_2004,
    season_2024,
)

left, right = st.columns(2)
with left:
    st.plotly_chart(court_2004, width="stretch")
with right:
    st.plotly_chart(court_2024, width="stretch")

st.caption(
    f"{outside_map_note} La escala de color es compartida. "
    "Los límites de los sectores son esquemáticos; los porcentajes se calculan "
    "con las categorías oficiales del CSV."
)
st.plotly_chart(zone_difference, width="stretch")

st.caption(
    "Los 141 tiros con `BASIC_ZONE = Above the Break 3` y "
    "`ZONE_NAME = Back Court` se muestran aparte porque el CSV no permite "
    "asignarles uno de los cinco sectores angulares sin inventar su ubicacion."
)

with st.expander("Ver heatmaps por coordenadas"):
    st.markdown(
        "Cada celda muestra su proporcion sobre todos los intentos de la temporada. "
        "Se omiten del dibujo los tiros con `LOC_Y > 47`."
    )
    left, right = st.columns(2)
    with left:
        st.plotly_chart(heatmap_2004, width="stretch")
    with right:
        st.plotly_chart(heatmap_2024, width="stretch")
    st.plotly_chart(difference_heatmap, width="stretch")
