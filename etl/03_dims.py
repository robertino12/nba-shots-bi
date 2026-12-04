"""Construcción de las dimensiones (season, team, player, zone, context) con claves sustitutas.

1. Borra el modelo anterior (si existe) y ejecuta `etl/sql/schema.sql`: el script se puede
   volver a correr solo, sin rearmar toda la base.
2. Arma cada dimensión en pandas con `drop_duplicates()` sobre `int_shots`, la ordena por un
   criterio fijo y numera la clave sustituta 1..n. Las carga en el orden que piden las
   claves foráneas (modelo.md §7).

El orden fijo hace que cada corrida dé las mismas claves. Si la fuente trajera dos valores
para una misma clave natural (p. ej. un jugador con dos nombres), quedarían dos filas con el
mismo id y el UNIQUE del DDL rechazaría la carga: el error sale acá y no como filas
duplicadas en el portal.
"""

import pandas as pd

from common import Step, connect, fmt, load_table, read_interim, run_sql_file

DROP_MODEL_SQL = """
DROP VIEW  IF EXISTS vw_kpi_franchise_season;
DROP VIEW  IF EXISTS vw_kpi_zone_season;
DROP VIEW  IF EXISTS vw_kpi_league_season;
DROP VIEW  IF EXISTS vw_player_games;
DROP VIEW  IF EXISTS vw_team_games;
DROP VIEW  IF EXISTS vw_shots_enriched;
DROP TABLE IF EXISTS fact_shot;
DROP TABLE IF EXISTS dim_team;
DROP TABLE IF EXISTS dim_season;
DROP TABLE IF EXISTS dim_player;
DROP TABLE IF EXISTS dim_zone;
DROP TABLE IF EXISTS dim_context;
"""

# zone_key sigue el orden de los sectores (zone_sector_order: del aro hacia afuera, de
# izquierda a derecha); dentro de un sector (solo la pintura tiene 3 filas), de izquierda a
# derecha según ZONE_NAME. ORDER BY zone_key ya da un orden con sentido en el portal.
ZONE_NAME_ORDER = ["Left Side", "Left Side Center", "Center", "Right Side Center", "Right Side", "Back Court"]


def with_key(df: pd.DataFrame, sort_by: list[str], key: str) -> pd.DataFrame:
    """Ordena por la clave natural y numera la clave sustituta 1..n (primera columna)."""
    df = df.sort_values(sort_by, kind="stable").reset_index(drop=True)
    df.insert(0, key, range(1, len(df) + 1))
    return df


def build_dimensions(shots: pd.DataFrame, teams: pd.DataFrame) -> dict[str, pd.DataFrame]:
    # 1 = 2003-04, 2 = 2023-24 (orden cronológico).
    dim_season = with_key(shots[["season_year", "season_label"]].drop_duplicates(),
                          ["season_year"], "season_key")

    # Una fila por (franquicia, temporada): SCD tipo 2 versionada por temporada (decisiones.md §6).
    dim_team = teams.merge(dim_season[["season_key", "season_year"]], on="season_year", how="left")
    dim_team = with_key(dim_team[["team_id", "season_key", "team_name", "team_abbr", "franchise_name"]],
                        ["season_key", "team_id"], "team_key")

    dim_player = with_key(shots[["player_id", "player_name"]].drop_duplicates(),
                          ["player_id"], "player_key")

    # Una fila por (BASIC_ZONE, ZONE_NAME) que existe en los datos (16). Jerarquía:
    # zone_family -> basic_zone -> zone_sector -> zone_name.
    zones = shots[["basic_zone", "zone_name", "zone_family", "zone_sector", "zone_sector_order"]].drop_duplicates()
    zones["name_order"] = zones["zone_name"].map({z: i for i, z in enumerate(ZONE_NAME_ORDER)})
    dim_zone = with_key(zones, ["zone_sector_order", "name_order"], "zone_key").drop(columns="name_order")

    # Junk dimension: solo las combinaciones (cuarto, tramo) que existen en los datos (25).
    dim_context = with_key(
        shots[["quarter", "period_label", "time_bucket", "time_bucket_order"]].drop_duplicates(),
        ["quarter", "time_bucket_order"], "context_key")

    # Orden de carga: dim_season antes que dim_team (FK).
    return {"dim_season": dim_season, "dim_team": dim_team, "dim_player": dim_player,
            "dim_zone": dim_zone, "dim_context": dim_context}


def main():
    with Step("03 dims: schema.sql + dimensiones"):
        dims = build_dimensions(read_interim("int_shots"), read_interim("int_team_season"))

        con = connect()
        con.execute(DROP_MODEL_SQL)
        run_sql_file(con, "schema.sql")
        for table, df in dims.items():
            load_table(con, table, df)
            print(f"  {table}: {fmt(len(df))} filas")
        con.close()


if __name__ == "__main__":
    main()
