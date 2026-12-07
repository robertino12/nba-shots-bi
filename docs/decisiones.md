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
| Solo lo que responde las preguntas | El modelo incluye únicamente lo que responde las 4 preguntas de investigación, los filtros del alcance mínimo (franquicia, jugador, contexto) o da un dato para el storytelling. Lo que se sacó y cómo volver a agregarlo: sección 5. |
| Esquema estrella (no copo de nieve) | Estándar de Kimball para BI: una unión por dimensión, fácil de entender y explicar. Con este volumen no hace falta normalizar dimensiones. |
| Grano: un tiro intentado | El nivel más detallado disponible. Permite responder cualquier pregunta agregando; un grano agregado pierde información. El shot chart necesita las coordenadas de cada tiro. |
| Claves sustitutas (enteros) | Independizan el modelo de la fuente, permiten miembros "Desconocido" y uniones más rápidas. Se conservan las claves naturales (TEAM_ID, PLAYER_ID) para trazabilidad. |
| TEAM_ID como identificador de franquicia | La NBA mantiene el TEAM_ID aunque la franquicia cambie de ciudad o nombre (verificado: NJN/BKN, NOH/NOP, SEA/OKC, Clippers). Más robusto que mapear nombres a mano. |
| `dim_team` con una fila por (franquicia, temporada) | El nombre y la abreviatura cambian entre temporadas; `franchise_name` da un nombre común para comparar. |
| `dim_player` con una fila por jugador (clave natural PLAYER_ID) | Sin la posición, el jugador no tiene atributos que cambien entre temporadas (el nombre es único por id). Si se agrega la posición, pasa a (jugador, temporada): sección 5. |
| El equipo va en la tabla de hechos, no en `dim_player` | 67 y 75 jugadores por temporada jugaron en más de un equipo. |
| Medidas aditivas (`shot_attempt`, `shot_made`, `points`, `is_three`) | Se suman en cualquier dimensión. Los porcentajes (FG%, eFG%) **siempre como cociente de sumas** (`SUM(shot_made)/SUM(shot_attempt)`), nunca promedio de porcentajes. |
| `loc_x`, `loc_y`, `shot_distance` como atributos degenerados | Propios de cada tiro; viven en la tabla de hechos. Coordenadas para los shot charts; distancia para el dato de storytelling (11,6 → 13,5 pies de promedio). |
| `game_id` como dimensión degenerada (sin `dim_game`) | Del partido solo hace falta contarlos para los promedios "por partido". |
| `dim_context` (cuarto + tramo de tiempo) | Cubre el filtro de "contexto de juego" del alcance mínimo. |
| `dim_zone` por BASIC_ZONE + ZONE_NAME, con familia y sector | BASIC_ZONE es la zona oficial de las preguntas 2 y 3; la familia junta las esquinas y da las 6 categorías de la historia; el sector (14) reparte media distancia y triples por ángulo para la página 2. El detalle fino lo dan las coordenadas. |
| SHOT_TYPE manda para los puntos | Es el registro oficial. BASIC_ZONE es derivada de las coordenadas y tiene contradicciones en el borde de la línea de 3. |
| No eliminar duplicados exactos | Son palmeos reales en el mismo segundo. 29 filas de 408.504 (0,007%). |
| Heatmap normalizado por % de tiros | 2024 tiene 15% más tiros; con conteos absolutos todo se vería "más rojo". Se compara la distribución, que es lo que pregunta la investigación. |
| eFG% en el alcance mínimo (aunque el enunciado lo lista como extensión) | Cuesta una línea de SQL y la pregunta 3 habla de "eficiencia", que el FG% solo no captura (no pondera el triple). |

## 3. Registro de decisiones del proyecto

| Fecha | Decisión |
|---|---|
| 1/12 | Roles: **A = Robertino** (datos: ETL y modelo, rama `etl`). **B = Alejo** (portal: Streamlit, Plotly, storytelling, rama `app`). |
| 1/12 | `dim_player` por (jugador, temporada). *(Reemplazada el 2/12: por jugador.)* |
| 1/12 | GAME_DATE se lee como VARCHAR y se parsea explícito con `strptime(GAME_DATE, '%m-%d-%Y')::DATE`, en vez de confiar en la auto-detección de `read_csv_auto`. Así el formato queda documentado en el código y no depende de la heurística. *(El 2/12 GAME_DATE salió del modelo; se sigue leyendo como VARCHAR en staging.)* |
| 1/12 | `db/nba.duckdb` **no** se commitea en las ramas de trabajo (está en `.gitignore`); cada uno la regenera con `python etl/run_all.py`. Se agrega a `main` (con `git add -f`) solo para el deploy en Streamlit Cloud. Evita conflictos con un archivo binario. |
| 1/12 | No se hace push a `main` hasta que Robertino lo indique. |
| 1/12 | `dim_zone` sin SHOT_TYPE: clave natural (basic_zone, zone_name, zone_range), 20 filas. El valor del tiro sale solo de `fact_shot.is_three` (SHOT_TYPE). Dimensión puramente espacial; para filtrar triples se usa `is_three`. *(El 2/12 se redujo a BASIC_ZONE, 7 filas; sigue sin SHOT_TYPE.)* |
| 1/12 | `shot_id` = `ROW_NUMBER() OVER (ORDER BY SEASON_1, GAME_ID, QUARTER, secs_left DESC, PLAYER_ID, LOC_X, LOC_Y, ACTION_TYPE, SHOT_MADE)`. Mismo id en cada corrida; los únicos empates son duplicados exactos (verificado). |
| 1/12 | `dim_game` tiene `month_num` con el orden de la temporada (Oct = 1 … Abr = 7) además de `month_label`. *(Reemplazada el 2/12: `dim_game` eliminada.)* |
| 1/12 | Eje X de los shot charts sin invertir. El portal muestra familias de zona ("Triple de esquina", sin izquierda/derecha); la orientación se aclara en las notas metodológicas. *(Actualización 2/12: el resumen por sectores conserva las etiquetas izquierda/derecha de la NBA, desde la perspectiva del tirador.)* |
| 1/12 | Pregunta 2: se responde tal cual y se muestra que el "incremento en restricted area" no se cumple (RA 31,3% → 29,6%; crece la pintura, 14,4% → 19,7%). Narrativa: el tiro cerca del aro se mantiene y es más eficiente; lo que desaparece es la media distancia y lo que la reemplaza es el triple. |
| 1/12 | `dim_game` referencia a local y visitante con `home_team_key` / `away_team_key` (claves sustitutas a `dim_team`, patrón role-playing dimension). `dim_team` se construye antes que `dim_game`. *(Reemplazada el 2/12: `dim_game` eliminada.)* |
| 2/12 | **Paso 3 cerrado:** contrato en `docs/modelo.md`. |
| 2/12 | Sin nada de clutch en el modelo por ahora (se quita `is_clutch` de `dim_context`): es una extensión. Si se hace, se filtra en el portal con `quarter` y `time_bucket`. |
| 2/12 | Tablas con DDL explícito (`etl/sql/schema.sql`: tipos, PRIMARY KEY, FOREIGN KEY, UNIQUE sobre la clave natural, NOT NULL) y carga con `INSERT ... SELECT`, en vez de `CREATE TABLE AS`. DuckDB rechaza solo claves duplicadas u huérfanas. |
| 2/12 | Vistas: `vw_shots_enriched` como fuente de todo lo filtrable; `vw_team_games` y `vw_player_games` como denominadores "por partido" (sin filtros de contexto); `vw_kpi_league_season`, `vw_kpi_zone_season` y `vw_kpi_franchise_season` agregadas sin filtros. |
| 2/12 | Páginas: `1_Distribucion_de_tiros.py`, `2_Desplazamiento_espacial.py`, `3_Eficiencia_por_zona.py`, `4_Franquicias_y_jugadores.py`, `5_Notas_metodologicas.py` (Alejo puede renombrar avisando). |
| 2/12 | `dim_context` agrega `time_bucket_order` (1–4) para ordenar los tramos en el portal. 25 filas (en OT no hay "Resto"). Sin miembro "Desconocido" en las dimensiones (no hay claves faltantes). |
| 2/12 | **Poda del modelo:** solo queda lo que responde las preguntas o el storytelling. Se sacan `dim_action`, la posición del jugador, `dim_game` (queda `game_id` en el hecho) y el detalle de zona (`zone_name`, `zone_abb`, `zone_range`); `secs_left` no se guarda en el hecho (solo sirve en el ETL). Detalle y cómo volver a agregar cada cosa: sección 5. |
| 2/12 | `dim_player` por jugador (PLAYER_ID, 1.007 filas): sin posición no hay atributos que cambien entre temporadas. |
| 2/12 | `shot_distance` se mantiene para el dato de storytelling (distancia promedio 11,6 → 13,5 pies): `vw_kpi_league_season.avg_shot_distance`. |
| 2/12 | Corrección de `referencia.md` #15: son 141 tiros (no 5) con BASIC_ZONE "Above the Break 3" y rango "Back Court Shot". Con `dim_zone` reducida a BASIC_ZONE ya no afecta al modelo. |
| 2/12 | Página 2 compara la distribución como porcentaje del total de intentos en las zonas del TP: zona restringida, pintura no-RA, cinco sectores de media distancia y cinco sectores de triples. Se usan `BASIC_ZONE` para el tipo de zona y `ZONE_NAME` para el sector; los 141 tiros "Above the Break 3" con `ZONE_NAME = 'Back Court'` quedan en "sector sin identificar", sin inventar su ángulo. El mapa por coordenadas se conserva como detalle y no como visual principal. |
| 2/12 | La distribución por zonas de la página 2 se representa en dos medias canchas esquemáticas lado a lado, con una escala de color común y los porcentajes rotulados. La geometría ilustra los sectores; los valores provienen de `BASIC_ZONE` + `ZONE_NAME`. Los tiros sin sector identificable y Backcourt se muestran aparte; se conserva el gráfico de variación en puntos porcentuales. |
| 4/12 | Sin proceso de SCD en el ETL: no hay cargas incrementales ni cambios en la fuente. `dim_team` queda documentada como SCD híbrida tipo 1 + 2, versionada por temporada. Detalle: sección 6. |
| 4/12 | **Paso 4A cerrado:** ETL en `etl/`, documentado en `docs/etl.md`. Carga completa en cada corrida. 49 validaciones en `05_checks.py`. *(Primera versión: transformaciones en SQL de DuckDB. Reemplazada el mismo 4/12 por pandas, ver abajo.)* |
| 4/12 | Tablas intermedias en un archivo aparte, `db/work.duckdb`: `db/nba.duckdb` tiene solo el contrato y pesa 16 MB en vez de 30,5. *(Reemplazada el 4/12: los intermedios pasan a Parquet en `data/interim/`, misma separación.)* |
| 4/12 | Lookup de claves en `04_fact.py` con `LEFT JOIN` + `NOT NULL` del DDL: un tiro sin su fila en una dimensión corta la carga en vez de desaparecer (como haría un `INNER JOIN`). *(En pandas: `merge(how="left", validate="many_to_one")` + chequeo de claves nulas.)* |
| 4/12 | **ETL migrado a pandas:** toda la transformación (staging, limpieza, dimensiones, lookup del hecho, validaciones) en pandas; DuckDB solo como destino (`schema.sql`, carga de DataFrames con `append(..., by_name=True)`, `views.sql`). Motivo: el SQL resultaba pesado de leer y mantener; pandas es la herramienta del EDA. Intermedios en Parquet (`data/interim/`, fuera de git). La base resultante es idéntica a la de la versión SQL (0 diferencias en tablas, vistas, `shot_id` y tipos). Tipos de los 26 campos declarados por nombre en `read_csv`. |
| 4/12 | `zone_key` ordenado por distancia al aro (RA = 1 … Backcourt = 7): `ORDER BY zone_key` sirve para ordenar los gráficos. `team_key`: 2004 primero (1–29), después 2024 (30–59). *(Actualizada el 4/12: con el sector, `zone_key` 1–16 sigue `zone_sector_order` y, dentro de la pintura, ZONE_NAME de izquierda a derecha.)* |
| 4/12 | **P2 resuelto: sector en el modelo.** `dim_zone` pasa a 16 filas, clave natural (`basic_zone`, `zone_name`), con `zone_sector` (14 valores, las etiquetas que definió el portal en `app/zone_charts.py`) y `zone_sector_order` (1–14); las tres columnas también en `vw_shots_enriched`. Acordado con Alejo: la pintura es un solo sector; los 141 triples "Back Court" quedan como 'Triple - sector sin identificar', aparte. La clasificación vive en `02_clean.py` (`ZONE_SECTORS`); el portal solo agrupa. Jerarquía de zona: `zone_family` → `basic_zone` → `zone_sector` → `zone_name`. `05_checks.py` pasa a 55 validaciones (cardinalidades, jerarquía, 109 + 32 sin identificar y media distancia 35,65% / 11,24%, los números que había dado el portal con los CSV). El resto de la base no cambia (verificado contra la versión anterior). |
| 7/12 | El portal, la presentación y la documentación de uso dejan de mencionar que la hipótesis de la pregunta 2 (aumento de la Restricted Area) no se cumple. Las cifras de la Restricted Area se siguen mostrando, sin ese encuadre. Reemplaza la decisión del 1/12 sobre la pregunta 2. |

---

## 4. Pendientes

Cada uno con opciones, trade-off y recomendación. Al decidir, pasarlo al registro de la sección 3.

### P1. Detalles del portal (los decide Alejo)

- **Colores fijos para 2004 y 2024:** sugerencia, un par de alto contraste y apto para daltonismo (p. ej. gris azulado para 2004 y naranja para 2024), definido una sola vez en `app/theme.py`.

### ~~P2. Sector angular en el contrato de datos~~ — resuelto el 4/12

Ver el registro (sección 3) y `modelo.md` §3.5. Queda del lado del portal: pasar la página 2 de los CSV crudos a `vw_shots_enriched`, agrupando por `zone_sector` (`modelo.md` §5.1), y borrar el mapeo `_MID_RANGE_SECTORS` / `_ABOVE_BREAK_SECTORS` de `app/zone_charts.py`.

---

## 5. Elementos fuera del modelo (y cómo volver a agregarlos)

Criterio (2/12): el modelo solo tiene lo que responde las 4 preguntas, los filtros del alcance mínimo o un dato del storytelling. Lo que sigue se sacó con ese criterio; queda acá para que una extensión sepa a qué apuntaba cada cosa, por qué se sacó y qué tocar para recuperarla. En todos los casos los datos siguen en `stg_shots` (el CSV entero), así que volver a agregar algo es trabajo de ETL, no de conseguir datos.

### 5.1 Tipo de acción (`dim_action`: ACTION_TYPE + `action_family`)

- **Qué intentaba responder:** la mecánica del tiro (bandeja, volcada, tiro en suspensión, etc.) y si el cambio de época se explica también por *cómo* se tira, no solo por *desde dónde*. La hipótesis más concreta: que la suba del FG% en la Restricted Area (58,2% → 66,3%) se debiera a más volcadas.
- **Por qué se sacó:** ninguna de las 4 preguntas lo necesita, y la hipótesis no se sostiene: dentro de la Restricted Area la mezcla casi no cambia (volcadas 14,3% → 17,1%); lo que sube es el acierto dentro de cada tipo (bandeja 53,4% → 62,5%). Además el vocabulario cambió (29 valores en 2004, 48 en 2024, solo 19 en común) y algunas familias no son comparables (palmeos 7,4% → 14,5%, probablemente un cambio de clasificación). El cambio de vocabulario igual se cuenta como desafío de integración (EDA y notas metodológicas).
- **Cómo volver a agregarlo:** tabla `dim_action (action_key, action_type, action_family)` con clave natural ACTION_TYPE en Title Case (58 valores, 1 a 1 con el crudo; DuckDB no tiene `initcap`, hacerlo con `str.title()` de pandas). Familias: reglas de `referencia.md` §4. Agregar `action_key` a `fact_shot` y a `vw_shots_enriched`.

### 5.2 Posición del jugador (`position`, `position_group`)

- **Qué intentaba responder:** la extensión "desglose por posición" del enunciado: qué roles (bases, aleros, pivots) lideraron el cambio hacia el triple.
- **Por qué se sacó:** es una extensión, no parte de las 4 preguntas (mismo criterio que clutch).
- **Cómo volver a agregarlo:** columnas `position` y `position_group` en `dim_player`, con `COALESCE(NULLIF(POSITION, 'NA'), 'Desconocida')` (en el CSV los faltantes son el texto `NA`: 9 jugadores de 2024, 1.264 tiros). **Cambia el grano de `dim_player` a (jugador, temporada)** (clave natural `(player_id, season_key)`, 1.008 filas) porque LeBron James fue SG en 2004 y PF en 2024; el portal pasa a seguir jugadores entre temporadas por `player_id`. Usar `position_group` (G/F/C) porque hay posiciones combinadas ('SF-SG').

### 5.3 Partido como dimensión (`dim_game`: fecha, mes, local/visitante)

- **Qué intentaba responder:** (1) la evolución dentro de cada temporada (jerarquía temporada → mes → partido, con `month_num` Oct = 1 … Abr = 7); (2) análisis local vs visitante; (3) el denominador "partidos por equipo" a partir de local/visitante. También era el ejemplo de *dimensión de rol* (role-playing) para la presentación.
- **Por qué se sacó:** ninguna pregunta mira la evolución dentro de una temporada ni local/visitante, y los partidos por equipo se cuentan igual desde los tiros (`COUNT(DISTINCT game_id)`: los 59 equipos dan 82, verificado). Queda `game_id` en el hecho como dimensión degenerada.
- **Cómo volver a agregarlo:** `dim_game (game_key, game_id, season_key, game_date, month_num, month_label, home_team_key, away_team_key)`. Fecha: `strptime(GAME_DATE, '%m-%d-%Y')::DATE`. Local/visitante: mapeo (temporada, abreviatura) → TEAM_ID (59 pares 1 a 1) y unión con `dim_team`. Reemplazar `game_id` por `game_key` en `fact_shot`.

### 5.4 Detalle de zona (`zone_name`, `zone_abb`, `zone_range`)

- **Qué intentaba responder:** un corte espacial más fino que BASIC_ZONE: sector lateral (izquierda, centro, derecha) y rango de distancia (menos de 8 pies, 8–16, 16–24, 24+). Con eso `dim_zone` tenía 20 filas (clave natural basic_zone + zone_name + zone_range).
- **Por qué se sacó:** las preguntas 2 y 3 se responden con BASIC_ZONE y su familia, y el detalle espacial lo dan las coordenadas en el shot chart. De paso, la inconsistencia #15 (141 tiros "Above the Break 3" con rango "Back Court Shot") deja de afectar al modelo.
- **Cómo volver a agregarlo:** columnas en `dim_zone` con clave natural `(basic_zone, zone_name, zone_range)` (20 filas; `zone_abb` depende 1 a 1 de `zone_name`).
- **Actualización 2/12:** el resumen de la página 2 vuelve a necesitar el sector angular para media distancia y triples; ver pendiente P2. `ZONE_RANGE` sigue fuera del criterio de sectorización.
- **Actualización 4/12:** `zone_name` volvió al modelo, junto con el `zone_sector` derivado (`modelo.md` §3.5). Siguen fuera `zone_abb` (depende 1 a 1 de `zone_name`) y `zone_range` (contradice BASIC_ZONE en 141 tiros; el detalle de distancia lo dan `shot_distance` y las coordenadas).

### 5.5 Clutch (`is_clutch`)

- **Qué intentaba responder:** la extensión "clutch" del enunciado: ¿en los finales se tiraban más dobles de media distancia en 2004 y hoy se prioriza el triple?
- **Por qué se sacó:** es una extensión, no parte de las 4 preguntas.
- **Cómo volver a agregarlo:** no hace falta tocar el modelo: en el portal, filtrar `quarter >= 4 AND time_bucket = 'Últimos 24 s'` (definición del enunciado: último cuarto con menos de 24 s; decidir si se incluyen los alargues). La definición oficial de la NBA usa el marcador, que el dataset no trae. Excluir Backcourt y mostrar el tamaño de la muestra (unos pocos miles de tiros por temporada).

### 5.6 Segundos restantes en el hecho (`secs_left`)

- **Qué intentaba responder:** cortes de tiempo distintos de los cuatro tramos de `dim_context`.
- **Por qué se sacó:** ninguna página lo usa. Se sigue calculando en el ETL (`MINS_LEFT*60 + SECS_LEFT`) para armar `time_bucket` y ordenar `shot_id`.
- **Cómo volver a agregarlo:** columna `secs_left INTEGER` en `fact_shot` y en `vw_shots_enriched`.

---

## 6. Por qué no hay un proceso de SCD (slowly changing dimension)

**Pregunta de origen:** en el trabajo anterior de la materia (ETL con Pentaho sobre una base de pedidos de comida, con tablas de clientes, repartidores, zonas y pedidos) se pedía aplicar SCD por casos como "¿qué pasa si un cliente se muda?". ¿Por qué este modelo no tiene columnas de versión, fecha desde y fecha hasta, ni un paso tipo "Búsqueda/Actualización de dimensión"?

**Respuesta corta:** el ETL no necesita un proceso de SCD porque la fuente no cambia y la base se reconstruye desde cero. Pero el problema que resuelve una SCD sí aparece en el diseño: `dim_team` es una SCD híbrida tipo 1 + 2, versionada por temporada en vez de por fechas.

### 6.1 Qué resuelve una SCD

Una SCD define qué hacer cuando llega una carga nueva y cambió un atributo de una clave natural que ya está en la dimensión:

| Tipo | Qué hace | Paso típico en Pentaho |
|---|---|---|
| 1 | Pisa el valor viejo; se pierde la historia | Insertar/Actualizar |
| 2 | Agrega una fila nueva (nueva clave sustituta) con versión, fecha desde y fecha hasta; los hechos viejos siguen apuntando a la versión vieja | Búsqueda/Actualización de dimensión (Dimension lookup/update) |
| 6 (1 + 2) | Una fila por versión (tipo 2) más una columna con el valor vigente, que se actualiza en todas las versiones (tipo 1) | Búsqueda/Actualización de dimensión, con campos tipo 2 y campos que se pisan en todas las versiones ("punch through") |

En el trabajo de pedidos de comida tenía sentido: la fuente era un sistema transaccional vivo, el ETL corría cada cierto tiempo y, entre una corrida y otra, un cliente podía mudarse. Si se pisaba la dirección (tipo 1), los pedidos viejos quedaban asignados a la zona nueva y cambiaban los análisis por zona del pasado. Con tipo 2, cada pedido queda ligado a la dirección que tenía el cliente en ese momento.

### 6.2 Por qué acá no hace falta en el ETL

1. **La fuente es una foto cerrada.** Son dos CSV de temporadas terminadas (2003-04 y 2023-24). No hay un sistema que siga cambiando ni cargas nuevas que traigan atributos modificados.
2. **La carga es completa, no incremental.** `run_all.py` borra `db/nba.duckdb` y vuelve a cargar todo con `INSERT ... SELECT`. Nunca hay filas previas con las que comparar, así que no hace falta buscar si la fila existe para después actualizarla.
3. **El stack no es Pentaho** (sección 1), así que sus pasos no aplican. Lo equivalente a una SCD se resuelve en el diseño de las dimensiones, con SQL.

### 6.3 Dónde sí aparece la idea: `dim_team` (SCD híbrida tipo 1 + 2)

Cuando una franquicia cambia de nombre o de ciudad, la NBA mantiene el `TEAM_ID` (New Jersey Nets → Brooklyn Nets, Seattle SuperSonics → Oklahoma City Thunder, New Orleans Hornets → Pelicans). Es el mismo caso que el cliente que se muda. El modelo lo resuelve así (`modelo.md` §3.3):

| Pieza | Tipo de SCD |
|---|---|
| Una fila por (`team_id`, `season_key`) con `team_name` y `team_abbr` de esa época | **Tipo 2**: se guarda cada versión. La versión es la temporada, en vez de fecha desde/hasta |
| `franchise_name` = nombre actual (2024), repetido en todas las filas de la franquicia | **Tipo 1**: el valor vigente pisa al viejo en todas las versiones |

Cada tiro muestra el nombre real de su época y, aun así, se puede filtrar y agrupar por franquicia con su nombre actual.

**Por qué temporada y no fechas desde/hasta:** la temporada es el grano de tiempo del análisis y ningún equipo cambia de nombre a mitad de temporada, así que alcanza para identificar la versión. El hecho se une por una clave entera (`team_key`), sin buscar en qué rango de fechas cae cada tiro.

### 6.4 Las otras dimensiones

- **`dim_player`:** no tiene atributos que cambien (verificado: cada `player_id` tiene un solo nombre). El atributo que sí cambia, el equipo, está a propósito en el hecho (`fact_shot.team_key`): 67 jugadores en 2004 y 75 en 2024 cambiaron de equipo dentro de la temporada, así que ni siquiera un tipo 2 por temporada alcanzaría. Si se agrega la posición (sección 5.2), aparece el caso (LeBron pasó de SG a PF) y se resuelve igual que `dim_team`, con grano (jugador, temporada).
- **`dim_zone`, `dim_context`, `dim_season`:** son dominios fijos (la cancha, los cuartos y tramos de tiempo, las dos temporadas). No hay nada que versionar.

### 6.5 Cuándo habría que implementarla

Si el proyecto pasara a cargar temporadas nuevas sin rearmar la base y una franquicia cambiara de nombre, la carga de `dim_team` tendría que:

1. insertar las filas nuevas (`team_id`, temporada nueva) con el nombre de esa temporada (parte tipo 2);
2. actualizar `franchise_name` en todas las filas anteriores de esa franquicia (parte tipo 1).

Es lo mismo que hace "Búsqueda/Actualización de dimensión" en Pentaho con campos tipo 2 y campos "punch through". Las demás dimensiones se cargarían insertando solo las claves que todavía no existen.
