# Material de referencia

Números esperados, inconsistencias de los datos, DDL del modelo, reglas de familias, medidas de la cancha y diccionario de columnas.

---

## 1. Números esperados (test del ETL)

Calculados directamente sobre los CSV. Si el modelo dimensional da otra cosa, el ETL tiene un error.

| Métrica (toda la liga) | 2003-04 | 2023-24 | Cambio |
|---|---|---|---|
| Tiros totales (FGA) | 189.803 | 218.701 | +15% |
| Partidos (GAME_ID distintos) | 1.189 | 1.230 | 29 vs 30 equipos |
| FGA por equipo y partido | 79,8 | 88,9 | +9,1 |
| 3PA por equipo y partido | 14,9 | 35,1 | ×2,4 |
| % de tiros que son triples | 18,7% | 39,5% | +20,8 pp |
| % de tiros Mid-Range | 35,6% | 11,2% | −24,4 pp |
| % de tiros en Restricted Area | 31,3% | 29,6% | −1,7 pp |
| FG% | 43,9% | 47,4% | +3,5 pp |
| 3P% | 34,7% | 36,6% | +1,9 pp |
| eFG% | 47,1% | 54,7% | +7,6 pp |
| Puntos por tiro | 0,94 | 1,09 | +0,15 |

Por zona (BASIC_ZONE):

| Zona | % tiros 2004 | % tiros 2024 | FG% 2004 | FG% 2024 |
|---|---|---|---|---|
| Restricted Area | 31,3% | 29,6% | 58,2% | 66,3% |
| In The Paint (Non-RA) | 14,4% | 19,7% | 38,6% | 44,1% |
| Mid-Range | 35,6% | 11,2% | 38,2% | 41,9% |
| Left Corner 3 | 2,7% | 5,3% | 37,9% | 38,6% |
| Right Corner 3 | 2,4% | 4,9% | 37,6% | 39,4% |
| Above the Break 3 | 13,5% | 29,2% | 34,0% | 36,0% |
| Backcourt | 0,2% | 0,2% | 2,4% | 1,8% |

Agrupado: triples de esquina 5,0% → 10,1%; RA + pintura 45,7% → 49,3%.

Lectura central: un mid-range al 38% vale ~0,76 puntos por tiro; un triple de esquina al 38% vale ~1,14. Con el mismo acierto, el triple rinde un 50% más.

Solo temporada regular: 1.189 = 29·82/2 y 1.230 = 30·82/2 partidos.

---

## 2. Inconsistencias de los datos y qué se hace

| # | Hallazgo | Decisión |
|---|---|---|
| 1 | Misma franquicia con nombres distintos: New Jersey Nets → Brooklyn Nets, New Orleans Hornets → Pelicans, Seattle SuperSonics → OKC Thunder, "Los Angeles Clippers" → "LA Clippers". | **TEAM_ID** identifica la franquicia (es el mismo en ambas temporadas). Se guarda el nombre de la temporada y un `franchise_name` actual para mostrar. |
| 2 | Charlotte Hornets (TEAM_ID 1610612766) solo existe en 2024 (29 equipos en 2003-04). | Se muestra sin dato para 2004 y se aclara. No es error. |
| 3 | Abreviaturas cambiadas en HOME_TEAM/AWAY_TEAM: NJN→BKN, NOH→NOP, SEA→OKC; CHA solo en 2024. | Mapeo (temporada, abreviatura) → TEAM_ID. Verificado: 59 pares (temporada, abreviatura) ↔ 59 pares (TEAM_ID, temporada), 1 a 1. |
| 4 | ACTION_TYPE cambió de vocabulario: 29 valores en 2004, 48 en 2024, solo 19 en común. Las mayúsculas son irregulares ("Step Back Jump shot" vs "Running Pull-Up Jump Shot"), pero no hay descripciones que difieran solo en mayúsculas (verificado en el EDA). | No se compara ACTION_TYPE crudo. Se agrupa en familias (sección 4). Es un cambio de taxonomía de la NBA, no solo de juego. |
| 5 | POSITION y POSITION_GROUP faltantes en 1.264 tiros de 2024 (9 jugadores, p. ej. GG Jackson, AJ Green). 2004 completa. **En el CSV no están vacías: tienen el texto `NA`.** pandas lo toma como nulo; DuckDB lo lee como el texto "NA". | `'Desconocida'`. En el ETL: `COALESCE(NULLIF(POSITION, 'NA'), 'Desconocida')` (o `nullstr='NA'` al leer). Impacto: 0,6% de 2024. |
| 6 | Posiciones combinadas ("SF-SG", "PG-SG", "C-PF"). | Para análisis por posición se usa POSITION_GROUP (G/F/C). |
| 7 | 15 filas duplicadas exactas en 2004 y 14 en 2024 (todas palmeos o bandejas del mismo jugador, en el mismo segundo, bajo el aro). | **No se borran**: son intentos reales. Se documenta. |
| 8 | SHOT_TYPE y BASIC_ZONE contradictorios en 70 filas de 2004 y 21 de 2024 (p. ej. "Mid-Range" marcado como triple). La mayoría están al borde de la línea de 3, pero hay casos imposibles: 2 triples en (0; 5,25), la posición exacta del aro (probable valor por defecto de ubicación no cargada); 1 triple en la pintura; una volcada a 24 pies; 2 tiros desde campo propio marcados como dobles. | **SHOT_TYPE manda para los puntos**; BASIC_ZONE para el análisis espacial. |
| 9 | GAME_DATE es texto MM-DD-AAAA; cada temporada cruza dos años. `read_csv_auto` lo convierte solo a DATE. | Se lee como VARCHAR y se parsea explícito con `strptime(..., '%m-%d-%Y')`. La temporada sale de SEASON_1/SEASON_2, no del año de la fecha. |
| 10 | QUARTER va de 1 a 7 (5–7 = OT1–OT3). Cuartos de 12 min, alargues de 5. | `period_label`: "1Q"…"4Q", "OT". `secs_left = MINS_LEFT*60 + SECS_LEFT`. |
| 11 | El README del dataset dice que LOC_X/LOC_Y van de 0 a 50: es falso. Están en **pies**: LOC_X ∈ [−25, 25], LOC_Y ∈ [0, ~90] desde la línea de fondo. Aro en (0; 5,25). Mismo sistema en ambas temporadas (distancia calculada vs SHOT_DISTANCE: correlación 0,9995). | No se reescala. 339 tiros (2004) y 435 (2024) con LOC_Y > 47 se filtran en el shot chart. |
| 12 | "Left Corner 3" tiene LOC_X ≈ +23 y "Right Corner 3" ≈ −23 (izquierda desde el tirador). | Eje X sin invertir; el portal muestra familias de zona (sin izquierda/derecha) y se aclara en las notas metodológicas. |
| 13 | 67 jugadores en 2004 y 75 en 2024 tiraron para más de un equipo. | El equipo va en la tabla de hechos (`team_key`), no en `dim_player`. |
| 14 | LeBron James es el único jugador en ambas temporadas, con posición distinta (SG en 2004, PF en 2024). Dentro de una temporada nadie cambia de posición. | `dim_player` tiene una fila por (jugador, temporada). |
| 15 | 5 tiros justo pasando la mitad de cancha (LOC_Y 47,05–47,15) tienen BASIC_ZONE = "Above the Break 3" pero ZONE_RANGE = "Back Court Shot": las columnas de zona se contradicen en el límite. | Se dejan como están (5 tiros; quedan fuera del shot chart por LOC_Y > 47). |
| 16 | 4 tiros de 2004 con el reloj en 12:00 (QUARTER 3 o 4), antes de que corra el tiempo. Probable redondeo de un tiro en el primer segundo. | Se dejan; caen en el `time_bucket` "Resto". |

---

## 3. DDL del modelo (versión actual)

Incluye las decisiones tomadas el 1/12. El contrato definitivo va en `docs/modelo.md` (Paso 3).

```sql
CREATE TABLE dim_season (
  season_key     INTEGER PRIMARY KEY,
  season_year    INTEGER,      -- SEASON_1: 2004, 2024
  season_label   VARCHAR       -- SEASON_2: '2003-04', '2023-24'
);

CREATE TABLE dim_team (
  team_key       INTEGER PRIMARY KEY,
  team_id        BIGINT,       -- TEAM_ID (identifica la franquicia)
  season_key     INTEGER,      -- nombre y abreviatura cambian por temporada
  team_name      VARCHAR,      -- nombre de esa temporada
  team_abbr      VARCHAR,      -- NJN, BKN, ...
  franchise_name VARCHAR       -- nombre actual para mostrar (Brooklyn Nets)
);  -- clave natural (team_id, season_key): 29 + 30 = 59 filas

CREATE TABLE dim_player (
  player_key     INTEGER PRIMARY KEY,
  player_id      BIGINT,
  season_key     INTEGER,      -- una fila por (jugador, temporada)
  player_name    VARCHAR,
  position       VARCHAR,      -- 'Desconocida' si es nulo
  position_group VARCHAR       -- G / F / C / 'Desconocida'
);  -- clave natural (player_id, season_key)

CREATE TABLE dim_game (
  game_key       INTEGER PRIMARY KEY,
  game_id        BIGINT,
  game_date      DATE,
  month_num      INTEGER,      -- orden dentro de la temporada: Oct = 1 ... Abr = 7
  month_label    VARCHAR,      -- 'Oct', 'Nov', ...
  home_team_key  INTEGER,      -- FK a dim_team (role-playing: local)
  away_team_key  INTEGER,      -- FK a dim_team (role-playing: visitante)
  season_key     INTEGER
);

CREATE TABLE dim_zone (
  zone_key       INTEGER PRIMARY KEY,
  basic_zone     VARCHAR,
  zone_family    VARCHAR,      -- Aro / Pintura / Media distancia /
                               -- Triple de esquina / Triple frontal / Campo propio
  zone_name      VARCHAR,
  zone_abb       VARCHAR,
  zone_range     VARCHAR
);  -- clave natural (basic_zone, zone_name, zone_range): 20 filas. Sin SHOT_TYPE.

CREATE TABLE dim_action (
  action_key     INTEGER PRIMARY KEY,
  action_type    VARCHAR,      -- normalizado (Title Case)
  action_family  VARCHAR       -- ver sección 4
);

CREATE TABLE dim_context (
  context_key    INTEGER PRIMARY KEY,
  quarter        INTEGER,      -- 1..7
  period_label   VARCHAR,      -- '1Q'..'4Q', 'OT'
  time_bucket    VARCHAR,      -- 'Últimos 24 s', 'Último minuto', 'Últimos 5 min', 'Resto'
  is_clutch      BOOLEAN       -- quarter >= 4 AND secs_left <= 24
);

CREATE TABLE fact_shot (
  shot_id        BIGINT PRIMARY KEY,  -- ROW_NUMBER() con ORDER BY fijo (ver decisiones.md)
  season_key     INTEGER,
  team_key       INTEGER,
  player_key     INTEGER,
  game_key       INTEGER,
  zone_key       INTEGER,
  action_key     INTEGER,
  context_key    INTEGER,
  shot_attempt   INTEGER,      -- siempre 1
  shot_made      INTEGER,      -- 0/1
  is_three       INTEGER,      -- 0/1 según SHOT_TYPE (fuente de verdad del valor del tiro)
  points         INTEGER,      -- 0, 2 o 3
  shot_distance  INTEGER,
  loc_x          DOUBLE,
  loc_y          DOUBLE,
  secs_left      INTEGER       -- segundos restantes en el período
);
```

Vista base para el portal y cálculo correcto de KPIs:

```sql
CREATE VIEW vw_shots_enriched AS
SELECT f.*, s.season_label, s.season_year,
       t.team_id, t.franchise_name, t.team_name,
       p.player_id, p.player_name, p.position, p.position_group,
       z.basic_zone, z.zone_family,
       a.action_family, c.quarter, c.period_label, c.time_bucket, c.is_clutch,
       g.game_id, g.game_date
FROM fact_shot f
JOIN dim_season  s ON f.season_key  = s.season_key
JOIN dim_team    t ON f.team_key    = t.team_key
JOIN dim_player  p ON f.player_key  = p.player_key
JOIN dim_game    g ON f.game_key    = g.game_key
JOIN dim_zone    z ON f.zone_key    = z.zone_key
JOIN dim_action  a ON f.action_key  = a.action_key
JOIN dim_context c ON f.context_key = c.context_key;

-- KPIs por temporada (porcentajes siempre como cociente de sumas)
SELECT season_label,
       SUM(shot_attempt)                                   AS fga,
       SUM(is_three) * 1.0 / SUM(shot_attempt)             AS pct_triples,
       SUM(shot_made) * 1.0 / SUM(shot_attempt)            AS fg_pct,
       (SUM(shot_made) + 0.5 * SUM(shot_made * is_three))
         / SUM(shot_attempt)                               AS efg_pct,
       SUM(points) * 1.0 / SUM(shot_attempt)               AS pts_por_tiro,
       SUM(is_three) * 1.0 / (2 * COUNT(DISTINCT game_id)) AS tpa_por_equipo_partido
FROM vw_shots_enriched
GROUP BY season_label;
```

Uniones con `ON` explícito (no `USING`) porque `dim_team`, `dim_player` y `dim_game` también tienen `season_key`.

"Por partido" correctamente: para un equipo, dividir por `COUNT(DISTINCT game_key)` de ese equipo; para un jugador, por los partidos en que tiró al menos una vez; a nivel liga, por `2 * COUNT(DISTINCT game_id)`.

---

## 4. Familias de ACTION_TYPE

Reglas en orden sobre el texto en minúsculas (la primera que coincide gana). Cubren los 58 valores distintos de ambas temporadas.

| Orden | Si el texto contiene… | Familia |
|---|---|---|
| 1 | "tip", "putback", "follow up" | Palmeo / rebote |
| 2 | "dunk" | Volcada |
| 3 | "hook" | Gancho |
| 4 | "floating" | Flotadora |
| 5 | "layup", "finger roll" | Bandeja |
| 6 | cualquier otro ("jump", "fadeaway", "bank shot", "turnaround", "step back", "pullup") | Tiro en suspensión |

Limitación: "Flotadora" y "Palmeo / rebote" no son del todo comparables entre temporadas (en 2004 las flotadoras probablemente se registraban como "Jump Shot").

## 5. Familias de zona

| BASIC_ZONE | zone_family |
|---|---|
| Restricted Area | Aro |
| In The Paint (Non-RA) | Pintura |
| Mid-Range | Media distancia |
| Left Corner 3, Right Corner 3 | Triple de esquina |
| Above the Break 3 | Triple frontal |
| Backcourt | Campo propio |

---

## 6. Medidas de la cancha (Plotly)

Pies; origen en el centro de la línea de fondo. Verificado contra los datos (triples de esquina en |LOC_X| ≈ 23, tiros a 0 pies en (0; 5,25)).

| Elemento | Forma y coordenadas |
|---|---|
| Contorno de media cancha | Rectángulo (−25; 0) a (25; 47) |
| Aro | Círculo radio 0,75 en (0; 5,25) |
| Tablero | Línea (−3; 4) a (3; 4) |
| Pintura | Rectángulo (−8; 0) a (8; 19) |
| Círculo de tiro libre | Radio 6 en (0; 19) |
| Restricted Area | Semicírculo radio 4 en (0; 5,25), hacia la cancha |
| Línea de 3 — esquinas | x = ±22, de y = 0 a y ≈ 14 |
| Línea de 3 — arco | Radio 23,75 centrado en el aro, une las rectas de esquina |
| Mitad de cancha | y = 47 (círculo central radio 6 en (0; 47)) |

Arcos: path SVG o puntos con numpy (`x = r·cos θ`, `y = 5,25 + r·sin θ`) como traza de línea. Aspecto fijo: `fig.update_yaxes(scaleanchor="x", scaleratio=1)`.

---

## 7. Diccionario de columnas del CSV

| Columna | Significado | Destino |
|---|---|---|
| SEASON_1 | Año de fin de temporada (2004, 2024) | dim_season |
| SEASON_2 | Temporada formato NBA ('2003-04') | dim_season |
| TEAM_ID | Id de franquicia (estable entre mudanzas) | dim_team (natural, con temporada) |
| TEAM_NAME | Nombre del equipo esa temporada | dim_team |
| PLAYER_ID / PLAYER_NAME | Id estable y nombre del jugador | dim_player (natural, con temporada) |
| POSITION_GROUP | G / F / C (nulo en 1.264 tiros de 2024) | dim_player |
| POSITION | PG, SG, SF, PF, C o combinadas | dim_player |
| GAME_DATE | Fecha, texto MM-DD-AAAA | dim_game |
| GAME_ID | Id de partido (prefijo 203… = 2003-04, 223… = 2023-24) | dim_game (natural) |
| HOME_TEAM / AWAY_TEAM | Abreviaturas local/visitante | dim_game (vía mapeo a TEAM_ID) |
| EVENT_TYPE | "Made Shot"/"Missed Shot" (redundante con SHOT_MADE) | Se descarta |
| SHOT_MADE | Booleano | fact_shot.shot_made |
| ACTION_TYPE | Mecánica del tiro (vocabulario cambió) | dim_action (+ familia) |
| SHOT_TYPE | '2PT Field Goal' / '3PT Field Goal' | fact_shot.is_three |
| BASIC_ZONE | Zona de la cancha | dim_zone (+ familia) |
| ZONE_NAME / ZONE_ABB | Sector lateral (L, LC, C, RC, R, BC) | dim_zone |
| ZONE_RANGE | 'Less Than 8 ft.', '8-16 ft.', '16-24 ft.', '24+ ft.', 'Back Court Shot' | dim_zone |
| LOC_X | Pies, −25 a 25; positivo = izquierda del tirador | fact_shot (degenerado) |
| LOC_Y | Pies desde la línea de fondo, 0 a ~90; aro en 5,25 | fact_shot (degenerado) |
| SHOT_DISTANCE | Pies al centro del aro (entero) | fact_shot (degenerado) |
| QUARTER | 1–4 cuartos (12 min), 5–7 OT (5 min) | dim_context |
| MINS_LEFT / SECS_LEFT | Tiempo restante del período | dim_context / fact_shot.secs_left |
