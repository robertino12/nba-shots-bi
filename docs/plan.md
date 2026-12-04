# Plan de trabajo — Pasos 2 a 7

A = Robertino (datos, rama `etl`). B = Alejo (portal, rama `app`). Los pasos "juntos" son puntos de sincronización. Contrato del modelo (tablas, vistas, DDL): `modelo.md`. Números esperados y reglas de familias: `referencia.md`. Justificaciones y pendientes: `decisiones.md`.

---

## Paso 2 — Exploración de los datos (A, con B mirando)

**Objetivo:** reproducir en un notebook propio el relevamiento de inconsistencias (`referencia.md`, sección 2), entenderlo y tener material para la diapositiva de "desafíos de integración".

**Tareas** (en `notebooks/01_eda.ipynb`):
1. Cargar ambos CSV con pandas y agregar una columna `season`.
2. Por columna: tipo, nulos y, para categóricas, `value_counts()` de cada temporada lado a lado.
3. Comparar conjuntos de valores: `set(df04.TEAM_NAME) ^ set(df24.TEAM_NAME)`. Repetir con ACTION_TYPE, HOME_TEAM y BASIC_ZONE.
4. Scatter de LOC_X vs LOC_Y por temporada (muestra de 20.000) para confirmar que las canchas se superponen.
5. Verificar que `sqrt(LOC_X² + (LOC_Y − 5,25)²)` ≈ SHOT_DISTANCE.
6. Duplicados (`df.duplicated()`): cuántos y qué son.
7. `pd.crosstab(SHOT_TYPE, BASIC_ZONE)` para las filas contradictorias.
8. Jugadores en ambas temporadas y su posición (sale LeBron, SG → PF).
9. Métricas de liga de `referencia.md` sección 1 (serán el test del ETL).
10. Celda Markdown final: inconsistencias y decisión de cada una.

**Entregable:** notebook ejecutado + lista de inconsistencias y decisiones.
**Terminado cuando:** podemos explicar sin mirar por qué no se compara ACTION_TYPE crudo, cómo se identifica una franquicia y en qué unidades están las coordenadas.
**Para la presentación:** barras de "tipos de acción que existen en una sola temporada" y tabla de franquicias renombradas.

---

## Paso 3 — Diseño del modelo dimensional (juntos) — HECHO 2/12, ver `modelo.md`

> Las tareas de abajo son el plan original. El modelo final (5 dimensiones, sin `dim_game` ni `dim_action`) está en `modelo.md`; lo que se sacó, en `decisiones.md` §5.

**Objetivo:** cerrar el esquema estrella y el **contrato** entre ETL y portal (nombres exactos de tablas, columnas y vistas). Desde acá A y B trabajan en paralelo.

**Tareas:**
1. Partir del DDL de `referencia.md` sección 3 (ya incluye las decisiones de `decisiones.md` sección 3).
2. Confirmar el grano: un registro por tiro intentado.
3. Por dimensión, clave natural (del CSV) y clave sustituta (entero del ETL):
   - `dim_season`: SEASON_1 → `season_key`
   - `dim_team`: (TEAM_ID, temporada) → `team_key`
   - `dim_player`: (PLAYER_ID, temporada) → `player_key`
   - `dim_game`: GAME_ID → `game_key`
   - `dim_zone`: (BASIC_ZONE, ZONE_NAME) → `zone_key` (ver `modelo.md` §3.5)
   - `dim_action`: ACTION_TYPE normalizado → `action_key`
   - `dim_context`: (QUARTER, time_bucket) → `context_key`
4. Jerarquías del portal: zona → familia de zona; acción → familia de acción; partido → mes → temporada.
5. Diagrama en dbdiagram.io (se genera desde el DDL) exportado como imagen.
6. Definir las vistas que consume el portal. Base: `vw_shots_enriched`. Candidatas: KPIs por temporada y franquicia, agregados por zona y temporada, agregados por jugador y temporada.
7. Definir los nombres de las páginas de `app/pages/` (una por pregunta).
8. Escribir el contrato en `docs/modelo.md`: tablas, columnas, tipos, una línea por columna, y las vistas.

**Entregable:** diagrama + `docs/modelo.md` + DDL.
**Terminado cuando:** Alejo puede escribir las consultas del portal sin preguntarle nada a Robertino.

---

## Paso 4A — ETL (A)

**Objetivo:** pipeline reproducible de los CSV a `db/nba.duckdb`, con validaciones automáticas.

| Script | Qué hace | Resultado |
|---|---|---|
| `01_staging.py` | Lee los CSV tal cual con `pd.read_csv`, tipo de cada columna declarado (GAME_DATE como texto) | `stg_shots` (408.504 filas) |
| `02_clean.py` | Normaliza (abajo) | `int_shots`, una fila por tiro |
| `03_dims.py` | Ejecuta `etl/sql/schema.sql`, arma cada dimensión con `drop_duplicates()` sobre `int_shots`, la ordena y numera la clave sustituta 1..n, y la carga. Orden de carga en `modelo.md` §7 | Las 5 dimensiones |
| `04_fact.py` | Une `int_shots` con cada dimensión por clave natural (`merge`); `shot_id` con orden fijo (ver `decisiones.md`); después ejecuta `etl/sql/views.sql` | `fact_shot` (408.504 filas) + vistas |
| `05_checks.py` | Corre las validaciones; si alguna falla, termina con error | Reporte en consola |
| `run_all.py` | Borra `db/nba.duckdb` y `data/interim/` y ejecuta los cinco scripts en orden | Base reconstruida desde cero |

Todo el ETL está hecho en pandas; DuckDB es solo el destino. Los intermedios (`stg_shots`, `int_shots`, `int_team_season`) quedan como Parquet en `data/interim/`, no en la base del portal. Detalle de la implementación, decisiones y trade-offs: [`etl.md`](etl.md).


**Transformaciones de `02_clean.py`:**
- `zone_family`: `referencia.md` sección 5.
- `is_three = SHOT_TYPE = '3PT Field Goal'`; `points = CASE WHEN SHOT_MADE THEN (CASE WHEN is_three THEN 3 ELSE 2 END) ELSE 0 END`.
- `period_label`: 1–4 → "1Q"…"4Q"; ≥ 5 → "OT".
- `secs_left = MINS_LEFT*60 + SECS_LEFT` (solo para `time_bucket` y el orden de `shot_id`; no va al modelo). **Ojo, solo si se transforma con SQL de DuckDB** (la versión actual usa pandas, que sí distingue mayúsculas): DuckDB no distingue mayúsculas: con `SELECT *, ... AS secs_left` queda pisado por `SECS_LEFT`. Usar `* EXCLUDE (SECS_LEFT)` (ver `modelo.md` §7).
- `time_bucket`: "Últimos 24 s" (≤ 24), "Último minuto" (25–60), "Últimos 5 min" (61–300), "Resto"; `time_bucket_order` 1–4.
- `team_abbr`: para cada (TEAM_ID, temporada), la abreviatura de HOME_TEAM/AWAY_TEAM que aparece en todos sus partidos (59 pares, 1 a 1).
- `franchise_name`: el `TEAM_NAME` de 2024 para cada TEAM_ID (todos los de 2004 tienen equivalente en 2024).

**Validaciones de `05_checks.py`:**
- Filas: `fact_shot` = 189.803 + 218.701 = 408.504.
- Ninguna clave sustituta nula en `fact_shot`.
- Clave natural única en cada dimensión (compuesta donde corresponde).
- Totales por temporada (tiros, aciertos, triples) iguales a `stg_shots`.
- 3PA por equipo y partido ≈ 14,9 y 35,1; FG% ≈ 43,9% y 47,4%; eFG% ≈ 47,1% y 54,7%.
- Partidos: 1.189 y 1.230. Equipos: 29 y 30. Filas: `dim_season` 2, `dim_team` 59, `dim_player` 1.007, `dim_zone` 16 (7 zonas oficiales, 14 sectores), `dim_context` 25. `vw_team_games`: 82 partidos para cada equipo.
- `fact_shot.season_key` igual al `season_key` de su equipo; cada `game_id` con una sola temporada y 2 equipos.

**Entregable:** `db/nba.duckdb` generado por `run_all.py`, validaciones en verde.
**Terminado cuando:** quien clona el repo corre `python etl/run_all.py` y obtiene la misma base.
**Forma de trabajo:** un script por vez, probado antes de pasar al siguiente.

---

## Paso 4B — Portal (B), en paralelo con 4A

**Objetivo:** resolver la parte visual difícil (cancha + shot chart) antes de que exista la base, trabajando sobre los CSV crudos.

**Tareas:**
1. `app/court.py`: `draw_court(fig)` agrega la cancha con `fig.add_shape(...)`, en pies (`referencia.md` sección 6).
2. Probarla con un scatter de 5.000 tiros: "Corner 3" en las esquinas y "Restricted Area" bajo el aro.
3. Shot chart como heatmap: `go.Histogram2d` o `px.density_heatmap` sobre LOC_X/LOC_Y, bins de 1,5–2 pies, `LOC_Y <= 47`, **normalizado como % de los tiros de la temporada**.
4. Mapa de diferencia: grilla de % por temporada con `numpy.histogram2d` (mismos bins), 2024 − 2004, `go.Heatmap` con escala divergente centrada en 0 (rojo = aumentó, azul = bajó, blanco = igual).
5. Esqueleto: `app/streamlit_app.py` como inicio y `app/pages/` con una página por pregunta.
6. Filtros en `st.sidebar` (alcance mínimo del enunciado): **franquicia, jugador** (dependiente de la franquicia) y **contexto de juego** (cuarto / tiempo restante). Temporada donde la página no compare ambas.
7. `app/db.py`: `@st.cache_resource` para la conexión DuckDB (`read_only=True`) y `@st.cache_data` para resultados. Al terminar A, solo cambia esta capa.
8. `app/theme.py`: colores fijos de 2004 y 2024 (los elige Alejo, pendiente P1 de `decisiones.md`).

**Entregable:** app que corre con `streamlit run app/streamlit_app.py`, con cancha, shot chart, mapa de diferencia y filtros (con datos crudos).
**Terminado cuando:** el mapa de diferencia muestra claramente el vacío de la media distancia y el crecimiento detrás de la línea de 3.

---

## Paso 5 — MVP de punta a punta (juntos, hito)

**Objetivo:** que el camino completo funcione al menos una vez: base → vista SQL → consulta del portal → gráfico → filtro.

**Tareas:**
1. Alejo corre `python etl/run_all.py` en su máquina (la base no está en git).
2. `app/db.py` pasa a leer de la base.
3. Una página completa (Resumen): KPIs por temporada con filtro por franquicia.
4. Comparar con `referencia.md` sección 1. Si no coincide, frenar y encontrar el error.
5. Mergear `etl` y `app` a `main` (cuando Robertino lo indique).

**Terminado cuando:** cambiar el filtro de franquicia cambia los KPIs y los totales de liga coinciden.
**Riesgo principal del proyecto:** que ETL y portal se junten recién al final. Este paso está para evitarlo.

---

## Paso 6 — Completar el portal

Una página por pregunta de investigación, todas leyendo de la base.

**Página 1 — Distribución de tiros (pregunta 1)**
- KPIs con `st.metric` (valor 2024 + delta vs 2004): % de triples, FG%, eFG%, puntos por tiro, FGA y 3PA por partido.
- Barras apiladas al 100%: tiros de 2 vs de 3 por temporada.
- Barras apiladas al 100% por familia de zona.

**Página 2 — Desplazamiento espacial (pregunta 2)**
- Dos shot charts lado a lado (`st.columns(2)`), misma escala de color.
- Mapa de diferencia debajo, como gráfico protagonista.
- Variación de % de tiros por familia de zona, mostrando explícitamente que la Restricted Area **no** sube (contra la hipótesis de la pregunta; ver `decisiones.md`).
- Filtros de franquicia y jugador (p. ej. mismo equipo en 2004 vs 2024).

**Página 3 — Eficiencia por zona (pregunta 3)**
- Barras agrupadas: FG% por familia de zona, 2004 vs 2024.
- Puntos por tiro por zona (la métrica que explica el cambio).
- Opcional: burbujas X = % de tiros en la zona, Y = puntos por tiro, una por zona y temporada, con flecha 2004 → 2024.

**Página 4 — Impacto en franquicias y jugadores (pregunta 4)**
- Ranking de franquicias por 3PA por partido en cada temporada (barras horizontales o dumbbell chart).
- Tabla de jugadores con más 3PA por temporada (`st.dataframe`): FGA, 3PA, % de triples, eFG%.
- Filtro por contexto (cuarto, tiempo restante).

"Por partido": ver `referencia.md`, al final de la sección 3.

**Entregable:** cuatro páginas funcionando con filtros.

---

## Paso 7 — Storytelling

**Objetivo:** que portal y presentación cuenten una historia y aporten a la toma de decisiones (lo pide la consigna).

**Hilo narrativo:**
1. **Qué cambió:** los triples pasaron de 18,7% a 39,5% de los tiros; 2,4 veces más triples por partido.
2. **Dónde:** la media distancia se vació (35,6% → 11,2%). Los triples se duplicaron: el frontal (13,5% → 29,2%) es el que más volumen ganó y el de esquina también se duplicó (5,0% → 10,1%). El tiro cerca del aro se mantiene: la Restricted Area incluso baja un poco (31,3% → 29,6%), contra la hipótesis de la pregunta 2, mientras crece la pintura. Imagen: el mapa de diferencia.
3. **Por qué tiene sentido:** puntos por tiro por zona (mid-range ~0,76; triple de esquina ~1,14). La liga optimizó hacia los tiros más rentables; eFG% de 47,1% a 54,7%.
4. **Quiénes lo lideraron:** franquicias y jugadores con mayor cambio (página 4).
5. **Para la toma de decisiones:** qué le diría esto a un cuerpo técnico: priorizar aro y triple (sobre todo el de esquina, el más rentable); valorar a los tiradores; usar el mid-range como recurso y no como base del ataque.

**Tareas:**
- Texto de 2–3 líneas arriba de cada página explicando qué mirar.
- Anotaciones en los gráficos clave (`fig.add_annotation`), p. ej. "la media distancia casi desaparece" en el mapa de diferencia.
- Colores fijos para 2004 y 2024 en todo el portal.
- Página o sección "Notas metodológicas" con las decisiones de `referencia.md` sección 2 (temporadas, franquicias, ACTION_TYPE, duplicados, SHOT_TYPE vs BASIC_ZONE, orientación del eje X).

---

## Después (pasos 8–10, resumen)

- **8. Deploy y video:** agregar `db/nba.duckdb` a `main` con `git add -f` (verificar que pese menos de 100 MB), deploy en share.streamlit.io (`app/streamlit_app.py`), probar desde otro dispositivo, grabar video de 3–5 min. La app se "duerme": abrirla antes de presentar.
- **9. Presentación (20–25 min):** problema y preguntas → datos → desafíos de integración → arquitectura y stack → modelo estrella → demo → hallazgos → limitaciones y extensiones. Robertino presenta datos, integración, arquitectura y modelo; Alejo, demo y hallazgos. Subir a Moodle.
- **10. Extensiones:** eFG% (ya en el alcance), clutch (filtrar `quarter >= 4` y `time_bucket = 'Últimos 24 s'` en el portal, excluir Backcourt, mostrar tamaño de muestra: ~2.567 tiros en 2004 y ~1.964 en 2024), posición (usar POSITION_GROUP). Cómo agregar cada una al modelo: `decisiones.md` §5.
