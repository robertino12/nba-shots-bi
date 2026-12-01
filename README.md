# nba-shots-bi

La evolución del tiro en la NBA (2004 vs. 2024) — Trabajo Final de Tecnologías Aplicadas para Business Intelligence (UNLP, 2026).

Compara los tiros de la temporada 2003-04 ("2004") contra la 2023-24 ("2024") con un modelo dimensional (esquema estrella) y un portal interactivo en Streamlit.

## Estructura del repo

```
data/raw/            CSVs de Kaggle / GitHub (no se suben a git, ver .gitignore)
notebooks/01_eda.ipynb
etl/01_staging.py 02_clean.py 03_dims.py 04_fact.py 05_checks.py
etl/run_all.py       corre todo el pipeline de punta a punta
db/nba.duckdb         (se genera al correr el ETL)
app/streamlit_app.py  app/pages/...  app/court.py
```

## Cómo correr el proyecto

1. Crear y activar el entorno virtual:

   ```
   python -m venv .venv
   .venv\Scripts\activate      # Windows
   source .venv/bin/activate   # macOS/Linux
   ```

2. Instalar dependencias:

   ```
   pip install -r requirements.txt
   ```

3. Bajar los CSV (`NBA_2004_Shots.csv` y `NBA_2024_Shots.csv`) y ponerlos en `data/raw/`. Fuente: [Kaggle mexwell/nba-shots](https://www.kaggle.com/datasets/mexwell/nba-shots) o el [repo original](https://github.com/DomSamangy/NBA_Shots_04_25).

4. Correr el pipeline de ETL (reconstruye `db/nba.duckdb` desde cero):

   ```
   python etl/run_all.py
   ```

5. Levantar el portal:

   ```
   streamlit run app/streamlit_app.py
   ```

## Flujo de trabajo

Cada uno trabaja en su rama (`etl`, `app`) y mergea a `main` cuando algo funciona. A (ETL y modelo dimensional) toca `etl/`; B (portal) toca `app/`.
