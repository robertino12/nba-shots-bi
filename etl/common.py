"""Utilidades compartidas por los scripts del ETL: rutas, lectura/escritura de intermedios,
conexión a DuckDB y salida por consola.

Las rutas se calculan desde la ubicación de este archivo, así el pipeline funciona
igual sin importar desde qué carpeta se lo ejecute.
"""

import io
import sys
import time
from pathlib import Path
from typing import NoReturn

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
RAW_GLOB = "NBA_*_Shots.csv"              # solo los CSV del dataset, no cualquier archivo de la carpeta
INTERIM_DIR = ROOT / "data" / "interim"   # área de staging: stg_shots, int_shots, int_team_season (.parquet)
DB_PATH = ROOT / "db" / "nba.duckdb"      # modelo dimensional + vistas: lo que lee el portal
SQL_DIR = ROOT / "etl" / "sql"


# --- Intermedios (Parquet) -------------------------------------------------------------
# Cada script corre en su propio proceso, así que los DataFrames se pasan de un paso a otro
# en disco. Parquet guarda los tipos de cada columna (un CSV intermedio los perdería) y se
# lee en milisegundos.

def write_interim(df: pd.DataFrame, name: str) -> None:
    INTERIM_DIR.mkdir(parents=True, exist_ok=True)
    df.to_parquet(INTERIM_DIR / f"{name}.parquet", index=False)


def read_interim(name: str) -> pd.DataFrame:
    path = INTERIM_DIR / f"{name}.parquet"
    if not path.exists():
        fail(f"no existe {path.relative_to(ROOT)}: correr antes los pasos anteriores (o run_all.py)")
    return pd.read_parquet(path)


# --- DuckDB (destino) ------------------------------------------------------------------

def connect() -> duckdb.DuckDBPyConnection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(DB_PATH))


def run_sql_file(con: duckdb.DuckDBPyConnection, name: str) -> None:
    con.execute((SQL_DIR / name).read_text(encoding="utf-8"))


def load_table(con: duckdb.DuckDBPyConnection, table: str, df: pd.DataFrame) -> None:
    """Inserta el DataFrame en una tabla ya creada por schema.sql, emparejando columnas
    por nombre (no por posición). Si un valor viola el DDL (NOT NULL, UNIQUE, FK),
    DuckDB rechaza la carga."""
    con.append(table, df, by_name=True)


def read_table(con: duckdb.DuckDBPyConnection, table: str) -> pd.DataFrame:
    return con.table(table).df()


# --- Consola ---------------------------------------------------------------------------

def setup_console() -> None:
    """La consola de Windows usa cp1252 y no puede imprimir algunos caracteres: se fuerza
    UTF-8 para que los scripts no fallen al imprimir.
    line_buffering: cada línea sale al momento, así el log de run_all.py queda en orden."""
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):   # el tipo que tiene reconfigure()
            stream.reconfigure(encoding="utf-8", line_buffering=True)


def fmt(n: int) -> str:
    """Entero con punto de miles, como en la documentación (408.504)."""
    return f"{n:,}".replace(",", ".")


class Step:
    """Encabezado y tiempo de cada script: `with Step("01 staging"): ...`."""

    def __init__(self, name: str):
        self.name = name

    def __enter__(self):
        setup_console()
        self.t0 = time.perf_counter()
        print(f"--- {self.name} ---")
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type is None:
            print(f"OK ({time.perf_counter() - self.t0:.1f} s)")
        return False


def fail(msg: str) -> NoReturn:
    """Corta el pipeline con un mensaje claro (código de salida 1)."""
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(1)
