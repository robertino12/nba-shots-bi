"""Consultas y filtros compartidos para el portal."""

from dataclasses import dataclass
from pathlib import Path

import duckdb
import pandas as pd
import streamlit as st


_DATABASE_PATH = Path(__file__).resolve().parents[1] / "db" / "nba.duckdb"


@dataclass(frozen=True)
class ShotFilters:
    franchise_name: str | None = None
    player_name: str | None = None
    period_label: str | None = None
    time_bucket: str | None = None


def _query(sql: str, parameters: list[object] | None = None) -> pd.DataFrame:
    if not _DATABASE_PATH.is_file():
        raise FileNotFoundError(
            f"No se encontró la base {_DATABASE_PATH}. Ejecutá `python etl/run_all.py`."
        )

    connection = duckdb.connect(str(_DATABASE_PATH), read_only=True)
    try:
        return connection.execute(sql, parameters or []).fetchdf()
    finally:
        connection.close()


def _filtered_from(
    filters: ShotFilters,
    include_context: bool = True,
) -> tuple[str, list[object]]:
    conditions: list[str] = []
    parameters: list[object] = []
    if filters.franchise_name is not None:
        conditions.append("franchise_name = ?")
        parameters.append(filters.franchise_name)
    if filters.player_name is not None:
        conditions.append("player_name = ?")
        parameters.append(filters.player_name)
    if include_context and filters.period_label is not None:
        conditions.append("period_label = ?")
        parameters.append(filters.period_label)
    if include_context and filters.time_bucket is not None:
        conditions.append("time_bucket = ?")
        parameters.append(filters.time_bucket)

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    return where_clause, parameters


@st.cache_data
def load_filter_options() -> dict[str, list[str]]:
    franchises = _query(
        "SELECT DISTINCT franchise_name FROM vw_shots_enriched "
        "ORDER BY franchise_name"
    )
    players = _query(
        "SELECT DISTINCT player_name FROM vw_shots_enriched ORDER BY player_name"
    )
    periods = _query(
        "SELECT period_label, MIN(quarter) AS first_quarter "
        "FROM dim_context GROUP BY period_label ORDER BY first_quarter"
    )
    time_buckets = _query(
        "SELECT time_bucket FROM dim_context GROUP BY time_bucket "
        "ORDER BY MIN(time_bucket_order)"
    )
    return {
        "franchises": franchises["franchise_name"].tolist(),
        "players": players["player_name"].tolist(),
        "periods": periods["period_label"].tolist(),
        "time_buckets": time_buckets["time_bucket"].tolist(),
    }


def render_shot_filters(
    key_prefix: str,
    include_franchise: bool = True,
    include_player: bool = True,
) -> ShotFilters:
    options = load_filter_options()
    franchise_name = None
    player_name = None
    period_label = None
    time_bucket = None

    if include_franchise:
        selected = st.sidebar.selectbox(
            "Franquicia",
            ["Todas", *options["franchises"]],
            key=f"{key_prefix}_franchise",
        )
        franchise_name = None if selected == "Todas" else selected

    if include_player:
        selected = st.sidebar.selectbox(
            "Jugador",
            ["Todos", *options["players"]],
            key=f"{key_prefix}_player",
        )
        player_name = None if selected == "Todos" else selected

    selected = st.sidebar.selectbox(
        "Período",
        ["Todos", *options["periods"]],
        key=f"{key_prefix}_period",
    )
    period_label = None if selected == "Todos" else selected

    selected = st.sidebar.selectbox(
        "Momento del período",
        ["Todo el período", *options["time_buckets"]],
        key=f"{key_prefix}_time_bucket",
    )
    time_bucket = None if selected == "Todo el período" else selected

    return ShotFilters(
        franchise_name=franchise_name,
        player_name=player_name,
        period_label=period_label,
        time_bucket=time_bucket,
    )


@st.cache_data
def load_spatial_coordinates(filters: ShotFilters) -> pd.DataFrame:
    where_clause, parameters = _filtered_from(filters)
    return _query(
        "SELECT season_year, loc_x AS LOC_X, loc_y AS LOC_Y "
        f"FROM vw_shots_enriched {where_clause}",
        parameters,
    )


@st.cache_data
def load_zone_sectors(filters: ShotFilters) -> pd.DataFrame:
    where_clause, parameters = _filtered_from(filters)
    return _query(
        f"""
        WITH filtered AS (
            SELECT season_year, season_label, shot_attempt,
                   zone_sector, zone_sector_order
            FROM vw_shots_enriched
            {where_clause}
        ),
        season_totals AS (
            SELECT season_year, MAX(season_label) AS season_label,
                   SUM(shot_attempt) AS total_attempts
            FROM filtered
            GROUP BY season_year
        ),
        sector_counts AS (
            SELECT season_year, zone_sector, zone_sector_order,
                   SUM(shot_attempt) AS shot_count
            FROM filtered
            GROUP BY season_year, zone_sector, zone_sector_order
        ),
        sectors AS (
            SELECT DISTINCT zone_sector, zone_sector_order
            FROM dim_zone
        )
        SELECT totals.season_year, totals.season_label,
               sectors.zone_sector, sectors.zone_sector_order,
               COALESCE(counts.shot_count, 0) AS shot_count,
               100.0 * COALESCE(counts.shot_count, 0)
                   / totals.total_attempts AS pct_of_season
        FROM season_totals AS totals
        CROSS JOIN sectors
        LEFT JOIN sector_counts AS counts
          ON counts.season_year = totals.season_year
         AND counts.zone_sector = sectors.zone_sector
         AND counts.zone_sector_order = sectors.zone_sector_order
        WHERE sectors.zone_sector_order BETWEEN 1 AND 14
        ORDER BY totals.season_year, sectors.zone_sector_order
        """,
        parameters,
    )


@st.cache_data
def load_season_summary(filters: ShotFilters) -> pd.DataFrame:
    where_clause, parameters = _filtered_from(filters)
    eligible_games_clause, eligible_games_parameters = _filtered_from(
        filters,
        include_context=False,
    )
    teams_per_game = 1 if filters.franchise_name or filters.player_name else 2
    return _query(
        f"""
        WITH filtered AS (
            SELECT *
            FROM vw_shots_enriched
            {where_clause}
        ),
        eligible_games AS (
            SELECT season_year, COUNT(DISTINCT game_id) AS games
            FROM vw_shots_enriched
            {eligible_games_clause}
            GROUP BY season_year
        )
        SELECT filtered.season_year, filtered.season_label,
               SUM(filtered.is_three) * 1.0 / SUM(filtered.shot_attempt)
                   AS pct_three,
               SUM(filtered.shot_made) * 1.0 / SUM(filtered.shot_attempt)
                   AS fg_pct,
               (SUM(filtered.shot_made)
                   + 0.5 * SUM(filtered.shot_made * filtered.is_three))
                   / SUM(filtered.shot_attempt) AS efg_pct,
               SUM(filtered.points) * 1.0 / SUM(filtered.shot_attempt)
                   AS points_per_shot,
               SUM(filtered.shot_attempt) * 1.0
                   / (eligible_games.games * {teams_per_game}.0)
                   AS fga_per_team_game,
               SUM(filtered.is_three) * 1.0
                   / (eligible_games.games * {teams_per_game}.0)
                   AS fg3a_per_team_game
        FROM filtered
        JOIN eligible_games USING (season_year)
        GROUP BY filtered.season_year, filtered.season_label, eligible_games.games
        ORDER BY filtered.season_year
        """,
        parameters + eligible_games_parameters,
    )


@st.cache_data
def load_zone_family_mix(filters: ShotFilters) -> pd.DataFrame:
    where_clause, parameters = _filtered_from(filters)
    return _query(
        f"""
        SELECT season_year, season_label, zone_family,
               SUM(shot_attempt) AS shot_count,
               100.0 * SUM(shot_attempt)
                   / SUM(SUM(shot_attempt)) OVER (PARTITION BY season_year)
                   AS pct_of_season
        FROM vw_shots_enriched
        {where_clause}
        GROUP BY season_year, season_label, zone_family
        ORDER BY season_year, zone_family
        """,
        parameters,
    )


@st.cache_data
def load_zone_efficiency(filters: ShotFilters) -> pd.DataFrame:
    where_clause, parameters = _filtered_from(filters)
    return _query(
        f"""
        SELECT season_year, season_label, zone_family,
               SUM(shot_attempt) AS shot_count,
               SUM(shot_made) * 1.0 / SUM(shot_attempt) AS fg_pct,
               SUM(points) * 1.0 / SUM(shot_attempt) AS points_per_shot
        FROM vw_shots_enriched
        {where_clause}
        GROUP BY season_year, season_label, zone_family
        ORDER BY season_year, zone_family
        """,
        parameters,
    )


@st.cache_data
def load_franchise_impact(filters: ShotFilters) -> pd.DataFrame:
    where_clause, parameters = _filtered_from(filters)
    return _query(
        f"""
        WITH eligible_teams AS (
            SELECT season_year, season_label, franchise_name,
                   COUNT(DISTINCT game_id) AS games
            FROM vw_shots_enriched
            GROUP BY season_year, season_label, franchise_name
        ),
        filtered_counts AS (
            SELECT season_year, franchise_name, SUM(is_three) AS fg3a
            FROM vw_shots_enriched
            {where_clause}
            GROUP BY season_year, franchise_name
        )
        SELECT eligible_teams.season_year, eligible_teams.season_label,
               eligible_teams.franchise_name, eligible_teams.games,
               COALESCE(filtered_counts.fg3a, 0) AS fg3a,
               COALESCE(filtered_counts.fg3a, 0) * 1.0
                   / eligible_teams.games AS fg3a_per_game
        FROM eligible_teams
        LEFT JOIN filtered_counts
          USING (season_year, franchise_name)
        ORDER BY eligible_teams.season_year, fg3a_per_game DESC,
                 eligible_teams.franchise_name
        """,
        parameters,
    )


@st.cache_data
def load_player_impact(filters: ShotFilters) -> pd.DataFrame:
    where_clause, parameters = _filtered_from(filters)
    return _query(
        f"""
        WITH eligible_games AS (
            SELECT season_year, player_name,
                   COUNT(DISTINCT game_id) AS games
            FROM vw_shots_enriched
            GROUP BY season_year, player_name
        ),
        filtered_counts AS (
            SELECT season_year, season_label, player_name,
                   SUM(shot_attempt) AS fga,
                   SUM(is_three) AS fg3a,
                   SUM(shot_made * is_three) AS fg3m,
                   SUM(shot_made) AS fgm,
                   SUM(points) AS points
            FROM vw_shots_enriched
            {where_clause}
            GROUP BY season_year, season_label, player_name
        )
        SELECT filtered_counts.season_year, filtered_counts.season_label,
               filtered_counts.player_name, filtered_counts.fga,
               filtered_counts.fg3a, eligible_games.games,
               filtered_counts.fg3a * 1.0 / filtered_counts.fga AS pct_three,
               filtered_counts.fg3m * 1.0 / filtered_counts.fg3a AS fg3_pct,
               (filtered_counts.fgm + 0.5 * filtered_counts.fg3m)
                   / filtered_counts.fga AS efg_pct,
               filtered_counts.fg3a * 1.0 / eligible_games.games
                   AS fg3a_per_game
        FROM filtered_counts
        JOIN eligible_games USING (season_year, player_name)
        ORDER BY filtered_counts.season_year, filtered_counts.fg3a DESC,
                 filtered_counts.player_name
        """,
        parameters,
    )
