"""Validaciones de la base: si alguna falla, termina con código 1 (y `run_all.py` se corta).

Lee de `db/nba.duckdb` las tablas y las vistas (lo mismo que va a leer el portal) y las
compara con pandas. Tres grupos:
1. Estructura: cantidad de filas, claves nulas, claves naturales únicas, coherencia entre tablas.
2. Reconciliación con la fuente: totales por temporada de `fact_shot` iguales a `stg_shots`.
3. Números de negocio: los KPIs de `referencia.md` §1, calculados en el EDA directo sobre los CSV.

Varias reglas ya las garantiza el DDL (NOT NULL, UNIQUE, FK). Se vuelven a comprobar acá
igual: el reporte deja escrito qué se verificó, y siguen valiendo si alguien relaja el DDL.
"""

import sys

import pandas as pd

from common import Step, connect, read_interim, read_table

# KPIs de liga por temporada (referencia.md §1): (descripción, columna de
# vw_kpi_league_season, multiplicador, decimales, valor 2004, valor 2024)
LEAGUE_KPIS = [
    ("partidos", "games", 1, 0, 1_189, 1_230),
    ("FGA por equipo y partido", "fga_per_team_game", 1, 1, 79.8, 88.9),
    ("3PA por equipo y partido", "fg3a_per_team_game", 1, 1, 14.9, 35.1),
    ("% de tiros que son triples", "pct_three", 100, 1, 18.7, 39.5),
    ("FG%", "fg_pct", 100, 1, 43.9, 47.4),
    ("3P%", "fg3_pct", 100, 1, 34.7, 36.6),
    ("eFG%", "efg_pct", 100, 1, 47.1, 54.7),
    ("puntos por tiro", "pts_per_shot", 1, 2, 0.94, 1.09),
    ("distancia promedio (pies)", "avg_shot_distance", 1, 1, 11.6, 13.5),
]

# % de tiros por zona (referencia.md §1)
ZONE_SHARES = [
    ("Restricted Area", 31.3, 29.6),
    ("Mid-Range", 35.6, 11.2),
    ("In The Paint (Non-RA)", 14.4, 19.7),
    ("Above the Break 3", 13.5, 29.2),
]


def build_checks(t: dict[str, pd.DataFrame], stg: pd.DataFrame) -> list[tuple[str, object, object]]:
    """Devuelve (descripción, valor obtenido, valor esperado) para cada validación."""
    fact, team = t["fact_shot"], t["dim_team"]
    shots = t["vw_shots_enriched"]
    with_team = fact.merge(team[["team_key", "season_key"]], on="team_key", suffixes=("", "_team"))
    per_game = fact.groupby("game_id").agg(seasons=("season_key", "nunique"), teams=("team_key", "nunique"))
    zone = t["dim_zone"]

    checks: list[tuple[str, object, object]] = [
        # --- 1. Estructura ------------------------------------------------------------
        ("fact_shot: filas (189.803 + 218.701)", len(fact), 408_504),
        ("dim_season: filas", len(t["dim_season"]), 2),
        ("dim_team: filas (29 + 30)", len(team), 59),
        ("dim_player: filas", len(t["dim_player"]), 1_007),
        ("dim_zone: filas (combinaciones BASIC_ZONE + ZONE_NAME)", len(zone), 16),
        ("dim_zone: zonas oficiales (basic_zone)", zone["basic_zone"].nunique(), 7),
        ("dim_zone: sectores de la página 2 (zone_sector)", zone["zone_sector"].nunique(), 14),
        ("dim_zone: zone_sector_order de 1 a 14", sorted(zone["zone_sector_order"].unique().tolist()), list(range(1, 15))),
        ("dim_zone: jerarquía (cada sector en una sola basic_zone, cada basic_zone en una sola familia)",
         int((zone.groupby("zone_sector")["basic_zone"].nunique() != 1).sum()
             + (zone.groupby("basic_zone")["zone_family"].nunique() != 1).sum()), 0),
        ("dim_context: filas (en OT no hay 'Resto')", len(t["dim_context"]), 25),
        ("fact_shot: claves sustitutas nulas",
         int(fact[["season_key", "team_key", "player_key", "zone_key", "context_key"]].isna().sum().sum()), 0),
        ("fact_shot: shot_id único", int(fact["shot_id"].duplicated().sum()), 0),
        ("dim_season: clave natural única", int(t["dim_season"]["season_year"].duplicated().sum()), 0),
        ("dim_team: clave natural (team_id, season_key) única",
         int(team.duplicated(["team_id", "season_key"]).sum()), 0),
        ("dim_team: abreviatura única por temporada", int(team.duplicated(["season_key", "team_abbr"]).sum()), 0),
        ("dim_player: clave natural única", int(t["dim_player"]["player_id"].duplicated().sum()), 0),
        ("dim_zone: clave natural (basic_zone, zone_name) única",
         int(zone.duplicated(["basic_zone", "zone_name"]).sum()), 0),
        ("dim_context: clave natural (quarter, time_bucket) única",
         int(t["dim_context"].duplicated(["quarter", "time_bucket"]).sum()), 0),
        ("fact_shot.season_key igual a la temporada de su equipo",
         int((with_team["season_key"] != with_team["season_key_team"]).sum()), 0),
        ("game_id con más de una temporada o distinto de 2 equipos",
         int(((per_game["seasons"] != 1) | (per_game["teams"] != 2)).sum()), 0),
        ("franquicias de 2004 sin fila en 2024",
         len(set(team[team["season_key"] == 1]["team_id"]) - set(team[team["season_key"] == 2]["team_id"])), 0),
        ("vw_team_games: equipos con 82 partidos", int((t["vw_team_games"]["games"] == 82).sum()), 59),
        ("vw_shots_enriched: mismas filas que fact_shot", len(shots) - len(fact), 0),
    ]

    # --- 2. Reconciliación con stg_shots (por temporada) --------------------------------
    stg = stg.assign(is_three=stg["SHOT_TYPE"] == "3PT Field Goal")
    src = stg.groupby("SEASON_1").agg(fga=("SHOT_MADE", "size"), fgm=("SHOT_MADE", "sum"),
                                      fg3a=("is_three", "sum"))
    dwh = shots.groupby("season_year").agg(fga=("shot_attempt", "sum"), fgm=("shot_made", "sum"),
                                           fg3a=("is_three", "sum"))
    src_points = (stg["SHOT_MADE"] * (2 + stg["is_three"])).sum()
    checks += [
        ("tiros por temporada iguales a staging", src["fga"].to_dict(), dwh["fga"].to_dict()),
        ("aciertos por temporada iguales a staging", src["fgm"].to_dict(), dwh["fgm"].to_dict()),
        ("triples por temporada iguales a staging", src["fg3a"].to_dict(), dwh["fg3a"].to_dict()),
        ("puntos totales iguales a staging", int(src_points), int(fact["points"].sum())),
    ]

    # --- 3. Números de negocio (referencia.md §1), sobre las vistas ---------------------
    # Se pasan las vistas a diccionarios {clave: valor} para leer un número por vez.
    league = t["vw_kpi_league_season"]
    for name, col, mult, dec, v04, v24 in LEAGUE_KPIS:
        values = dict(zip(league["season_year"], league[col].astype(float)))
        for year, expected in ((2004, v04), (2024, v24)):
            checks.append((f"KPI {year}: {name}", round(values[year] * mult, dec), expected))

    zones = t["vw_kpi_zone_season"]
    shares = dict(zip(zip(zones["season_key"], zones["basic_zone"]), zones["pct_of_season_fga"].astype(float)))
    for zone, v04, v24 in ZONE_SHARES:
        for key, year, expected in ((1, 2004, v04), (2, 2024, v24)):
            checks.append((f"% tiros {year}: {zone}", round(shares[(key, zone)] * 100, 1), expected))

    # Sectores de la página 2: los mismos números que dio el portal con los CSV crudos
    # (docs/app.md, 2/12) y los 141 tiros "Back Court" de referencia.md #15.
    sector_counts = shots.groupby(["season_year", "zone_sector"]).size()
    unidentified = sector_counts.xs("Triple - sector sin identificar", level="zone_sector").to_dict()
    checks.append(("tiros 'Triple - sector sin identificar' por temporada (109 + 32)", unidentified, {2004: 109, 2024: 32}))
    mid = shots[shots["zone_sector"].str.startswith("Media distancia")].groupby("season_year").size()
    mid_pct = (mid / shots.groupby("season_year").size() * 100).round(2).to_dict()
    checks.append(("% tiros en los 5 sectores de media distancia (35,65 / 11,24)", mid_pct, {2004: 35.65, 2024: 11.24}))
    return checks


TABLES = ["fact_shot", "dim_season", "dim_team", "dim_player", "dim_zone", "dim_context",
          "vw_shots_enriched", "vw_team_games", "vw_kpi_league_season", "vw_kpi_zone_season"]


def main():
    with Step("05 checks: validaciones"):
        con = connect()
        tables = {name: read_table(con, name) for name in TABLES}
        con.close()

        checks = build_checks(tables, read_interim("stg_shots"))
        failures = 0
        for name, got, expected in checks:
            ok = got == expected
            failures += not ok
            detail = "" if ok else f"  (esperado {expected}, obtenido {got})"
            print(f"  [{'ok  ' if ok else 'FAIL'}] {name}{detail}")
        print(f"  {len(checks) - failures}/{len(checks)} validaciones en verde")
        if failures:
            print(f"ERROR: {failures} validaciones fallaron", file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    main()
