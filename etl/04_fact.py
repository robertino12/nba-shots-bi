"""Tabla de hechos: `int_shots` -> `fact_shot` (un tiro de campo intentado por fila) + vistas.

Cada tiro busca su clave sustituta en cada dimensión por la clave natural (lookup de
dimensión) con `merge`. Las dimensiones se leen de la base, no se recalculan: así el lookup
usa exactamente las claves que quedaron cargadas.

- `how="left"`: si un tiro no encontrara su fila en una dimensión, la clave queda nula y el
  paso falla con un mensaje. Con `how="inner"` ese tiro desaparecería sin aviso.
- `validate="many_to_one"`: pandas verifica que la clave natural sea única en la dimensión;
  si no lo fuera, el merge duplicaría tiros.

`shot_id` se numera con un orden fijo (cronológico dentro de cada partido) para que el mismo
tiro tenga el mismo id en cada corrida (modelo.md §3.1).
"""

import pandas as pd

from common import Step, connect, fail, fmt, load_table, read_interim, read_table, run_sql_file

# (dimensión, columnas de la clave natural en int_shots, clave sustituta)
LOOKUPS = [
    ("dim_season",  ["season_year"],              "season_key"),
    ("dim_team",    ["team_id", "season_key"],    "team_key"),     # season_key sale del lookup anterior
    ("dim_player",  ["player_id"],                "player_key"),
    ("dim_zone",    ["basic_zone", "zone_name"], "zone_key"),
    ("dim_context", ["quarter", "time_bucket"],   "context_key"),
]

# Orden de shot_id: cronológico dentro de cada partido. Las únicas filas que empatan en todo
# son los 29 duplicados exactos, que son idénticos, así que el resultado no cambia.
SHOT_ORDER = ["season_year", "game_id", "quarter", "secs_left", "player_id",
              "loc_x", "loc_y", "action_type", "shot_made"]
SHOT_ASCENDING = [True, True, True, False, True, True, True, True, True]   # secs_left DESC

FACT_COLUMNS = ["shot_id", "season_key", "team_key", "player_key", "zone_key", "context_key",
                "game_id", "shot_attempt", "shot_made", "is_three", "points",
                "shot_distance", "loc_x", "loc_y"]


def build_fact(shots: pd.DataFrame, dims: dict[str, pd.DataFrame]) -> pd.DataFrame:
    f = shots
    for table, natural_key, key in LOOKUPS:
        f = f.merge(dims[table][natural_key + [key]], on=natural_key, how="left",
                    validate="many_to_one")
        missing = f[key].isna().sum()
        if missing:
            fail(f"{missing} tiros sin fila en {table} (clave {natural_key})")

    f = f.sort_values(SHOT_ORDER, ascending=SHOT_ASCENDING, kind="stable").reset_index(drop=True)
    f["shot_id"] = range(1, len(f) + 1)
    f["shot_attempt"] = 1          # constante: contar tiros = SUM(shot_attempt), como las demás medidas
    return f[FACT_COLUMNS]


def main():
    with Step("04 fact: fact_shot + vistas"):
        con = connect()
        dims = {table: read_table(con, table) for table, _, _ in LOOKUPS}
        fact = build_fact(read_interim("int_shots"), dims)

        con.execute("DELETE FROM fact_shot")   # re-ejecutable sin volver a correr 03
        load_table(con, "fact_shot", fact)
        run_sql_file(con, "views.sql")
        print(f"  fact_shot: {fmt(len(fact))} filas")
        con.close()


if __name__ == "__main__":
    main()
