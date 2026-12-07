"""Cierre de la historia: hallazgos, recomendaciones y limitaciones."""

import streamlit as st

from data_access import (
    ShotFilters,
    load_season_summary,
    load_zone_efficiency,
    load_zone_family_mix,
)
from story import render_story_intro


st.title("Conclusiones para la toma de decisiones")

league = ShotFilters()
summary = load_season_summary(league).set_index("season_year")
family_mix = load_zone_family_mix(league).pivot(
    index="zone_family", columns="season_year", values="pct_of_season"
)
efficiency = load_zone_efficiency(league).pivot(
    index="zone_family", columns="season_year", values="points_per_shot"
)

old, new = summary.loc[2004], summary.loc[2024]
points = efficiency[2024]

render_story_intro(
    "Paso 5 de la historia · Qué hacer con esto",
    "La liga movió sus tiros hacia el aro y el triple, que son los que más "
    "puntos dan por intento, y abandonó la media distancia.",
    "los cuatro hallazgos y las recomendaciones de abajo. Las cifras son de "
    "toda la liga (esta página no usa filtros).",
)

st.subheader("Lo que encontramos")
st.markdown(
    f"""
1. **Qué cambió.** El triple pasó de **{old['pct_three']:.1%}** a
   **{new['pct_three']:.1%}** de los tiros: de {old['fg3a_per_team_game']:.1f} a
   {new['fg3a_per_team_game']:.1f} triples por equipo y partido.
2. **Dónde.** La media distancia cayó de **{family_mix.loc['Media distancia', 2004]:.1f}%**
   a **{family_mix.loc['Media distancia', 2024]:.1f}%**. Los triples de esquina
   ({family_mix.loc['Triple de esquina', 2004]:.1f}% → {family_mix.loc['Triple de esquina', 2024]:.1f}%)
   y frontales ({family_mix.loc['Triple frontal', 2004]:.1f}% → {family_mix.loc['Triple frontal', 2024]:.1f}%)
   se duplicaron.
3. **Por qué tiene sentido.** En 2024 un tiro en el aro rinde
   **{points['Aro']:.2f}** puntos, un triple de esquina **{points['Triple de esquina']:.2f}**
   y uno frontal **{points['Triple frontal']:.2f}**, contra **{points['Media distancia']:.2f}**
   de la media distancia. Con la nueva mezcla, el eFG% pasó de
   **{old['efg_pct']:.1%}** a **{new['efg_pct']:.1%}** y los puntos por intento de
   {old['points_per_shot']:.2f} a {new['points_per_shot']:.2f}.
4. **Quiénes.** El cambio es de toda la liga, no de unos pocos equipos: en
   2024 la franquicia que menos triples tira supera a la que más tiraba en 2004
   (página 4).
"""
)

st.subheader("Qué le diríamos a un cuerpo técnico")
st.markdown(
    f"""
- **Construir el ataque sobre el aro y el triple.** Son los tiros con más
  puntos por intento ({points['Aro']:.2f} y {points['Triple de esquina']:.2f}–{points['Triple frontal']:.2f}).
- **Dentro del triple, buscar la esquina.** Rinde más que el frontal
  ({points['Triple de esquina']:.2f} vs. {points['Triple frontal']:.2f}) y sigue siendo
  solo el {family_mix.loc['Triple de esquina', 2024]:.1f}% de los tiros.
- **Valorar a los tiradores.** Con {new['fg3a_per_team_game']:.1f} triples por
  equipo y partido, un jugador que no amenaza desde afuera limita el ataque.
- **Usar la media distancia como recurso, no como base.** Rinde
  {points['Media distancia']:.2f} por intento: sirve al final de la posesión o
  contra defensas que cierran aro y triple, no como primera opción.
"""
)

st.subheader("Límites de estas conclusiones")
st.markdown(
    """
- Comparamos **dos temporadas regulares** (2003-04 y 2023-24): vemos el antes y
  el después, no la evolución año a año ni los playoffs.
- Los puntos por tiro miden solo tiros de campo: no incluyen **tiros libres**
  ni faltas recibidas, que suman valor al tiro cerca del aro.
- No hay datos de **defensa** (distancia del defensor): un tiro de media
  distancia abierto puede rendir más que el promedio de su zona.
- Los rendimientos son promedios de liga: cada equipo debe compararlos con sus
  propios jugadores (por eso el portal tiene filtros de franquicia y jugador).
"""
)

st.divider()
st.page_link(
    "streamlit_app.py",
    label="Volver a la portada",
    icon=":material/home:",
)
