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

**Objetivo:** construir la visualización espacial y conectarla al modelo dimensional, sin depender de los CSV crudos desde el portal.

**Tareas:**
1. `app/court.py`: `draw_court(fig)` agrega la cancha con `fig.add_shape(...)`, en pies (`referencia.md` sección 6).
2. Shot charts sobre LOC_X/LOC_Y desde `vw_shots_enriched`, bins de 2 pies y porcentajes normalizados por todos los intentos filtrados de cada temporada.
3. Mapa de diferencia: misma grilla para ambas temporadas, 2024 − 2004, escala divergente centrada en 0.
4. Cuatro páginas en `app/pages/`, una por pregunta de investigación.
5. Filtros de franquicia, jugador, período y momento del período; las tasas usan el mismo filtro en numerador y denominador.
6. `app/data_access.py` consulta DuckDB en modo lectura y cachea resultados con `@st.cache_data`.
7. Colores consistentes para 2004 y 2024 en las comparaciones.

**Entregable:** portal ejecutable con `streamlit run app/streamlit_app.py`, sus cuatro páginas y datos leídos desde DuckDB.
**Terminado cuando:** las páginas comparan los datos del ETL y responden las cuatro preguntas con filtros.

---

## Paso 5 — MVP de punta a punta (juntos, hito)

**Objetivo:** que el camino completo funcione al menos una vez: base → vista SQL → consulta del portal → gráfico → filtro.

**Tareas:**
1. Correr `python etl/run_all.py` para generar la base local (no está en git).
2. Leer `vw_shots_enriched` desde `app/data_access.py`.
3. Mostrar KPIs y comparaciones por temporada con filtros.
4. Contrastar las cifras de liga con `referencia.md` sección 1.
5. Integrar `app` en `main` cuando Robertino lo indique (pendiente).

**Terminado cuando:** cambiar los filtros cambia las consultas y los totales de liga coinciden con la referencia.
**Riesgo principal del proyecto:** que ETL y portal se junten recién al final. Este paso está para evitarlo.

---

## Paso 6 — Completar el portal

Una página por pregunta de investigación, todas leyendo de la base.

**Página 1 — Distribución de tiros (pregunta 1)**
- KPIs con `st.metric` (valor 2024 + delta vs 2004): % de triples, FG%, eFG%, puntos por tiro, FGA y 3PA por equipo y partido.
- Barras apiladas al 100%: tiros de 2 vs de 3 por temporada.
- Barras apiladas al 100% por familia de zona.

**Página 2 — Desplazamiento espacial (pregunta 2)**
- Mapa sectorial y mapa de diferencia basados en `zone_sector` y `zone_sector_order` de `vw_shots_enriched`.
- Las participaciones se calculan sobre el total de la temporada con los mismos filtros y se ordenan con el orden del ETL.
- Los sectores 13 (triple sin identificar) y 14 (Backcourt) se muestran fuera del esquema de cancha.
- Indicadores de media distancia, Restricted Area y triple frontal; se ve que la media distancia cae y la Restricted Area no aumenta.
- Heatmaps por coordenadas desde la base, disponibles como detalle expandible.

**Página 3 — Eficiencia por zona (pregunta 3)**
- Barras agrupadas: FG% por familia de zona, 2004 vs 2024.
- Puntos por tiro por familia de zona (la métrica que explica el cambio).

**Página 4 — Impacto en franquicias y jugadores (pregunta 4)**
- Ranking de franquicias por 3PA por partido en cada temporada (barras horizontales o dumbbell chart).
- Tabla de jugadores con más 3PA por temporada (`st.dataframe`): FGA, 3PA, % de triples, eFG%.
- Filtro por contexto (cuarto, tiempo restante).

"Por partido": ver `referencia.md`, al final de la sección 3.

**Entregable:** cuatro páginas funcionando con filtros.

---

## Paso 7 — Storytelling — HECHO 7/12, ver `app.md` (guion)

**Objetivo:** que portal y presentación cuenten una historia y aporten a la toma de decisiones (lo pide la consigna).

**Hilo narrativo:**
1. **Qué cambió:** los triples pasaron de 18,7% a 39,5% de los tiros; 2,4 veces más triples por partido.
2. **Dónde:** la media distancia se vació (35,6% → 11,2%). Los triples se duplicaron: el frontal (13,5% → 29,2%) es el que más volumen ganó y el de esquina también se duplicó (5,0% → 10,1%). Cerca del aro, la Restricted Area pasa de 31,3% a 29,6% y crece la pintura. Imagen: el mapa de diferencia.
3. **Por qué tiene sentido:** puntos por tiro por zona (mid-range ~0,76; triple de esquina ~1,14). La liga optimizó hacia los tiros más rentables; eFG% de 47,1% a 54,7%.
4. **Quiénes lo lideraron:** franquicias y jugadores con mayor cambio (página 4).
5. **Para la toma de decisiones:** qué le diría esto a un cuerpo técnico: priorizar aro y triple (sobre todo el de esquina, el más rentable); valorar a los tiradores; usar el mid-range como recurso y no como base del ataque.

**Tareas:**
- Texto de 2–3 líneas arriba de cada página explicando qué mirar.
- Anotaciones en los gráficos clave (`fig.add_annotation`), p. ej. "la media distancia casi desaparece" en el mapa de diferencia.
- Colores fijos para 2004 y 2024 en todo el portal.

**Hecho (7/12):** portada con cifras y recorrido; mensaje + "qué mirar" en cada página; sin anotaciones en los gráficos (se probaron y se descartaron); página `5_Conclusiones.py` con recomendaciones y límites; colores en `app/story.py`. Corrección al punto 5 del hilo: el tiro más rentable es el aro (1,33 pts/tiro en 2024); el triple de esquina (1,17) es el triple más rentable.
---

## Después (pasos 8–10, resumen)

- **8. Deploy y video:** agregar `db/nba.duckdb` a `main` con `git add -f` (verificar que pese menos de 100 MB), deploy en share.streamlit.io (`app/streamlit_app.py`), probar desde otro dispositivo, grabar video de 3–5 min. La app se "duerme": abrirla antes de presentar.
- **9. Presentación (20–25 min) — HECHA 7/12:** 19 diapositivas con notas del orador (artifact de Claude, exportable a .pptx/PDF); fuente en `presentacion/project/`, capturas de la app en `docs/img/app/`. Deploy y video (paso 8) quedan fuera por decisión del equipo. Estructura: problema y preguntas → datos → desafíos de integración → arquitectura y stack → modelo estrella → demo → hallazgos → limitaciones y extensiones. Robertino presenta datos, integración, arquitectura y modelo; Alejo, demo y hallazgos. Subir a Moodle.
- **10. Extensiones:** eFG% (ya en el alcance), clutch (filtrar `quarter >= 4` y `time_bucket = 'Últimos 24 s'` en el portal, excluir Backcourt, mostrar tamaño de muestra: ~2.567 tiros en 2004 y ~1.964 en 2024), posición (usar POSITION_GROUP). Cómo agregar cada una al modelo: `decisiones.md` §5.
