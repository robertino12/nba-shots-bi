# Decisiones

Decisiones de stack y de modelado (con su justificación, para defenderlas en la presentación), registro de decisiones tomadas durante el proyecto y lista de pendientes.

---

## 1. Decisiones de stack

| Decisión | Alternativas | Justificación |
|---|---|---|
| Python + pandas + SQL de DuckDB para el ETL | Pentaho, Spark, dlt | En la lista de la cátedra. Rápido de aprender con IA; todo queda como código versionado y reproducible. Pentaho es más lento de aprender en 8 días. Spark es para datos que no entran en una máquina; 408k filas (~80 MB) entran sobradas en memoria. |
| Sin orquestador | Airflow, Prefect, Luigi | El pipeline corre una vez sobre datos históricos que no cambian. `run_all.py` cumple el rol. Se menciona como mejora si los datos se actualizaran diariamente. |
| DuckDB como base dimensional | PostgreSQL, MySQL, SQLite, chDB | Analítica (columnar), ideal para agregaciones de BI. Sin servidor: un archivo. SQL completo (vistas, funciones de ventana). Postgres exige servidor y complica el deploy. SQLite es orientada a filas y más lenta para agregar. |
| Streamlit + Plotly para el portal | Grafana (de la cátedra), Power BI, Looker Studio, Tableau | El shot chart sobre una cancha dibujada es la visualización central y requiere control total. En Plotly es código directo; en los otros requiere plugins o imágenes de fondo. Streamlit da filtros y páginas en Python puro, y deploy gratuito con link público. |
| Streamlit Community Cloud | Render, Hugging Face Spaces, local | Gratis, se conecta a GitHub en minutos, se actualiza con cada push. |

## 2. Decisiones de modelado

| Decisión | Justificación |
|---|---|
| Esquema estrella (no copo de nieve) | Estándar de Kimball para BI: una unión por dimensión, fácil de entender y explicar. Con este volumen no hace falta normalizar dimensiones. |
| Grano: un tiro intentado | El nivel más detallado disponible. Permite responder cualquier pregunta agregando; un grano agregado pierde información. El shot chart necesita las coordenadas de cada tiro. |
| Claves sustitutas (enteros) | Independizan el modelo de la fuente, permiten miembros "Desconocido" y uniones más rápidas. Se conservan las claves naturales (TEAM_ID, PLAYER_ID, GAME_ID) para trazabilidad. |
| TEAM_ID como identificador de franquicia | La NBA mantiene el TEAM_ID aunque la franquicia cambie de ciudad o nombre (verificado: NJN/BKN, NOH/NOP, SEA/OKC, Clippers). Más robusto que mapear nombres a mano. |
| `dim_team` con una fila por (franquicia, temporada) | El nombre y la abreviatura cambian entre temporadas; `franchise_name` da un nombre común para comparar. |
| `dim_player` con una fila por (jugador, temporada) | LeBron James está en ambas temporadas con posición distinta (SG / PF). Así cada tiro conserva la posición que el jugador tenía esa temporada, que es lo que necesita la extensión por posición. Mismo criterio que `dim_team`. Para seguir a un jugador entre temporadas se usa `player_id`. |
| El equipo va en la tabla de hechos, no en `dim_player` | 67 y 75 jugadores por temporada jugaron en más de un equipo. |
| Medidas aditivas (`shot_attempt`, `shot_made`, `points`, `is_three`) | Se suman en cualquier dimensión. Los porcentajes (FG%, eFG%) **siempre como cociente de sumas** (`SUM(shot_made)/SUM(shot_attempt)`), nunca promedio de porcentajes. |
| `loc_x`, `loc_y`, `shot_distance` como atributos degenerados | Propios de cada tiro; viven en la tabla de hechos. |
| `dim_context` y posición desde el inicio | Cuestan poco y convierten las extensiones (clutch, posición) en trabajo solo de portal. |
| Familias de acción y de zona | El vocabulario de ACTION_TYPE cambió (taxonomía). Familias estables evitan confundir un cambio de clasificación con un cambio de juego. |
| SHOT_TYPE manda para los puntos | Es el registro oficial. BASIC_ZONE es derivada de las coordenadas y tiene contradicciones en el borde de la línea de 3. |
| No eliminar duplicados exactos | Son palmeos reales en el mismo segundo. 29 filas de 408.504 (0,007%). |
| Heatmap normalizado por % de tiros | 2024 tiene 15% más tiros; con conteos absolutos todo se vería "más rojo". Se compara la distribución, que es lo que pregunta la investigación. |
| eFG% en el alcance mínimo (aunque el enunciado lo lista como extensión) | Cuesta una línea de SQL y la pregunta 3 habla de "eficiencia", que el FG% solo no captura (no pondera el triple). |

## 3. Registro de decisiones del proyecto

| Fecha | Decisión |
|---|---|
| 1/12 | Roles: **A = Robertino** (datos: ETL y modelo, rama `etl`). **B = Alejo** (portal: Streamlit, Plotly, storytelling, rama `app`). |
| 1/12 | `dim_player` por (jugador, temporada). |
| 1/12 | GAME_DATE se lee como VARCHAR y se parsea explícito con `strptime(GAME_DATE, '%m-%d-%Y')::DATE`, en vez de confiar en la auto-detección de `read_csv_auto`. Así el formato queda documentado en el código y no depende de la heurística. |
| 1/12 | `db/nba.duckdb` **no** se commitea en las ramas de trabajo (está en `.gitignore`); cada uno la regenera con `python etl/run_all.py`. Se agrega a `main` (con `git add -f`) solo para el deploy en Streamlit Cloud. Evita conflictos con un archivo binario. |
| 1/12 | No se hace push a `main` hasta que Robertino lo indique. |
| 1/12 | `dim_zone` sin SHOT_TYPE: clave natural (basic_zone, zone_name, zone_range), 20 filas. El valor del tiro sale solo de `fact_shot.is_three` (SHOT_TYPE). Dimensión puramente espacial; para filtrar triples se usa `is_three`. |
| 1/12 | `shot_id` = `ROW_NUMBER() OVER (ORDER BY SEASON_1, GAME_ID, QUARTER, secs_left DESC, PLAYER_ID, LOC_X, LOC_Y, ACTION_TYPE, SHOT_MADE)`. Mismo id en cada corrida; los únicos empates son duplicados exactos (verificado). |
| 1/12 | `dim_game` tiene `month_num` con el orden de la temporada (Oct = 1 … Abr = 7) además de `month_label`. |
| 1/12 | Eje X de los shot charts sin invertir. El portal muestra familias de zona ("Triple de esquina", sin izquierda/derecha); la orientación se aclara en las notas metodológicas. |
| 1/12 | Pregunta 2: se responde tal cual y se muestra que el "incremento en restricted area" no se cumple (RA 31,3% → 29,6%; crece la pintura, 14,4% → 19,7%). Narrativa: el tiro cerca del aro se mantiene y es más eficiente; lo que desaparece es la media distancia y lo que la reemplaza es el triple. |
| 1/12 | `dim_game` referencia a local y visitante con `home_team_key` / `away_team_key` (claves sustitutas a `dim_team`, patrón role-playing dimension). `dim_team` se construye antes que `dim_game`. |

---

## 4. Pendientes

Cada uno con opciones, trade-off y recomendación. Al decidir, pasarlo al registro de la sección 3.

### P1. Detalles del portal (los decide Alejo)

- **Colores fijos para 2004 y 2024:** sugerencia, un par de alto contraste y apto para daltonismo (p. ej. gris azulado para 2004 y naranja para 2024), definido una sola vez en `app/theme.py`.
- **Nombres de las páginas de `app/pages/` y vistas adicionales:** en el Paso 3 (contrato en `docs/modelo.md`).
