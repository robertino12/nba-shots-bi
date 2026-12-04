# Documentación del proyecto

Punto de entrada para retomar el proyecto (también en chats nuevos con Claude). La guía original ya no se usa como referencia: lo vigente está acá.

| Archivo | Contenido |
|---|---|
| [enunciado.md](enunciado.md) | Título, objetivo, preguntas de investigación, alcance mínimo y extensiones (propuesta entregada) + adelanto de respuestas |
| [plan.md](plan.md) | Pasos 2 a 7 en detalle (y resumen de 8–10) |
| [decisiones.md](decisiones.md) | Stack, modelado, registro de decisiones tomadas y **pendientes** con trade-offs |
| [etl.md](etl.md) | **ETL**: flujo, qué hace cada script, decisiones con su por qué y trade-offs, validaciones, cómo correrlo y depurarlo |
| [modelo.md](modelo.md) | **Contrato ETL ↔ portal**: tablas, columnas, claves, jerarquías, vistas, páginas, por qué de cada decisión y glosario. DDL en `etl/sql/` |
| [referencia.md](referencia.md) | Números esperados, inconsistencias de los datos, familias, medidas de la cancha, diccionario de columnas |

## Resumen

- **Materia:** Tecnologías Aplicadas para BI (UNLP). **Presentación: 9/12/2026** (20–25 min, demo en vivo + video de respaldo, subir a Moodle).
- **Tema:** tiros de campo de la NBA, temporada 2003-04 ("2004") vs 2023-24 ("2024"), con modelo estrella + portal interactivo.
- **Datos:** `data/raw/NBA_2004_Shots.csv` (189.803 tiros) y `data/raw/NBA_2024_Shots.csv` (218.701). Fuente: github.com/DomSamangy/NBA_Shots_04_25 (= Kaggle mexwell/nba-shots). Mismas 26 columnas. Solo temporada regular. Los CSV no están en git.
- **Stack:** Python + pandas (ETL) → DuckDB (`db/nba.duckdb`, no está en git) → Streamlit + Plotly → Streamlit Community Cloud.
- **Grano:** un tiro de campo intentado.
- **Roles:** A = **Robertino** (ETL y modelo, rama `etl`). B = **Alejo** (portal y storytelling, rama `app`).
- **Git:** no se hace push a `main` hasta que Robertino lo indique.

## Estado

- [x] Paso 1 — Setup (repo, estructura, `.venv`, `requirements.txt`, CSV, ramas)
- [x] Paso 2 — EDA (`notebooks/01_eda.ipynb`, con resumen de inconsistencias al final; 16 en total, 3 nuevas)
- [x] Paso 3 — Diseño del modelo (`docs/modelo.md`, `etl/sql/schema.sql`, `etl/sql/views.sql`, `docs/modelo.dbml`). Diagrama en `docs/img/modelo.png`. Falta que Alejo lo revise
- [x] Paso 4A — ETL (`etl/`, `docs/etl.md`): `python etl/run_all.py` reconstruye `db/nba.duckdb` con 55 validaciones en verde
- [ ] Paso 4B — Portal
- [ ] Paso 5 — MVP de punta a punta
- [ ] Paso 6 — Completar el portal
- [ ] Paso 7 — Storytelling
- [ ] Pasos 8–10 — Deploy + video, presentación, extensiones

Pendientes abiertos: ver `decisiones.md`, sección 4.
