# Modelo dimensional — contrato entre ETL y portal

Este documento es el **contrato**: nombres exactos de tablas, columnas y vistas que el ETL produce en `db/nba.duckdb` y que el portal consume. Si algo cambia acá, se avisa al otro.

- DDL ejecutable: [`etl/sql/schema.sql`](../etl/sql/schema.sql) (tablas, PK, FK, UNIQUE).
- Vistas: [`etl/sql/views.sql`](../etl/sql/views.sql).
- Diagrama: [`img/modelo.png`](img/modelo.png), generado en dbdiagram.io desde [`modelo.dbml`](modelo.dbml).

![Modelo estrella](img/modelo.png)
- Prototipo validado el 2/12 contra los CSV: las cardinalidades de abajo y los KPIs de `referencia.md` §1 (liga, por zona y por familia) dan exacto.

**Criterio de diseño:** el modelo solo tiene lo que responde las 4 preguntas de investigación o da un dato para el storytelling. Lo que se sacó (tipo de acción, posición, partido como dimensión, detalle de zona, clutch), para qué servía y cómo volver a agregarlo está en `decisiones.md` §5.

Los conceptos en *cursiva* están en el [glosario](#glosario) al final.

---

## 1. Esquema

```mermaid
erDiagram
    fact_shot }o--|| dim_season  : season_key
    fact_shot }o--|| dim_team    : team_key
    fact_shot }o--|| dim_player  : player_key
    fact_shot }o--|| dim_zone    : zone_key
    fact_shot }o--|| dim_context : context_key
    dim_team  }o--|| dim_season  : season_key
```

*Esquema estrella*: una *tabla de hechos* (`fact_shot`) y 5 *dimensiones*.

| Dimensión | Responde a | Filas |
|---|---|---|
| `dim_season` | Todas: la comparación es 2004 vs 2024 | 2 |
| `dim_team` | Pregunta 4 y filtro "franquicia" | 59 |
| `dim_player` | Pregunta 4 y filtro "jugador" | 1.007 |
| `dim_zone` | Preguntas 2 y 3 (zona oficial y sector de la página 2) | 16 |
| `dim_context` | Filtro "contexto de juego" del alcance mínimo | 25 |

**Por qué estrella y no copo de nieve:** con una unión por dimensión las consultas del portal son simples y rápidas, y el modelo se explica en una diapositiva. Normalizar (p. ej. sacar `zone_family` a otra tabla) ahorraría bytes irrelevantes y sumaría uniones.

**Por qué `season_key` está en la tabla de hechos aunque se pueda deducir del equipo:** la temporada es el filtro y el eje principal de todo el portal; tenerla directo en el hecho evita pasar por `dim_team` en cada consulta. Es redundancia controlada: `05_checks.py` verifica que coincida con la de `dim_team`.

---

## 2. Grano

**Un registro de `fact_shot` = un tiro de campo intentado.** 408.504 filas (189.803 + 218.701).

**Por qué:** es el nivel más fino que trae el CSV. Desde ahí se puede agregar a cualquier nivel (equipo, zona, temporada); al revés no se puede. Además el shot chart necesita las coordenadas de cada tiro. Con este volumen DuckDB agrega todo en milisegundos, así que no hace falta una tabla agregada.

No hay tiros libres: el dataset solo trae tiros de campo.

---

## 3. Tablas

Convenciones: `*_key` = *clave sustituta* (entero generado por el ETL con `ROW_NUMBER()`); `*_id` = identificador de la NBA (*clave natural* o parte de ella). Ninguna columna admite nulos.

**Por qué claves sustitutas en vez de usar los ids de la NBA:** (1) la clave natural del equipo es compuesta (equipo + temporada) y unir por un solo entero es más simple y rápido; (2) independizan el modelo de la fuente (si la NBA cambiara un id, solo cambia el ETL); (3) se usan igual en todas las dimensiones, y los ids originales se conservan para trazabilidad.

**No hay miembro "Desconocido"** (fila con clave 0): verificado que ningún tiro tiene equipo, jugador, zona o contexto nulos.

### 3.1 `fact_shot` — 408.504 filas

| Columna | Tipo | Descripción |
|---|---|---|
| `shot_id` | BIGINT PK | Id del tiro, estable entre corridas (ver abajo) |
| `season_key` | INTEGER FK | → `dim_season` |
| `team_key` | INTEGER FK | → `dim_team`: equipo del tirador en esa temporada |
| `player_key` | INTEGER FK | → `dim_player` |
| `zone_key` | INTEGER FK | → `dim_zone` |
| `context_key` | INTEGER FK | → `dim_context` |
| `game_id` | BIGINT | *Dimensión degenerada*: GAME_ID. Solo para contar partidos |
| `shot_attempt` | INTEGER | *Medida*: siempre 1 (sumarla = FGA) |
| `shot_made` | INTEGER | Medida: 1 si entró, 0 si no (sumarla = FGM) |
| `is_three` | INTEGER | Medida: 1 si es triple según SHOT_TYPE (sumarla = 3PA) |
| `points` | INTEGER | Medida: 0, 2 o 3 |
| `shot_distance` | INTEGER | *Atributo degenerado*: pies al aro (entero, del CSV) |
| `loc_x` | DOUBLE | Atributo degenerado: pies, −25 a 25; positivo = izquierda del tirador |
| `loc_y` | DOUBLE | Atributo degenerado: pies desde la línea de fondo; aro en 5,25 |

- **Por qué medidas 0/1 en vez de booleanos:** son *aditivas*: `SUM(shot_made)` da los aciertos y `SUM(shot_made * is_three)` los triples convertidos, sin `CASE`.
- **Por qué `is_three` sale de SHOT_TYPE y no de la zona:** SHOT_TYPE es el registro oficial del valor del tiro; BASIC_ZONE se deriva de las coordenadas y se contradice con SHOT_TYPE en 91 filas (`referencia.md` #8).
- **Por qué `game_id` en el hecho y no una `dim_game`:** lo único que el portal necesita del partido es contarlos para los promedios "por partido". Fecha, mes y local/visitante no responden ninguna pregunta. Una dimensión con solo el id no aporta nada; el id suelto en el hecho (dimensión degenerada) alcanza.
- **Por qué coordenadas y distancia viven en el hecho:** son propias de cada tiro (casi no se repiten), así que una dimensión tendría tantas filas como el hecho. `loc_x`/`loc_y` alimentan los shot charts (pregunta 2); `shot_distance` da la distancia promedio del tiro (11,6 → 13,5 pies) para el storytelling.
- **`shot_id`:** `ROW_NUMBER() OVER (ORDER BY SEASON_1, GAME_ID, QUARTER, secs_left DESC, PLAYER_ID, LOC_X, LOC_Y, ACTION_TYPE, SHOT_MADE)`, calculado en el ETL con columnas del CSV (`secs_left` y ACTION_TYPE no se guardan en el modelo, solo sirven para el orden). El CSV no trae id de tiro; este orden es cronológico dentro de cada partido y da el mismo id en cada corrida (los únicos empates son los 29 duplicados exactos, que son idénticos).

### 3.2 `dim_season` — 2 filas

| Columna | Tipo | Descripción |
|---|---|---|
| `season_key` | INTEGER PK | 1 = 2003-04, 2 = 2023-24 |
| `season_year` | INTEGER UNIQUE | SEASON_1: 2004, 2024. **Clave natural** |
| `season_label` | VARCHAR | SEASON_2: '2003-04', '2023-24' (para mostrar) |

**Por qué una dimensión para 2 filas:** la temporada es la dimensión central de la comparación y la comparten (*dimensión conformada*) el hecho y `dim_team`. Tenerla en una tabla garantiza la misma etiqueta y el mismo orden en todo el portal.

**Por qué SEASON_1 como clave natural:** identifica la temporada sin ambigüedad. No se usa el año de GAME_DATE porque cada temporada cruza dos años (oct–abr).

### 3.3 `dim_team` — 59 filas (29 + 30)

| Columna | Tipo | Descripción |
|---|---|---|
| `team_key` | INTEGER PK | Clave sustituta |
| `team_id` | BIGINT | TEAM_ID: identifica la **franquicia** (estable entre mudanzas) |
| `season_key` | INTEGER FK | → `dim_season` |
| `team_name` | VARCHAR | Nombre en esa temporada ('New Jersey Nets') |
| `team_abbr` | VARCHAR | Abreviatura en esa temporada ('NJN'): etiqueta corta para gráficos |
| `franchise_name` | VARCHAR | Nombre actual, el de 2024 ('Brooklyn Nets'): **usar este para filtrar y comparar** |

**Clave natural: (`team_id`, `season_key`).**
- **Por qué TEAM_ID y no el nombre:** la NBA mantiene el TEAM_ID cuando la franquicia se muda o se renombra (Nets, Hornets/Pelicans, Sonics/Thunder, Clippers). Mapear nombres a mano sería frágil.
- **Por qué una fila por temporada y no una por franquicia:** el nombre y la abreviatura cambian entre temporadas; así cada tiro muestra el nombre real de su época y `franchise_name` agrupa las dos. Es una *SCD tipo 2* simplificada donde la "versión" es la temporada.
- Charlotte Hornets (1610612766) solo tiene fila en 2024: en 2003-04 no existía (no es un error).
- `team_abbr` no está en la columna del equipo del CSV: se obtiene de HOME_TEAM/AWAY_TEAM (la abreviatura que aparece en todos los partidos del equipo; verificado 1 a 1, 59 pares).

### 3.4 `dim_player` — 1.007 filas

| Columna | Tipo | Descripción |
|---|---|---|
| `player_key` | INTEGER PK | Clave sustituta |
| `player_id` | BIGINT UNIQUE | PLAYER_ID. **Clave natural** |
| `player_name` | VARCHAR | Nombre |

- **Por qué PLAYER_ID solo:** el jugador no tiene ningún atributo que cambie entre temporadas en este modelo (el nombre es único por id, verificado). Una fila por jugador; LeBron James, el único presente en ambas temporadas, tiene un solo `player_key`.
- **Por qué el equipo NO está acá:** 67 jugadores (2004) y 75 (2024) jugaron para más de un equipo en la temporada. El equipo es un dato de cada tiro (`fact_shot.team_key`), no un atributo del jugador.
- Si se agrega la posición (extensión), el grano pasa a (jugador, temporada) porque LeBron cambió de SG a PF: ver `decisiones.md` §5.

### 3.5 `dim_zone` — 16 filas

| Columna | Tipo | Descripción |
|---|---|---|
| `zone_key` | INTEGER PK | Clave sustituta. Sigue el orden de los sectores (del aro hacia afuera, de izquierda a derecha) |
| `basic_zone` | VARCHAR | BASIC_ZONE: zona oficial (7 valores) |
| `zone_name` | VARCHAR | ZONE_NAME: sector lateral del dato ('Left Side', 'Left Side Center', 'Center', 'Right Side Center', 'Right Side', 'Back Court') |
| `zone_family` | VARCHAR | Aro / Pintura / Media distancia / Triple de esquina / Triple frontal / Campo propio |
| `zone_sector` | VARCHAR | Sector de la página 2 (14 valores): 'Aro - zona restringida', 'Aro - pintura sin zona restringida', 'Media distancia - esquina izquierda' … 'Triple - esquina derecha', 'Triple - sector sin identificar', 'Campo propio - Backcourt' |
| `zone_sector_order` | INTEGER | 1–14, para ordenar los sectores en el portal |

**Clave natural: (`basic_zone`, `zone_name`).** Son las 16 combinaciones que existen en los datos.

- **Por qué BASIC_ZONE:** es la zona oficial de la NBA y la que usan las preguntas 2 y 3 (Restricted Area, Mid-Range, Above the Break 3…). Los KPIs por zona (`vw_kpi_zone_season`) se siguen calculando por `basic_zone`.
- **Por qué `zone_name` y `zone_sector` (agregados el 4/12, pendiente P2):** la página 2 compara la distribución en 14 sectores (cinco de media distancia, cinco de triple, el aro y la pintura, más dos categorías aparte). Antes el portal calculaba ese sector desde los CSV crudos; ahora la clasificación vive en el ETL (`02_clean.py`, tabla `ZONE_SECTORS`), validada contra los números que había dado el portal, y la página solo agrupa por `zone_sector`.
  - Las etiquetas son las que definió el portal; izquierda/derecha desde la perspectiva del tirador (`referencia.md` #12).
  - La pintura (`zone_name` Left Side / Center / Right Side) es un solo sector.
  - Los 141 triples con `zone_name = 'Back Court'` (mitad de cancha, `referencia.md` #15) quedan como 'Triple - sector sin identificar': no se les inventa un ángulo. El portal los muestra aparte, fuera del esquema de la cancha, igual que 'Campo propio - Backcourt'.
  - `ZONE_RANGE` sigue fuera: sus etiquetas contradicen BASIC_ZONE en esos mismos 141 tiros.
- **Por qué sin SHOT_TYPE:** la zona es puramente espacial; el valor del tiro sale de `fact_shot.is_three`. Con SHOT_TYPE en la clave aparecerían combinaciones absurdas ("Mid-Range de 3 puntos") por las 91 filas contradictorias.
- **Por qué no depende de la temporada:** la cancha y la clasificación de zonas son las mismas en ambas temporadas.
- **Por qué `zone_family`:** junta las dos esquinas (Left/Right Corner 3) y traduce los nombres; son las 6 categorías con las que se cuenta la historia (ver `referencia.md` §5).

### 3.6 `dim_context` — 25 filas

| Columna | Tipo | Descripción |
|---|---|---|
| `context_key` | INTEGER PK | Clave sustituta |
| `quarter` | INTEGER | QUARTER: 1–4, 5–7 = alargues |
| `period_label` | VARCHAR | '1Q', '2Q', '3Q', '4Q', 'OT' |
| `time_bucket` | VARCHAR | 'Últimos 24 s' (≤ 24), 'Último minuto' (25–60), 'Últimos 5 min' (61–300), 'Resto' (> 300) segundos restantes en el período |
| `time_bucket_order` | INTEGER | 1–4 en ese orden, para ordenar en el portal |

**Clave natural: (`quarter`, `time_bucket`).**
- **Por qué existe:** el enunciado pide filtrar por "contexto de juego" (cuarto / tiempo restante). Juntar los dos atributos en una dimensión chica (*junk dimension*) evita dos claves más en el hecho.
- **Por qué tramos y no el segundo exacto:** como filtro, 720 valores no sirven; cuatro tramos sí.
- **Por qué 25 y no 28 (7 × 4):** los alargues duran 5 minutos (300 s), así que en OT nunca hay tiros en "Resto".
- Sin columna de clutch: queda como extensión (`decisiones.md` §5).

---

## 4. Jerarquías

Una *jerarquía* es una cadena de atributos de lo general a lo particular, por la que el portal puede agrupar o profundizar (*drill-down*).

| Dimensión | Jerarquía (general → particular) | Por qué |
|---|---|---|
| Zona | `zone_family` → `basic_zone` → `zone_sector` → `zone_name` | La familia cuenta la historia de un vistazo (la media distancia se vacía, el triple crece); BASIC_ZONE es la zona oficial con los números de `referencia.md` §1 (separa izquierda y derecha de esquina); el sector reparte media distancia y triples por ángulo (página 2); `zone_name` es el dato crudo, solo distinto del sector en la pintura. Cada nivel cuelga de uno solo del nivel de arriba (validado en `05_checks.py`). |
| Equipo | franquicia (`team_id` / `franchise_name`) → equipo-temporada (`team_key`) | La franquicia une 2004 y 2024 aunque haya cambiado de nombre o ciudad. |
| Contexto | `period_label` → `quarter`; `time_bucket` aparte | 'OT' agrupa los alargues 5–7. El tramo de tiempo es un eje independiente del cuarto, no un nivel debajo. |

`dim_season` y `dim_player` no tienen jerarquía (un solo nivel).

**Jugador y equipo no forman jerarquía:** un jugador puede tener tiros con dos equipos en la misma temporada. Se cruzan a través del hecho, no colgando uno del otro.

---

## 5. Vistas para el portal

Estrategia: **todo lo que se filtra se consulta sobre `vw_shots_enriched`** (DuckDB agrega 408k filas en milisegundos); las vistas de **denominadores** resuelven el "por partido"; las vistas **agregadas sin filtros** sirven para KPIs fijos y para validar el ETL.

### 5.1 `vw_shots_enriched` — un registro por tiro

`shot_id, season_key, season_year, season_label, team_key, team_id, team_name, team_abbr, franchise_name, player_key, player_id, player_name, game_id, zone_key, zone_family, basic_zone, zone_name, zone_sector, zone_sector_order, context_key, quarter, period_label, time_bucket, time_bucket_order, shot_attempt, shot_made, is_three, points, shot_distance, loc_x, loc_y`

**Distribución por sector (página 2):** agrupar por `season_year, zone_sector, zone_sector_order`, sumar `shot_attempt` y dividir por el total de la temporada; ordenar por `zone_sector_order`. Los sectores 13 ('Triple - sector sin identificar') y 14 ('Campo propio - Backcourt') van fuera del esquema de la cancha. Funciona con cualquier filtro (franquicia, jugador, contexto), siempre que el total de la temporada se calcule con el mismo filtro.

### 5.2 `vw_team_games` — grano (equipo-temporada)

`season_key, team_key, team_id, franchise_name, team_name, team_abbr, games`

Partidos jugados por cada equipo (partidos distintos en sus tiros, sin filtros): **82 para los 59**. Es el denominador de "por partido" de equipos.

### 5.3 `vw_player_games` — grano (jugador, temporada, equipo)

`season_key, player_key, team_key, games`

Partidos en que el jugador tiró al menos una vez con ese equipo. Es aditivo entre equipos (nadie tiró para dos equipos en el mismo partido): para el total de un jugador en una temporada, `SUM(games)` agrupando por `player_key, season_key`.

### 5.4 `vw_kpi_league_season` — grano (temporada)

`season_key, season_year, season_label, games, fga, fgm, fg3a, fg3m, pts, fga_per_team_game, fg3a_per_team_game, pct_three, fg_pct, fg3_pct, efg_pct, pts_per_shot, avg_shot_distance`

Son exactamente los números de `referencia.md` §1. Porcentajes como fracción (0,439): el portal los formatea.

### 5.5 `vw_kpi_zone_season` — grano (temporada, `basic_zone`)

`season_key, season_label, zone_family, basic_zone, fga, fgm, pts, pct_of_season_fga, fg_pct, pts_per_shot`

Para ver por `zone_family`: sumar `fga`, `fgm`, `pts` y recalcular los cocientes (`pct_of_season_fga` sí se puede sumar porque comparte denominador).

### 5.6 `vw_kpi_franchise_season` — grano (equipo-temporada)

`season_key, season_label, team_key, team_id, franchise_name, team_name, team_abbr, games, fga, fgm, fg3a, fg3m, pts, fga_per_game, fg3a_per_game, pct_three, fg_pct, efg_pct, pts_per_shot`

### 5.7 Reglas para escribir consultas

1. **Porcentajes siempre como cociente de sumas**: `SUM(shot_made) / SUM(shot_attempt)`. Nunca `AVG` de un porcentaje (pondera igual a un jugador de 10 tiros y a uno de 1.000).
2. **Fórmulas:**
   - FG% = `SUM(shot_made) / SUM(shot_attempt)`
   - 3P% = `SUM(shot_made * is_three) / SUM(is_three)`
   - eFG% = `(SUM(shot_made) + 0.5 * SUM(shot_made * is_three)) / SUM(shot_attempt)`
   - Puntos por tiro = `SUM(points) / SUM(shot_attempt)`
   - % de triples = `SUM(is_three) / SUM(shot_attempt)`
   - % de tiros en una zona = tiros en la zona / tiros totales **de la misma temporada y el mismo filtro**
3. **"Por partido"**: numerador con los filtros aplicados, denominador **sin** filtros de contexto:
   - liga: `2 * COUNT(DISTINCT game_id)` de la temporada (o `vw_kpi_league_season`);
   - equipo: `vw_team_games.games`;
   - jugador: `vw_player_games.games` (sumado entre equipos si no se filtra franquicia).
   Ejemplo: "triples por partido en el 4Q" = triples del 4Q / 82, no / partidos con algún triple en el 4Q.
4. **Comparar franquicias** por `team_id` / `franchise_name`, nunca por `team_name` (cambia entre temporadas).
5. **Shot chart**: filtrar `loc_y <= 47` (media cancha). Quedan afuera 774 tiros desde campo propio.
6. **Comparar distribuciones** (heatmaps, % por zona) normalizando por el total de tiros de cada temporada: 2024 tiene 15% más tiros.

Ejemplo, KPIs por temporada filtrando franquicia y cuarto:

```sql
SELECT e.season_label,
       SUM(e.shot_attempt)                                  AS fga,
       SUM(e.shot_made) * 1.0 / SUM(e.shot_attempt)         AS fg_pct,
       SUM(e.is_three) * 1.0 / MAX(tg.games)                AS fg3a_per_game
FROM vw_shots_enriched e
JOIN vw_team_games tg ON tg.team_key = e.team_key
WHERE e.franchise_name = ? AND e.quarter = ?
GROUP BY e.season_label;
```

---

## 6. Páginas del portal (`app/pages/`)

| Archivo | Pregunta | Vistas principales |
|---|---|---|
| `app/streamlit_app.py` | Inicio: título, contexto y KPIs de liga | `vw_kpi_league_season` |
| `1_Distribucion_de_tiros.py` | 1. Dobles vs triples | `vw_kpi_league_season`, `vw_shots_enriched` |
| `2_Desplazamiento_espacial.py` | 2. Shot charts y mapa de diferencia | `vw_shots_enriched` (`loc_x`, `loc_y`), `vw_kpi_zone_season` |
| `3_Eficiencia_por_zona.py` | 3. FG% y puntos por tiro por zona | `vw_kpi_zone_season`, `vw_shots_enriched` |
| `4_Franquicias_y_jugadores.py` | 4. Volumen por partido de franquicias y jugadores | `vw_kpi_franchise_season`, `vw_shots_enriched` + `vw_team_games` / `vw_player_games` |
| `5_Notas_metodologicas.py` | Decisiones e inconsistencias de los datos | — |

El prefijo numérico fija el orden en el menú de Streamlit. Alejo puede renombrarlas avisando.

---

## 7. Notas para el ETL

- **Orden de carga** (por las FK): `dim_season` → `dim_team` → `dim_player` → `dim_zone` → `dim_context` → `fact_shot` → vistas. Primero `schema.sql`, después la carga de cada tabla, al final `views.sql`.
- **Trampa de nombres (encontrada en el prototipo):** DuckDB no distingue mayúsculas en los nombres de columna. `SELECT *, MINS_LEFT*60 + SECS_LEFT AS secs_left FROM stg_shots` deja **dos** columnas que se llaman igual y `secs_left` termina valiendo `SECS_LEFT` (0–59): `dim_context` queda con 14 filas en vez de 25, sin ningún error. Usar `SELECT * EXCLUDE (SECS_LEFT), ...` o listar las columnas.
- Columnas del CSV que no entran al modelo: ver `referencia.md` §7 (columna "Destino").
- **Cardinalidades esperadas** (para `05_checks.py`): `dim_season` 2, `dim_team` 59, `dim_player` 1.007, `dim_zone` 16 (7 `basic_zone`, 14 `zone_sector`), `dim_context` 25, `fact_shot` 408.504, `vw_team_games` 59 filas con `games` = 82.
- Además: `fact_shot.season_key` igual al `season_key` de su equipo; cada `game_id` con una sola temporada y exactamente 2 equipos.

---

## Glosario

| Concepto | Qué significa (y dónde aparece acá) |
|---|---|
| **Modelo dimensional** | Forma de organizar los datos para análisis (Kimball): hechos que se miden, rodeados de dimensiones que los describen. |
| **Esquema estrella** | Modelo dimensional con una tabla de hechos en el centro y dimensiones unidas directamente a ella, sin tablas intermedias. Este proyecto. |
| **Copo de nieve** | Variante donde las dimensiones se normalizan en sub-tablas (p. ej. zona → familia en otra tabla). Más uniones; no se usa. |
| **Tabla de hechos** | Tabla con los eventos que se miden, una fila por evento. Acá `fact_shot`. |
| **Dimensión** | Tabla con el contexto descriptivo de los hechos (quién, dónde, cuándo). Se usa para filtrar y agrupar. Acá las 5 `dim_*`. |
| **Grano** | Qué representa exactamente una fila de la tabla de hechos. Acá: un tiro de campo intentado. |
| **Medida** | Valor numérico del hecho que se agrega (suma, cociente). Acá `shot_attempt`, `shot_made`, `is_three`, `points`. |
| **Medida aditiva** | Se puede sumar por cualquier dimensión y el resultado tiene sentido (tiros, aciertos, puntos). Los porcentajes **no** son aditivos: se recalculan como cociente de sumas. |
| **Atributo** | Columna descriptiva de una dimensión (`franchise_name`, `zone_family`). |
| **Atributo degenerado** | Dato propio de cada hecho que no justifica una dimensión y vive en la tabla de hechos (`loc_x`, `loc_y`, `shot_distance`). |
| **Dimensión degenerada** | Identificador de una dimensión que no tiene atributos propios y queda solo como columna en el hecho. Acá `game_id`. |
| **Clave natural (NK)** | Identificador que viene de la fuente y distingue una fila de la dimensión en el mundo real (PLAYER_ID; TEAM_ID + temporada). Puede ser compuesta. |
| **Clave sustituta (SK)** | Entero sin significado que genera el ETL como clave primaria de la dimensión (`team_key`). La tabla de hechos guarda estas. |
| **Clave primaria (PK)** | Columna que identifica unívocamente cada fila de una tabla. |
| **Clave foránea (FK)** | Columna que apunta a la PK de otra tabla (`fact_shot.team_key` → `dim_team.team_key`). DuckDB rechaza valores que no existen en la tabla apuntada. |
| **Clave compuesta** | Clave formada por más de una columna, p. ej. (`team_id`, `season_key`). |
| **Cardinalidad** | Cantidad de filas (o de valores distintos) de una tabla o columna. |
| **Jerarquía** | Cadena de atributos de general a particular dentro de una dimensión (familia de zona → zona). |
| **Drill-down / roll-up** | Bajar por una jerarquía al detalle / subir agregando al nivel general. |
| **Dimensión conformada** | Dimensión compartida con el mismo significado por varias tablas (`dim_season`), lo que garantiza comparaciones consistentes. |
| **Dimensión de rol (role-playing)** | Una misma dimensión usada con distintos roles (p. ej. equipo local y visitante). No se usa en el modelo actual (`decisiones.md` §5). |
| **Junk dimension** | Dimensión chica que junta atributos de baja cardinalidad, para no agregar varias claves al hecho. Acá `dim_context` (cuarto + tramo de tiempo). |
| **SCD (Slowly Changing Dimension)** | Dimensión cuyos atributos cambian con el tiempo. **Tipo 2**: se guarda una fila por versión para conservar la historia. Acá la "versión" es la temporada (`dim_team`). |
| **Miembro "Desconocido"** | Fila especial de una dimensión para hechos sin dato. No se usa porque no hay claves faltantes. |
| **Vista** | Consulta guardada con nombre; se lee como una tabla pero se calcula al consultarla. |
| **Denominador "por partido"** | Cantidad de partidos por la que se divide un total para obtener un promedio por partido; se toma sin los filtros de contexto. |
| **Contrato** | Acuerdo de nombres y significados entre quien produce los datos (ETL) y quien los consume (portal). Este documento. |
| **ETL** | Extract, Transform, Load: extraer de los CSV, transformar (limpiar, normalizar) y cargar en el modelo. |
| **DDL** | Data Definition Language: sentencias que definen la estructura (`CREATE TABLE`, `CREATE VIEW`). Acá `etl/sql/schema.sql`. |
| **FGA / FGM** | Field Goal Attempts / Made: tiros de campo intentados / convertidos. |
| **3PA / 3PM** (`fg3a`, `fg3m`) | Triples intentados / convertidos. |
| **FG%** | Porcentaje de acierto de campo: FGM / FGA. |
| **3P%** | Porcentaje de acierto en triples: 3PM / 3PA. |
| **eFG%** | Effective Field Goal %: (FGM + 0,5 × 3PM) / FGA. Corrige el FG% porque un triple vale 1,5 veces un doble. |
| **Puntos por tiro** | Puntos / FGA. Medida directa de eficiencia (sin tiros libres). |
| **Restricted Area (RA)** | Semicírculo de 4 pies bajo el aro. Familia "Aro". |
| **Pintura (Non-RA)** | Rectángulo bajo el aro, fuera de la RA. |
| **Mid-Range** | Media distancia: tiros de 2 fuera de la pintura. |
| **Above the Break 3** | Triple frontal: por encima de la prolongación de las esquinas. |
| **Corner 3** | Triple desde la esquina (la línea está a 22 pies, la más corta). |
| **Backcourt** | Tiro desde el campo propio (más allá de la mitad de cancha). |
| **OT** | Overtime: alargue de 5 minutos (períodos 5 a 7). |
