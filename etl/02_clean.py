"""Limpieza y derivaciones: `stg_shots` -> `int_shots` (una fila por tiro) e `int_team_season`.

Acá viven todas las reglas de negocio (familias de zona, valor del tiro, tramos de tiempo,
abreviatura y franquicia del equipo). Los scripts siguientes solo asignan claves y cargan.

`int_shots` se arma eligiendo las columnas una por una (renombradas a minúsculas): deja
escrito qué columnas del CSV usa el modelo y descarta el resto.
"""

import numpy as np
import pandas as pd

from common import Step, fail, fmt, read_interim, write_interim

# Columnas del CSV que usa el modelo -> nombre en int_shots.
COLUMNS = {
    "SEASON_1": "season_year",
    "SEASON_2": "season_label",
    "TEAM_ID": "team_id",
    "TEAM_NAME": "team_name",
    "PLAYER_ID": "player_id",
    "PLAYER_NAME": "player_name",
    "GAME_ID": "game_id",
    "HOME_TEAM": "home_team",
    "AWAY_TEAM": "away_team",
    "BASIC_ZONE": "basic_zone",
    "ZONE_NAME": "zone_name",
    "LOC_X": "loc_x",
    "LOC_Y": "loc_y",
    "SHOT_DISTANCE": "shot_distance",
    "QUARTER": "quarter",
    "ACTION_TYPE": "action_type",   # solo para desempatar el orden de shot_id
}

# referencia.md §5. Una zona que no esté acá queda nula y el paso falla.
ZONE_FAMILY = {
    "Restricted Area": "Aro",
    "In The Paint (Non-RA)": "Pintura",
    "Mid-Range": "Media distancia",
    "Left Corner 3": "Triple de esquina",
    "Right Corner 3": "Triple de esquina",
    "Above the Break 3": "Triple frontal",
    "Backcourt": "Campo propio",
}

# Sector de la página 2 del portal (pendiente P2, decisiones.md): las 16 combinaciones
# (BASIC_ZONE, ZONE_NAME) del dato se llevan a 14 sectores, con las etiquetas que definió
# el portal (app/zone_charts.py). Izquierda/derecha desde la perspectiva del tirador.
# - La pintura (Center / Left Side / Right Side) va como un solo sector.
# - Los 141 "Above the Break 3" con ZONE_NAME "Back Court" (mitad de cancha, referencia.md #15)
#   quedan aparte como "sector sin identificar": no se les inventa un ángulo.
# El orden de la lista es zone_sector_order (1..14): del aro hacia afuera, de izquierda a derecha.
ZONE_SECTORS = [
    # (zone_sector,                          [(BASIC_ZONE, ZONE_NAME), ...])
    ("Aro - zona restringida",               [("Restricted Area", "Center")]),
    ("Aro - pintura sin zona restringida",   [("In The Paint (Non-RA)", "Left Side"),
                                              ("In The Paint (Non-RA)", "Center"),
                                              ("In The Paint (Non-RA)", "Right Side")]),
    ("Media distancia - esquina izquierda",  [("Mid-Range", "Left Side")]),
    ("Media distancia - ala izquierda",      [("Mid-Range", "Left Side Center")]),
    ("Media distancia - centro",             [("Mid-Range", "Center")]),
    ("Media distancia - ala derecha",        [("Mid-Range", "Right Side Center")]),
    ("Media distancia - esquina derecha",    [("Mid-Range", "Right Side")]),
    ("Triple - esquina izquierda",           [("Left Corner 3", "Left Side")]),
    ("Triple - ala izquierda",               [("Above the Break 3", "Left Side Center")]),
    ("Triple - frontal",                     [("Above the Break 3", "Center")]),
    ("Triple - ala derecha",                 [("Above the Break 3", "Right Side Center")]),
    ("Triple - esquina derecha",             [("Right Corner 3", "Right Side")]),
    ("Triple - sector sin identificar",      [("Above the Break 3", "Back Court")]),
    ("Campo propio - Backcourt",             [("Backcourt", "Back Court")]),
]
SECTOR_TABLE = pd.DataFrame(
    [(basic_zone, zone_name, sector, order)
     for order, (sector, pairs) in enumerate(ZONE_SECTORS, start=1)
     for basic_zone, zone_name in pairs],
    columns=["basic_zone", "zone_name", "zone_sector", "zone_sector_order"],
)

# Tramos de segundos restantes en el período: (-inf, 24], (24, 60], (60, 300], (300, inf).
TIME_BINS = [-np.inf, 24, 60, 300, np.inf]
TIME_LABELS = ["Últimos 24 s", "Último minuto", "Últimos 5 min", "Resto"]


def build_int_shots(stg: pd.DataFrame) -> pd.DataFrame:
    s = stg[list(COLUMNS)].rename(columns=COLUMNS)

    s["shot_made"] = stg["SHOT_MADE"].astype("int64")                         # booleano -> 0/1 (medida aditiva)
    s["is_three"] = (stg["SHOT_TYPE"] == "3PT Field Goal").astype("int64")    # SHOT_TYPE manda (referencia.md #8)
    s["points"] = np.where(s["shot_made"] == 1, np.where(s["is_three"] == 1, 3, 2), 0)

    s["zone_family"] = s["basic_zone"].map(ZONE_FAMILY)

    s["period_label"] = np.where(s["quarter"] <= 4, s["quarter"].astype(str) + "Q", "OT")
    s["secs_left"] = stg["MINS_LEFT"] * 60 + stg["SECS_LEFT"]                 # no va al modelo
    order = pd.cut(s["secs_left"], bins=TIME_BINS, labels=False) + 1         # 1..4
    s["time_bucket_order"] = order.astype("int64")
    s["time_bucket"] = s["time_bucket_order"].map(dict(enumerate(TIME_LABELS, start=1)))

    # Al final, porque el merge renumera el índice y las líneas de arriba se alinean con stg.
    # how="left": una combinación que no esté en la tabla queda con sector nulo y el paso
    # falla (ver main); validate: la tabla no puede tener una combinación repetida.
    return s.merge(SECTOR_TABLE, on=["basic_zone", "zone_name"], how="left", validate="many_to_one")


def build_int_team_season(s: pd.DataFrame) -> pd.DataFrame:
    """Un registro por (temporada, equipo) con los atributos que no vienen limpios en el CSV.

    - team_abbr: el CSV no la trae en la columna del equipo, solo HOME_TEAM/AWAY_TEAM del
      partido. La del equipo es la única que aparece en TODOS sus partidos (la del rival
      cambia de partido en partido).
    - franchise_name: el nombre de la temporada más reciente de ese TEAM_ID (hoy, 2024).
      Es la parte "tipo 1" de dim_team (decisiones.md §6).
    """
    keys = ["season_year", "team_id"]
    games = s[keys + ["game_id", "home_team", "away_team"]].drop_duplicates()
    n_games = games.groupby(keys)["game_id"].nunique().rename("games")

    # Cada partido aporta sus dos abreviaturas como candidatas.
    candidates = games.melt(id_vars=keys + ["game_id"], value_vars=["home_team", "away_team"],
                            value_name="team_abbr")
    abbr = (candidates.groupby(keys + ["team_abbr"])["game_id"].nunique().rename("n")
            .reset_index().join(n_games, on=keys))
    abbr = abbr.loc[abbr["n"] == abbr["games"], keys + ["team_abbr"]]

    teams = s[keys + ["team_name"]].drop_duplicates()
    latest = teams.sort_values("season_year").groupby("team_id")["team_name"].last()
    teams = teams.merge(abbr, on=keys, how="left")
    teams["franchise_name"] = teams["team_id"].map(latest)
    return teams.sort_values(keys).reset_index(drop=True)


def main():
    with Step("02 clean: stg_shots -> int_shots, int_team_season"):
        stg = read_interim("stg_shots")
        shots = build_int_shots(stg)
        teams = build_int_team_season(shots)

        if len(shots) != len(stg):
            fail(f"int_shots tiene {len(shots)} filas y stg_shots {len(stg)}: "
                 "la limpieza no debe perder ni duplicar tiros")

        unknown = shots.loc[shots["zone_family"].isna(), "basic_zone"].unique()
        if len(unknown):
            fail(f"BASIC_ZONE sin familia asignada: {list(unknown)} (agregarla en ZONE_FAMILY)")

        no_sector = shots[shots["zone_sector"].isna()][["basic_zone", "zone_name"]].drop_duplicates()
        if len(no_sector):
            fail(f"combinaciones (BASIC_ZONE, ZONE_NAME) sin sector: {no_sector.values.tolist()} "
                 "(agregarlas en ZONE_SECTORS)")
        shots["zone_sector_order"] = shots["zone_sector_order"].astype("int64")

        # Cada (temporada, equipo): un solo nombre y exactamente una abreviatura;
        # y cada abreviatura de un solo equipo por temporada (59 pares 1 a 1).
        if teams.duplicated(["season_year", "team_id"]).any() or teams["team_abbr"].isna().any():
            fail("hay equipos con más de un nombre o sin abreviatura única:\n"
                 f"{teams[teams.duplicated(['season_year', 'team_id'], keep=False) | teams['team_abbr'].isna()]}")
        if teams.duplicated(["season_year", "team_abbr"]).any():
            fail("una abreviatura quedó asignada a más de un equipo en la misma temporada")

        write_interim(shots, "int_shots")
        write_interim(teams, "int_team_season")
        print(f"  int_shots: {fmt(len(shots))} filas")
        print(f"  int_team_season: {len(teams)} equipos-temporada")


if __name__ == "__main__":
    main()
