"""Punto de entrada del portal Streamlit: portada y recorrido de la historia."""

import streamlit as st

from data_access import ShotFilters, load_season_summary, load_zone_family_mix


st.set_page_config(page_title="NBA Shots 2004 vs 2024", layout="wide")
st.title("La evolución del tiro en la NBA (2004 vs. 2024)")
st.markdown(
    "Comparamos **todos los tiros de campo de temporada regular** de 2003-04 y "
    "2023-24 para responder una pregunta: **¿cómo cambió la forma de atacar en "
    "veinte años y por qué tiene sentido?**"
)

league = ShotFilters()
summary = load_season_summary(league).set_index("season_year")
family_mix = load_zone_family_mix(league).set_index(["season_year", "zone_family"])


def _midrange_share(year: int) -> float:
    return float(family_mix.loc[(year, "Media distancia"), "pct_of_season"])


old, new = summary.loc[2004], summary.loc[2024]
headlines = st.columns(3)
headlines[0].metric(
    "Triples sobre el total de tiros · 2024",
    f"{new['pct_three']:.1%}",
    delta=f"{(new['pct_three'] - old['pct_three']) * 100:+.1f} pp vs. 2004",
)
headlines[1].metric(
    "Tiros de media distancia · 2024",
    f"{_midrange_share(2024):.1f}%",
    delta=f"{_midrange_share(2024) - _midrange_share(2004):+.1f} pp vs. 2004",
    delta_color="off",
)
headlines[2].metric(
    "eFG% (acierto ajustado por el triple) · 2024",
    f"{new['efg_pct']:.1%}",
    delta=f"{(new['efg_pct'] - old['efg_pct']) * 100:+.1f} pp vs. 2004",
)
st.markdown(
    f"En una frase: la liga cambió tiros de media distancia por triples y tiros "
    f"cerca del aro, y cada tiro pasó a valer más "
    f"({old['points_per_shot']:.2f} → {new['points_per_shot']:.2f} puntos por intento)."
)

st.subheader("Recorrido")
st.page_link(
    "pages/1_Distribucion_de_tiros.py",
    label="1 · Qué cambió: la proporción de tiros de 2 y de 3",
)
st.page_link(
    "pages/2_Desplazamiento_espacial.py",
    label="2 · Dónde: el mapa de tiros se vació en la media distancia",
)
st.page_link(
    "pages/3_Eficiencia_por_zona.py",
    label="3 · Por qué tiene sentido: puntos por tiro de cada zona",
)
st.page_link(
    "pages/4_Impacto_en_franquicias_y_jugadores.py",
    label="4 · Quiénes lo lideraron: franquicias y jugadores",
)
st.page_link(
    "pages/5_Conclusiones.py",
    label="5 · Qué hacer con esto: conclusiones para la toma de decisiones",
)
st.caption(
    "Fuente: 189.803 tiros (2004) y 218.701 (2024), integrados en un modelo "
    "estrella en DuckDB. Cada página tiene filtros de franquicia, jugador y "
    "contexto de juego en la barra lateral."
)
