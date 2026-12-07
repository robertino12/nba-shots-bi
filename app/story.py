"""Piezas compartidas del storytelling: colores, mensajes y navegación."""

import streamlit as st

from data_access import ShotFilters


SEASON_COLORS = {2004: "#2166AC", 2024: "#B2182B"}
NEUTRAL_COLOR = "#999999"


def season_color(year: int) -> str:
    return SEASON_COLORS.get(int(year), NEUTRAL_COLOR)


def is_league_view(filters: ShotFilters) -> bool:
    """True si no hay filtros: los mensajes fijos de la historia solo valen para la liga."""
    return filters == ShotFilters()


def render_story_intro(step: str, headline: str, what_to_look: str) -> None:
    """Mensaje de la página (la conclusión) y qué gráfico mirar para verla."""
    st.caption(step)
    st.markdown(f"#### {headline}")
    st.markdown(f"**Qué mirar:** {what_to_look}")


def render_filtered_notice(filters: ShotFilters) -> None:
    if not is_league_view(filters):
        st.caption(
            "Con filtros activos, las cifras y el mensaje de esta página se "
            "recalculan para la selección."
        )


def render_next_step(page: str, label: str) -> None:
    st.divider()
    st.page_link(page, label=label, icon=":material/arrow_forward:")
