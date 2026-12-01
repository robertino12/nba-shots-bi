"""Corre el pipeline de ETL de punta a punta, reconstruyendo db/nba.duckdb desde cero."""

import subprocess
import sys

STEPS = [
    "01_staging.py",
    "02_clean.py",
    "03_dims.py",
    "04_fact.py",
    "05_checks.py",
]


def main():
    for step in STEPS:
        print(f"==> {step}")
        subprocess.run([sys.executable, f"etl/{step}"], check=True)


if __name__ == "__main__":
    main()
