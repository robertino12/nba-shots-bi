"""Staging: lee los dos CSV tal cual y los une en `data/interim/stg_shots.parquet`.

No se transforma nada: solo se agrega el archivo de origen para trazabilidad.
Se valida que estén los dos archivos, las 26 columnas esperadas y el tipo de cada una,
para que un CSV equivocado o con otra estructura corte acá y no aparezca como un error
raro después.
"""

import pandas as pd

from common import RAW_DIR, RAW_GLOB, Step, fail, fmt, write_interim

# Tipo de cada columna, declarado por NOMBRE (no por posición). Si un valor no se puede
# convertir (p. ej. texto en LOC_X o un vacío en un entero), read_csv falla acá.
COLUMN_TYPES = {
    "SEASON_1": "int64", "SEASON_2": "str",
    "TEAM_ID": "int64", "TEAM_NAME": "str",
    "PLAYER_ID": "int64", "PLAYER_NAME": "str",
    "POSITION_GROUP": "str", "POSITION": "str",
    "GAME_DATE": "str",            # MM-DD-AAAA; texto a propósito (referencia.md #9)
    "GAME_ID": "int64", "HOME_TEAM": "str", "AWAY_TEAM": "str",
    "EVENT_TYPE": "str", "SHOT_MADE": "bool",
    "ACTION_TYPE": "str", "SHOT_TYPE": "str",
    "BASIC_ZONE": "str", "ZONE_NAME": "str", "ZONE_ABB": "str", "ZONE_RANGE": "str",
    "LOC_X": "float64", "LOC_Y": "float64", "SHOT_DISTANCE": "int64",
    "QUARTER": "int64", "MINS_LEFT": "int64", "SECS_LEFT": "int64",
}
EXPECTED_FILES = {"NBA_2004_Shots.csv", "NBA_2024_Shots.csv"}


def read_raw(path) -> pd.DataFrame:
    header = list(pd.read_csv(path, nrows=0).columns)
    if header != list(COLUMN_TYPES):
        fail(f"{path.name}: columnas inesperadas {header}")
    # keep_default_na=False: pandas por defecto convierte en nulo textos como "NA", "N/A"
    # o "null". Staging guarda el dato tal cual: solo una celda vacía es nula
    # (POSITION trae el texto "NA" en 1.264 tiros de 2024, referencia.md #5).
    df = pd.read_csv(path, dtype=COLUMN_TYPES, keep_default_na=False, na_values=[""])
    df["source_file"] = path.name
    return df


def main():
    with Step("01 staging: CSV -> stg_shots"):
        paths = sorted(RAW_DIR.glob(RAW_GLOB))
        if {p.name for p in paths} != EXPECTED_FILES:
            fail(f"se esperaban {sorted(EXPECTED_FILES)} en {RAW_DIR}, "
                 f"hay {[p.name for p in paths]}. Ver README, paso 3.")

        stg = pd.concat([read_raw(p) for p in paths], ignore_index=True)
        write_interim(stg, "stg_shots")

        for source_file, g in stg.groupby("source_file"):
            print(f"  {source_file}: temporada {g['SEASON_1'].iloc[0]}, {fmt(len(g))} filas")


if __name__ == "__main__":
    main()
