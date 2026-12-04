# ETL — de los CSV a `db/nba.duckdb`

Cómo funciona el pipeline, qué hace cada paso, qué se decidió y qué se resignó con cada decisión. El contrato del resultado (tablas, columnas, vistas) está en [`modelo.md`](modelo.md); este documento cuenta **cómo se llega a él**.

```
python etl/run_all.py
```

Resultado: `db/nba.duckdb` (16 MB) con 5 dimensiones, `fact_shot` (408.504 filas) y 6 vistas, en menos de medio minuto (entre 8 y 27 s en las pruebas, según la carga de la máquina), con **55 validaciones en verde**. Dos corridas seguidas dan una base idéntica, tabla por tabla (verificado).

---

## 1. Flujo

```mermaid
flowchart LR
    CSV["data/raw/<br/>NBA_2004_Shots.csv<br/>NBA_2024_Shots.csv"]
    subgraph W["data/interim/ (área de staging, Parquet)"]
        STG["stg_shots<br/>CSV tal cual"]
        INT["int_shots<br/>1 fila por tiro, limpia"]
        TEAM["int_team_season<br/>59 equipos-temporada"]
    end
    subgraph M["db/nba.duckdb (lo que lee el portal)"]
        DIM["5 dimensiones"]
        FACT["fact_shot"]
        VW["6 vistas"]
    end
    CSV -->|01_staging| STG
    STG -->|02_clean| INT
    INT -->|02_clean| TEAM
    INT -->|03_dims| DIM
    TEAM -->|03_dims| DIM
    INT -->|04_fact| FACT
    DIM -->|04_fact: lookup de claves| FACT
    FACT -->|04_fact: views.sql| VW
    VW -.->|05_checks| OK["55 validaciones"]
```

| Archivo | Qué hace | Lee | Escribe |
|---|---|---|---|
| `etl/common.py` | Rutas, lectura/escritura de intermedios, conexión, salida por consola | — | — |
| `etl/01_staging.py` | Lee los CSV sin transformar | `data/raw/NBA_*_Shots.csv` | `stg_shots.parquet` |
| `etl/02_clean.py` | Todas las reglas de negocio | `stg_shots` | `int_shots.parquet`, `int_team_season.parquet` |
| `etl/03_dims.py` | Crea el esquema y carga las dimensiones | `int_*` | `dim_*` |
| `etl/04_fact.py` | Carga la tabla de hechos y crea las vistas | `int_shots`, `dim_*` | `fact_shot`, `vw_*` |
| `etl/05_checks.py` | Valida la base; si algo falla, sale con error | todo | — |
| `etl/run_all.py` | Borra la base y los intermedios y corre 01 → 05 | — | — |
| `etl/sql/schema.sql` | DDL del modelo (contrato) | — | — |
| `etl/sql/views.sql` | Vistas del portal (contrato) | — | — |

---

## 2. Decisiones generales

### 2.1 pandas para transformar, DuckDB como destino

Toda la transformación es pandas: leer los CSV, derivar columnas, armar las dimensiones, buscar las claves del hecho y validar. DuckDB se usa solo como **base de destino**: `schema.sql` crea las tablas con sus restricciones, los DataFrames se insertan y `views.sql` crea las vistas.

- **Por qué pandas:** es la herramienta que el equipo maneja con más soltura (es la del EDA), y cada regla se lee como una operación sobre columnas, se puede probar en una celda del notebook y se depura mirando el DataFrame. Con 408k filas entra sobrado en memoria y cada paso tarda 1–2 segundos.
- **Por qué igual hay dos archivos `.sql`:** no son transformación sino **contrato**. `schema.sql` hace que la base rechace datos que violan el modelo (§2.5) y `views.sql` define lo que consume el portal, que lee DuckDB con SQL.
- **Historia:** la primera versión del ETL (4/12) transformaba con SQL dentro de DuckDB. Se migró a pandas porque al equipo le resultaba más pesado de leer y mantener. La base que produce la versión pandas es **idéntica** a la de la versión SQL (comparadas tabla por tabla y vista por vista, incluidos los `shot_id` y los tipos de columna: 0 diferencias).
- **Trade-off:** con pandas los datos pasan por memoria de Python y cada paso guarda sus intermedios en disco (§2.4). Con este volumen no importa (es incluso más rápido: 11 s contra 14 s de la versión SQL), pero con decenas de millones de filas convendría transformar dentro de la base. También hay dos lenguajes en el proyecto: pandas en el ETL, SQL en el contrato y el portal.

### 2.2 Un script por etapa, cada uno en su propio proceso

- **Por qué:** cada etapa se puede correr y probar sola (`python etl/03_dims.py`), que fue la forma de trabajo del plan ("un script por vez, probado antes de pasar al siguiente"). `run_all.py` los lanza como procesos separados: si uno sale con error, el pipeline se corta ahí y no sigue construyendo encima de algo roto.
- **Re-ejecutables:** `03_dims.py` borra el modelo anterior (vistas, hechos y dimensiones, en orden inverso a las FK) antes de crearlo; `04_fact.py` vacía `fact_shot` antes de cargarla. Así se puede corregir un paso y volver a correr solo ese y los siguientes.
- **Trade-off:** los pasos se pasan los datos por disco (Parquet), no en memoria. Correr `04_fact.py` suelto tarda ~12 s en vez de ~2 s, porque vaciar una tabla de 408k filas con clave primaria es más caro que cargarla vacía; es un costo solo del uso suelto, el pipeline completo no lo paga.

### 2.3 Carga completa (full refresh), no incremental

`run_all.py` borra `db/nba.duckdb` y los Parquet de `data/interim/` y reconstruye todo desde los CSV.

- **Por qué:** la fuente son dos temporadas cerradas que no cambian; reconstruir tarda menos de medio minuto. Una carga incremental exigiría detectar qué cambió, decidir cómo actualizar cada dimensión (SCD) y manejar borrados, para un caso que no existe. Además, "borrar y reconstruir" garantiza que la base sea función solo de los CSV y del código: no puede quedar basura de una corrida anterior.
- **Trade-off:** no escalaría a una fuente viva o muy grande. La explicación de por qué no hay SCD y cuándo haría falta está en `decisiones.md` §6.

### 2.4 Área de staging en Parquet (`data/interim/`), separada de la base

Los intermedios (`stg_shots`, `int_shots`, `int_team_season`) se guardan como archivos Parquet en `data/interim/`. `db/nba.duckdb` tiene **solo** el modelo y las vistas.

- **Por qué separados:** es la separación clásica entre área de staging y data warehouse. El portal y el deploy (`nba.duckdb` se sube a `main` para Streamlit Cloud) reciben solo lo que dice el contrato: **16 MB en vez de 30,5 MB** si los intermedios estuvieran adentro (`stg_shots` guarda las 26 columnas crudas). Nadie del portal puede consultar por error una tabla cruda.
- **Por qué Parquet:** cada script es un proceso aparte, así que los DataFrames tienen que pasar por disco. Parquet guarda el tipo de cada columna (un CSV intermedio volvería todo texto y habría que re-tipar en cada paso) y pandas lo lee en milisegundos.
- **Por qué conservarlos:** sirven para depurar (§5) y `05_checks.py` reconcilia el modelo contra `stg_shots`.
- **Trade-off:** una carpeta más que mantener fuera de git (`data/interim/` está en `.gitignore`).

### 2.5 DDL explícito + carga de DataFrames por nombre

`schema.sql` crea las tablas antes de cargarlas; los DataFrames se insertan con `con.append(tabla, df, by_name=True)` (`common.load_table`).

- **Por qué DDL explícito:** la base hace cumplir el contrato: tipos, `NOT NULL`, `PRIMARY KEY`, `UNIQUE` sobre la clave natural y `FOREIGN KEY`. Si un dato viola el modelo, la carga falla en vez de guardar algo inválido. Si en cambio se creara la tabla directo desde el DataFrame (`CREATE TABLE AS SELECT * FROM df`), los tipos los inferiría DuckDB y no habría ninguna restricción.
- **Por qué `by_name=True`:** las columnas del DataFrame se emparejan con las de la tabla por nombre, no por posición. Un DataFrame con las columnas en otro orden se carga bien, y uno al que le falta o le sobra una columna da error.

### 2.6 Fallar fuerte y temprano

Cada paso verifica lo que produjo antes de que lo use el siguiente, y el pipeline se corta con un mensaje claro:

| Dónde | Qué se verifica | Qué evita |
|---|---|---|
| 01 | Están exactamente los dos CSV esperados, con las 26 columnas en orden y el tipo declarado de cada una | Correr con un archivo equivocado, con otra estructura o con un valor que no es del tipo esperado |
| 02 | `int_shots` tiene las mismas filas que `stg_shots` | Perder o duplicar tiros en la limpieza |
| 02 | Cada equipo-temporada tiene una sola abreviatura y un solo nombre; ninguna abreviatura repetida | Que el mapeo de `team_abbr` sea ambiguo |
| 02 | Toda BASIC_ZONE tiene familia | Una zona nueva sin clasificar |
| 03 | `UNIQUE` de la clave natural (DDL) | Dimensiones con filas duplicadas (p. ej. un jugador con dos nombres) |
| 04 | `validate="many_to_one"` en cada `merge` | Que una clave natural repetida en la dimensión duplique tiros |
| 04 | Ninguna clave nula después del lookup (`how="left"`) + `NOT NULL` y `FOREIGN KEY` del DDL | Tiros sin su fila en una dimensión |
| 05 | 55 validaciones (§4) | Cualquier diferencia con los números del EDA |

### 2.7 Determinismo

Las claves sustitutas y `shot_id` se numeran 1..n después de ordenar por un criterio fijo (`sort_values(..., kind="stable")`). Dos corridas dan exactamente la misma base (comparado tabla por tabla: 0 diferencias).

- **Por qué importa:** una consulta guardada, un `shot_id` anotado en el storytelling o un filtro por `team_key` siguen apuntando al mismo dato después de regenerar la base.

### 2.8 Detalles de entorno

- **Rutas relativas al archivo** (`common.py` las calcula desde `__file__`): `python etl/run_all.py` funciona desde cualquier carpeta.
- **Consola en UTF-8:** la consola de Windows usa la página de códigos cp1252, que no puede imprimir algunos caracteres; sin reconfigurarla, un `print` puede cortar el script. `setup_console()` también activa la salida por línea, para que el log de `run_all.py` quede en orden.

---

## 3. Paso por paso

### 3.1 `01_staging.py` — CSV → `stg_shots`

Lee los dos CSV con `pd.read_csv`, sin transformar nada, les agrega una columna `source_file` con el archivo de origen y los une con `pd.concat`.

| Decisión | Por qué |
|---|---|
| Patrón `NBA_*_Shots.csv` (no `*.csv`) y exactamente esos dos archivos | Si alguien deja otro CSV en `data/raw/`, no se mezcla con los datos |
| Encabezado comparado contra la lista de 26 columnas esperadas | Un CSV con otra estructura corta acá, con un mensaje claro |
| `dtype=` con el tipo de **cada** columna, por nombre | Si un valor no se puede convertir (texto en LOC_X, un vacío en un entero), falla acá y no tres pasos después. Los tipos se revisaron en el EDA |
| GAME_DATE como texto | El formato `MM-DD-AAAA` queda bajo control (`referencia.md` #9). Hoy la fecha no entra al modelo; si vuelve (`decisiones.md` §5.3) se parsea con `pd.to_datetime(..., format="%m-%d-%Y")` |
| `keep_default_na=False, na_values=[""]` | pandas por defecto convierte en nulo textos como `"NA"`, `"N/A"` o `"null"`. Staging guarda el dato tal cual: solo una celda vacía es nula. (POSITION trae el texto `"NA"` en 1.264 tiros de 2024, `referencia.md` #5) |
| `source_file` | Trazabilidad: cada fila sabe de qué archivo vino |

**Por qué staging sin transformar:** si una regla de limpieza está mal, se corrige y se re-ejecuta desde 02 sin volver a leer los CSV, y siempre se puede comparar el resultado contra el dato original (es lo que hace la reconciliación de `05_checks.py`).

### 3.2 `02_clean.py` — reglas de negocio

Es el único lugar con reglas de negocio; 03 y 04 solo asignan claves y cargan.

**`int_shots`** — una fila por tiro. Se eligen las columnas del CSV que usa el modelo (diccionario `COLUMNS`), se renombran a minúsculas y se agregan las derivadas:

| Columna | Regla en pandas | Por qué |
|---|---|---|
| `shot_made` | `SHOT_MADE.astype(int)` | Medida aditiva 0/1: la suma da los aciertos (`modelo.md` §3.1) |
| `is_three` | `SHOT_TYPE == '3PT Field Goal'` | SHOT_TYPE es el registro oficial del valor; BASIC_ZONE lo contradice en 91 filas (`referencia.md` #8) |
| `points` | `np.where`: 0 si falló; si no, 3 o 2 según `is_three` | Ídem |
| `zone_family` | `basic_zone.map(ZONE_FAMILY)` (`referencia.md` §5) | Las 6 categorías del storytelling. Una zona que no esté en el diccionario queda nula y el paso falla (no cae en un "Otros" silencioso) |
| `zone_name` | ZONE_NAME tal cual | Sector lateral del dato; junto con BASIC_ZONE forma la clave natural de `dim_zone` |
| `zone_sector` / `zone_sector_order` | `merge` con la tabla `ZONE_SECTORS` por (`basic_zone`, `zone_name`) | Los 14 sectores de la página 2 (ver abajo). Una combinación que no esté en la tabla queda sin sector y el paso falla |
| `period_label` | 1–4 → "1Q"…"4Q"; ≥ 5 → "OT" | Los alargues (5–7) se agrupan |
| `secs_left` | `MINS_LEFT * 60 + SECS_LEFT` | Base de `time_bucket` y del orden de `shot_id`; no va al modelo |
| `time_bucket_order` / `time_bucket` | `pd.cut` con cortes en 24, 60 y 300 s | Tramos del filtro "contexto de juego". `pd.cut` deja los límites escritos en un solo lugar (`TIME_BINS`) |
| `action_type` | ACTION_TYPE tal cual | Solo para desempatar el orden de `shot_id` |

- **Por qué elegir las columnas una por una:** deja escrito qué usa el modelo de las 26 del CSV, y el resto no viaja a los pasos siguientes.
- **Nota sobre la versión SQL:** con DuckDB había una trampa (no distingue mayúsculas, y `secs_left` terminaba pisado por `SECS_LEFT`, `modelo.md` §7). En pandas los nombres sí distinguen mayúsculas, así que no aplica; igual se usan nombres en minúsculas para el modelo y en mayúsculas solo para el CSV crudo.
- **Qué no se limpia, a propósito:** los 29 duplicados exactos (son intentos reales, `referencia.md` #7), las 91 contradicciones SHOT_TYPE/BASIC_ZONE (#8: cada columna manda en lo suyo), los 141 tiros con zonas contradictorias en la mitad de cancha (#15), los 4 tiros con el reloj en 12:00 (#16). No hay nulos en las columnas del modelo.

**Sector de la página 2 (`ZONE_SECTORS`)** — agregado el 4/12 (pendiente P2 de `decisiones.md`). Es una tabla escrita en el código: cada uno de los 14 sectores con las combinaciones (BASIC_ZONE, ZONE_NAME) que le corresponden (16 en total):

| `zone_sector_order` | `zone_sector` | Combinaciones (BASIC_ZONE, ZONE_NAME) |
|---|---|---|
| 1 | Aro - zona restringida | (Restricted Area, Center) |
| 2 | Aro - pintura sin zona restringida | (In The Paint (Non-RA), Left Side / Center / Right Side) |
| 3–7 | Media distancia - esquina izquierda / ala izquierda / centro / ala derecha / esquina derecha | (Mid-Range, Left Side / Left Side Center / Center / Right Side Center / Right Side) |
| 8 | Triple - esquina izquierda | (Left Corner 3, Left Side) |
| 9–11 | Triple - ala izquierda / frontal / ala derecha | (Above the Break 3, Left Side Center / Center / Right Side Center) |
| 12 | Triple - esquina derecha | (Right Corner 3, Right Side) |
| 13 | Triple - sector sin identificar | (Above the Break 3, Back Court) |
| 14 | Campo propio - Backcourt | (Backcourt, Back Court) |

- **Por qué en el ETL y no en el portal:** antes el portal hacía esta clasificación sobre los CSV crudos. Con la tabla en el ETL hay una sola definición, validada (`05_checks.py` compara contra los números que había dado el portal), y la página solo agrupa por `zone_sector`.
- **Por qué una tabla escrita y no derivar el sector de las coordenadas:** BASIC_ZONE y ZONE_NAME son la clasificación oficial de la NBA; recalcular ángulos con LOC_X/LOC_Y daría bordes distintos a los oficiales. La tabla tiene 16 filas y se lee de un vistazo.
- **Decisiones acordadas con el portal:** las etiquetas son las de `app/zone_charts.py` (izquierda/derecha desde el tirador); la pintura es un solo sector; los 141 triples "Back Court" (mitad de cancha, `referencia.md` #15) quedan aparte, sin inventarles un ángulo.
- **Por qué el `merge` va al final de `build_int_shots`:** `merge` renumera el índice del DataFrame, y las columnas que se calculan antes se alinean por índice con `stg`. Haciéndolo al final, ese riesgo no existe.

**`int_team_season`** — una fila por (temporada, equipo), 59 filas:

- **`team_abbr`:** el CSV no trae la abreviatura del equipo del tirador, solo HOME_TEAM y AWAY_TEAM de cada partido. La del equipo es **la única que aparece en todos sus partidos** (la del rival cambia de partido en partido). En pandas: partidos únicos por equipo → `melt` de HOME_TEAM/AWAY_TEAM en una sola columna de candidatas → contar en cuántos partidos aparece cada una → quedarse con la que aparece en todos. Se verifica que haya exactamente una por equipo y que ninguna se repita en la temporada.
  - *Alternativa descartada:* un diccionario escrito a mano (59 entradas). Es más legible, pero se desactualiza si cambia la fuente y no se puede verificar contra los datos.
- **`franchise_name`:** el nombre de la temporada más reciente de cada TEAM_ID (ordenar por temporada y quedarse con el último), es decir, el de 2024. Es la parte "tipo 1" de `dim_team` (`decisiones.md` §6). Se calcula con la temporada más reciente y no con "2024" escrito en el código, así funciona igual si se agrega otra temporada.

### 3.3 `03_dims.py` — dimensiones

Arma cada dimensión con `drop_duplicates()` sobre `int_shots`, la ordena por un criterio fijo y numera la clave sustituta 1..n (función `with_key`). Después borra el modelo anterior, ejecuta `schema.sql` y las carga en el orden de las FK: `dim_season` → `dim_team` → `dim_player` → `dim_zone` → `dim_context`.

| Dimensión | Orden de la clave sustituta | Por qué ese orden |
|---|---|---|
| `dim_season` | `season_year` | 1 = 2003-04, 2 = 2023-24: cronológico |
| `dim_team` | `season_key`, `team_id` | Los 29 equipos de 2004 primero (claves 1–29), después los 30 de 2024 |
| `dim_player` | `player_id` | Estable: no depende del nombre |
| `dim_zone` | `zone_sector_order` (del aro hacia afuera, de izquierda a derecha) y, dentro de la pintura, ZONE_NAME de izquierda a derecha (`ZONE_NAME_ORDER`) | `ORDER BY zone_key` ya da un orden con sentido en los gráficos. 16 filas: una por combinación (BASIC_ZONE, ZONE_NAME) que existe en los datos |
| `dim_context` | `quarter`, `time_bucket_order` | Cronológico dentro del partido |

- **Por qué `drop_duplicates()` sobre todos los atributos y no solo la clave natural:** si la fuente trajera dos valores para una misma clave (un jugador con dos nombres), saldrían dos filas con el mismo `player_id` y el `UNIQUE` del DDL rechazaría la carga. Con `drop_duplicates(subset="player_id")` el conflicto se resolvería en silencio, quedándose con el primer nombre.
- **Por qué `dim_context` sale de los datos y no de todas las combinaciones 7 × 4:** en los alargues (5 minutos) nunca hay tiros en "Resto"; generar las 28 combinaciones dejaría 3 filas que no se usan y que aparecerían como opciones vacías en los filtros.
- **Sin miembro "Desconocido"** (clave 0): ningún tiro tiene un atributo nulo (`modelo.md` §3). Si apareciera uno, `04_fact.py` falla en vez de esconderlo.

**Equivalente en Pentaho:** cada dimensión sería un paso "Combinación búsqueda/actualización" (*Combination lookup/update*) o, para `dim_team`, "Búsqueda/Actualización de dimensión" (*Dimension lookup/update*). Acá no hace falta la parte de "actualización" porque la carga es completa (§2.3).

### 3.4 `04_fact.py` — tabla de hechos y vistas

Lee las dimensiones **desde la base** (no las recalcula: el lookup usa exactamente las claves que quedaron cargadas) y cada tiro de `int_shots` busca su clave sustituta con un `merge` por la clave natural (*lookup de dimensión*): temporada por `season_year`, equipo por (`team_id`, `season_key`), jugador por `player_id`, zona por (`basic_zone`, `zone_name`), contexto por (`quarter`, `time_bucket`). Después carga `fact_shot` y ejecuta `views.sql`.

- **Por qué `how="left"` y no `how="inner"`:** con `inner`, un tiro que no encontrara su fila en una dimensión **desaparecería sin aviso** y los totales darían mal. Con `left` la clave queda nula y el script corta con un mensaje que dice cuántos tiros y en qué dimensión. Es el equivalente a configurar en Pentaho que la búsqueda falle si no encuentra la fila, en vez de descartarla.
- **Por qué `validate="many_to_one"`:** pandas verifica que la clave natural sea única del lado de la dimensión. Si no lo fuera, el `merge` multiplicaría filas (un tiro por cada fila repetida) sin dar error.
- **`shot_id`:** se ordena por `season_year, game_id, quarter, secs_left (desc), player_id, loc_x, loc_y, action_type, shot_made` y se numera 1..n. Cronológico dentro de cada partido; las únicas filas que empatan en todo son los 29 duplicados exactos, que son idénticos, así que el resultado es el mismo en cada corrida (`modelo.md` §3.1). El CSV no trae un id de tiro.
- **`shot_attempt` = 1** como constante: así contar tiros es `SUM(shot_attempt)`, igual que las demás medidas.
- **Por qué las vistas se crean acá y no en 05:** son parte del contrato que consume el portal; `05_checks.py` las valida, así que tienen que existir antes.

**Equivalente en Pentaho:** "Búsqueda en base de datos" (*Database lookup*) por cada dimensión + "Salida a tabla" (*Table output*).

### 3.5 `05_checks.py` — validaciones

Ver §4. Lee las tablas y las vistas de la base como DataFrames (lo mismo que va a leer el portal), arma la lista de (descripción, obtenido, esperado) y, si alguna no coincide, imprime esperado vs. obtenido y sale con código 1.

### 3.6 `run_all.py`

Borra `db/nba.duckdb` (y su `.wal`) y los Parquet de `data/interim/`, corre los cinco pasos en orden y corta en el primero que falle. Al final informa el tamaño de la base y el tiempo total.

---

## 4. Validaciones (55)

| Grupo | Qué compara | Ejemplos |
|---|---|---|
| **Estructura** (23) | Cardinalidades, claves nulas, claves naturales únicas, jerarquías, coherencia entre tablas | `fact_shot` = 408.504; `dim_zone` = 16 con 7 zonas y 14 sectores, cada sector en una sola zona; `dim_context` = 25; `fact_shot.season_key` igual al de su equipo; cada `game_id` con una temporada y 2 equipos; toda franquicia de 2004 existe en 2024; 59 equipos con 82 partidos |
| **Reconciliación con la fuente** (4) | Totales del modelo contra `stg_shots`, por temporada | Tiros, aciertos, triples y puntos |
| **Números de negocio** (28) | KPIs de `referencia.md` §1, calculados en el EDA directamente sobre los CSV, redondeados a la misma precisión. Se leen **de las vistas** (`vw_kpi_league_season`, `vw_kpi_zone_season`). Más dos del sector, contra los números que había dado el portal con los CSV crudos (`app.md`, 2/12) | 3PA por equipo y partido 14,9 / 35,1; FG% 43,9 / 47,4; eFG% 47,1 / 54,7; % de tiros Mid-Range 35,6 / 11,2; sectores de media distancia 35,65% / 11,24%; 109 + 32 tiros "sector sin identificar" |

- **Por qué reconciliar y además comparar KPIs:** la reconciliación prueba que no se perdió ni duplicó nada; los KPIs prueban que las **reglas** (valor del tiro, familias, partidos por equipo) y las **vistas** calculan lo mismo que el EDA. Son dos caminos independientes hasta el mismo número.
- **Por qué repetir lo que ya garantiza el DDL** (`NOT NULL`, `UNIQUE`): el reporte deja escrito qué se verificó, y las validaciones siguen valiendo si alguien relaja el DDL.
- **Prueba de las validaciones:** se corrieron contra copias de la base con errores introducidos a propósito, y los detectaron: borrar un tiro (fallan "filas" y "tiros por temporada"), cambiar la zona de 1.000 tiros (fallan los % por zona), cambiar los puntos de 5 triples (falla "puntos totales").
- **Trade-off:** los valores esperados están escritos en el código. Si cambiara la fuente habría que actualizarlos a mano; es lo buscado: un cambio en los números tiene que ser una decisión explícita, no algo que pase sin que nadie lo note.

---

## 5. Cómo usarlo

```bash
# Todo, desde cero (desde la raíz del repo, con el .venv activado)
python etl/run_all.py

# Un paso suelto, después de corregirlo (requiere que los anteriores ya hayan corrido)
python etl/03_dims.py
python etl/04_fact.py
python etl/05_checks.py
```

**Depurar:** los intermedios quedan en `data/interim/` y se abren con pandas, por ejemplo en el notebook:

```python
import pandas as pd
shots = pd.read_parquet("data/interim/int_shots.parquet")
shots.groupby(["basic_zone", "zone_family"]).size()
```

**Si `05_checks.py` falla:** el mensaje dice qué validación y qué valor esperaba. Las de estructura apuntan a 03/04; las de reconciliación a 02 (se perdieron o cambiaron filas); las de KPIs a una regla de 02 o a una vista.

**El portal** abre solo `db/nba.duckdb` (en modo `read_only`); no necesita `data/interim/`.

---

## 6. Resumen de trade-offs

| Decisión | Gana | Resigna |
|---|---|---|
| pandas para transformar, DuckDB como destino | Código que el equipo lee y depura con soltura; se prueba en el notebook | Datos en memoria de Python (no escalaría a decenas de millones de filas); dos lenguajes (pandas en el ETL, SQL en contrato y portal) |
| Un script por etapa, en procesos separados | Probar y re-correr cada paso; cortar en el primer error | Pasar los datos por disco entre pasos |
| Carga completa | Simplicidad; la base depende solo de los CSV y del código | No sirve para una fuente viva (no hay SCD, `decisiones.md` §6) |
| Staging en Parquet, fuera de la base | Base publicada con solo el contrato (16 MB vs 30,5); tipos conservados entre pasos | Una carpeta más fuera de git |
| DDL explícito + carga por nombre | La base rechaza datos que violan el modelo; el orden de columnas no importa | Mantener `schema.sql` y los DataFrames con los mismos nombres |
| `merge` con `how="left"` + `validate="many_to_one"` | Ningún tiro se pierde ni se duplica en silencio | Ninguno práctico |
| Orden fijo antes de numerar claves | Base idéntica en cada corrida | Hay que elegir y documentar un orden por tabla |
| Tipos declarados por columna en `read_csv` | Un dato con otro tipo corta en staging | Mantener la lista de 26 tipos |
| `team_abbr` derivada de los partidos | Verificable contra los datos | Regla menos obvia que un diccionario a mano |
| Valores esperados escritos en `05_checks.py` | Un cambio en los números no pasa desapercibido | Actualizarlos a mano si cambia la fuente |

---

## 7. Pendientes

Ninguno del lado del ETL. El sector de la página 2 (P2) quedó resuelto el 4/12 (§3.2). Del lado del portal falta pasar la página 2 de los CSV crudos a `vw_shots_enriched`, agrupando por `zone_sector` (`modelo.md` §5.1).
