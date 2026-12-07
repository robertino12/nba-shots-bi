# Documentación del proyecto

Punto de entrada para retomar el proyecto (también en chats nuevos con Claude). La guía original ya no se usa como referencia: lo vigente está acá.

Para instalación, generación de la base y arranque rápido del portal, empezar
por el [README principal](../README.md). Este índice reúne el contexto del
trabajo y enlaza la documentación de diseño.

| Archivo | Contenido |
|---|---|
| [enunciado.md](enunciado.md) | Título, objetivo, preguntas de investigación, alcance mínimo y extensiones (propuesta entregada) + adelanto de respuestas |
| [plan.md](plan.md) | Pasos 2 a 7 en detalle (y resumen de 8–10) |
| [decisiones.md](decisiones.md) | Stack, modelado, registro de decisiones tomadas y **pendientes** con trade-offs |
| [etl.md](etl.md) | **ETL**: flujo, qué hace cada script, decisiones con su por qué y trade-offs, validaciones, cómo correrlo y depurarlo |
| [modelo.md](modelo.md) | **Contrato ETL ↔ portal**: tablas, columnas, claves, jerarquías, vistas, páginas, por qué de cada decisión y glosario. DDL en `etl/sql/` |
| [referencia.md](referencia.md) | Números esperados, inconsistencias de los datos, familias, medidas de la cancha, diccionario de columnas |
| [app.md](app.md) | **Guía breve para exponer el portal**: qué cuenta cada página, cómo leer sus gráficos, hallazgos y cautelas |
| [historial-app.md](historial-app.md) | Registro de cambios técnicos, motivos y verificaciones del portal |

## Resumen

- **Materia:** Tecnologías Aplicadas para BI (UNLP). **Presentación: 9/12/2026** (20–25 min, demo en vivo + video de respaldo, subir a Moodle).
- **Tema:** tiros de campo de la NBA, temporada 2003-04 ("2004") vs 2023-24 ("2024"), con modelo estrella + portal interactivo.
- **Datos:** `data/raw/NBA_2004_Shots.csv` (189.803 tiros) y `data/raw/NBA_2024_Shots.csv` (218.701). Fuente: github.com/DomSamangy/NBA_Shots_04_25 (= Kaggle mexwell/nba-shots). Mismas 26 columnas. Solo temporada regular. Los CSV no están en git.
- **Stack:** Python + pandas (ETL) → DuckDB (`db/nba.duckdb`, no está en git) → Streamlit + Plotly → Streamlit Community Cloud.
- **Grano:** un tiro de campo intentado.
- **Roles:** A = **Robertino** (ETL y modelo, rama `etl`). B = **Alejo** (portal y storytelling, rama `app`).
- **Git:** no se hace push a `main` hasta que Robertino lo indique.

## Portal: páginas y preguntas de investigación

El portal se ejecuta con `streamlit run app/streamlit_app.py` después de crear
`db/nba.duckdb` mediante `python etl/run_all.py`. Las consultas compartidas están
en `app/data_access.py`; leen `vw_shots_enriched` en modo solo lectura y cachean
los resultados. Para la guía de exposición y las definiciones sencillas de FGA,
FG%, eFG%, 3PA y el resto de métricas, ver [app.md](app.md) y el
[README principal](../README.md).

| Pregunta | Página | Contenido y criterio de cálculo |
|---|---|---|
| 1. ¿Cómo varió la proporción de tiros de 2 y 3 puntos? | `app/pages/1_Distribucion_de_tiros.py` | Indicadores de triples, FG%, eFG%, puntos por tiro, FGA y 3PA por equipo/partido (o jugador/partido si se filtra uno); composición de tiros de 2/3 y distribución por familias. |
| 2. ¿Cómo se desplazó espacialmente el mapa de tiros? | `app/pages/2_Desplazamiento_espacial.py` | Canchas comparables y variación por sector. Consume `zone_sector` y `zone_sector_order` del ETL, sin rehacer la clasificación a partir de los CSV. |
| 3. ¿Cómo evolucionó la eficiencia por zona? | `app/pages/3_Eficiencia_por_zona.py` | FG% y puntos por tiro agrupados por familia de zona; los gráficos muestran el tamaño de muestra en el hover. |
| 4. ¿Qué impacto tuvo el cambio en franquicias y jugadores? | `app/pages/4_Impacto_en_franquicias_y_jugadores.py` | Top 10 franquicias por triples intentados por partido y top 10 jugadores por 3PA en cada temporada, con 3P% y eFG% de contexto. |
| Cierre: toma de decisiones | `app/pages/5_Conclusiones.py` | Hallazgos, recomendaciones y límites. Sin filtros (cifras de liga). |

### Filtros, denominadores y lectura de la página espacial

- Las páginas 1–3 ofrecen filtros de franquicia, jugador, período y momento del
  período. La página 4 ofrece período y momento, para que el ranking mantenga
  el alcance de liga.
- Los filtros se aplican al numerador y al total de intentos usado para
  calcular participaciones. En tasas por partido filtradas por contexto se
  conserva como denominador el número de partidos elegibles del equipo o
  jugador; elegir un cuarto o momento no convierte la métrica en "por partido
  filtrado". Las fórmulas de las métricas están explicadas en el
  [README principal](../README.md).
- La página 2 compara ambas temporadas. Si algún filtro deja una de ellas sin
  tiros, informa que no puede hacer la comparación y detiene los gráficos.
- Los 14 sectores se agrupan y ordenan según `zone_sector` y
  `zone_sector_order`, tal como los produce el ETL. Los porcentajes se dividen
  por todos los intentos de esa temporada que cumplen los mismos filtros.
- Los órdenes 13 ("Triple - sector sin identificar") y 14
  ("Campo propio - Backcourt") se muestran en la leyenda y el resumen, fuera
  de la cancha esquemática. La pintura sigue como un único sector.

### Hallazgos de referencia para el storytelling

- Los triples pasan de **18,7%** a **39,5%** del volumen; los intentos de
  triple por equipo y partido pasan de **14,9** a **35,1**.
- La media distancia baja de **35,65%** a **11,24%**.
- La Restricted Area pasa de **31,27%** a **29,57%**.
- Los tiros etiquetados "Back Court" sin sector pasan de **109** a **32**;
  se mantienen separados en vez de asignarles un ángulo no disponible.
- El ETL registró **55/55 validaciones en verde**. La página 2 se contrastó
  contra los porcentajes de referencia y las páginas del portal se ejecutaron
  con Streamlit AppTest.

## Estado

- [x] Paso 1 — Setup (repo, estructura, `.venv`, `requirements.txt`, CSV, ramas)
- [x] Paso 2 — EDA (`notebooks/01_eda.ipynb`, con resumen de inconsistencias al final; 16 en total, 3 nuevas)
- [x] Paso 3 — Diseño del modelo (`docs/modelo.md`, `etl/sql/schema.sql`, `etl/sql/views.sql`, `docs/modelo.dbml`). Diagrama en `docs/img/modelo.png`
- [x] Paso 4A — ETL (`etl/`, `docs/etl.md`): `python etl/run_all.py` reconstruye `db/nba.duckdb` con 55 validaciones en verde
- [x] Paso 4B — Portal, integrado con `vw_shots_enriched` en la rama `app`
- [x] Paso 5 — MVP de punta a punta (ETL, consultas y filtros comprobados en `app`)
- [x] Paso 6 — Cuatro páginas del portal, una por pregunta de investigación
- [x] Paso 7 — Storytelling (portada, mensaje por página y `5_Conclusiones.py`; guion en `app.md`)
- [x] Paso 9 — Presentación (19 diapositivas con notas; fuente en `presentacion/`, capturas en `docs/img/app/`)
- [ ] Pasos 8 y 10 — Deploy + video (fuera de alcance por decisión del equipo), extensiones

Pendientes: las entregas de los pasos 8–10 (la presentación reutiliza el guion
de `app.md`). Ver también `decisiones.md`,
sección 4.
