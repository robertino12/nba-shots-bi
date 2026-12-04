"""Corre el pipeline de ETL de punta a punta, reconstruyendo db/nba.duckdb desde cero.

Uso: python etl/run_all.py

Cada paso es un proceso aparte: si uno falla (código de salida distinto de 0), el pipeline
se corta ahí y la base queda en el estado del último paso que terminó bien.
"""

import subprocess
import sys
import time

from common import DB_PATH, INTERIM_DIR, ROOT, setup_console

STEPS = [
    "01_staging.py",
    "02_clean.py",
    "03_dims.py",
    "04_fact.py",
    "05_checks.py",
]


def main():
    setup_console()
    t0 = time.perf_counter()

    # Carga completa: se parte de una base vacía en cada corrida (decisiones.md §6).
    # Se borran la base del modelo (con su .wal) y los intermedios de data/interim/.
    files = [DB_PATH, DB_PATH.with_name(DB_PATH.name + ".wal"), *INTERIM_DIR.glob("*.parquet")]
    for path in files:
        if path.exists():
            path.unlink()
            print(f"Borrada {path.relative_to(ROOT)}")

    for step in STEPS:
        result = subprocess.run([sys.executable, str(ROOT / "etl" / step)], check=False)
        if result.returncode != 0:
            print(f"\nEl pipeline se cortó en {step}.", file=sys.stderr)
            sys.exit(result.returncode)

    size_mb = DB_PATH.stat().st_size / 1024 / 1024
    print(f"\nBase lista: {DB_PATH.relative_to(ROOT)} ({size_mb:.1f} MB) en {time.perf_counter() - t0:.1f} s")


if __name__ == "__main__":
    main()
