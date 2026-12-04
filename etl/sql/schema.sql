-- Esquema estrella del proyecto (contrato: docs/modelo.md).
-- Se ejecuta sobre una base vacía; las dimensiones se crean antes que la tabla
-- de hechos y dim_season antes que dim_team, por las claves foráneas.
-- Grano de fact_shot: un tiro de campo intentado.
-- Elementos que se sacaron del modelo (acción, posición, partido, detalle de zona):
-- ver docs/decisiones.md, sección 5.

CREATE TABLE dim_season (
  season_key     INTEGER PRIMARY KEY,
  season_year    INTEGER NOT NULL UNIQUE,   -- SEASON_1: 2004, 2024 (clave natural)
  season_label   VARCHAR NOT NULL           -- SEASON_2: '2003-04', '2023-24'
);

CREATE TABLE dim_team (
  team_key       INTEGER PRIMARY KEY,
  team_id        BIGINT  NOT NULL,          -- TEAM_ID: identifica la franquicia
  season_key     INTEGER NOT NULL REFERENCES dim_season (season_key),
  team_name      VARCHAR NOT NULL,          -- nombre en esa temporada
  team_abbr      VARCHAR NOT NULL,          -- abreviatura en esa temporada (NJN, BKN, ...)
  franchise_name VARCHAR NOT NULL,          -- nombre actual (el de 2024) para mostrar
  UNIQUE (team_id, season_key)              -- clave natural: 59 filas
);

CREATE TABLE dim_player (
  player_key     INTEGER PRIMARY KEY,
  player_id      BIGINT  NOT NULL UNIQUE,   -- PLAYER_ID (clave natural): 1.007 filas
  player_name    VARCHAR NOT NULL
);

CREATE TABLE dim_zone (
  zone_key          INTEGER PRIMARY KEY,
  basic_zone        VARCHAR NOT NULL,       -- BASIC_ZONE: zona oficial (7 valores)
  zone_name         VARCHAR NOT NULL,       -- ZONE_NAME: sector lateral del dato ('Left Side Center', ...)
  zone_family       VARCHAR NOT NULL,       -- Aro / Pintura / Media distancia /
                                            -- Triple de esquina / Triple frontal / Campo propio
  zone_sector       VARCHAR NOT NULL,       -- sector de la página 2 (14 valores): 'Media distancia - ala izquierda', ...
  zone_sector_order INTEGER NOT NULL,       -- 1..14, para ordenar los sectores en el portal
  UNIQUE (basic_zone, zone_name)            -- clave natural: 16 filas
);

CREATE TABLE dim_context (
  context_key       INTEGER PRIMARY KEY,
  quarter           INTEGER NOT NULL,       -- 1..7 (5..7 = alargues)
  period_label      VARCHAR NOT NULL,       -- '1Q'..'4Q', 'OT'
  time_bucket       VARCHAR NOT NULL,       -- 'Últimos 24 s', 'Último minuto', 'Últimos 5 min', 'Resto'
  time_bucket_order INTEGER NOT NULL,       -- 1..4 en ese orden (para ordenar en el portal)
  UNIQUE (quarter, time_bucket)             -- clave natural: 25 filas
);

CREATE TABLE fact_shot (
  shot_id        BIGINT  PRIMARY KEY,       -- ROW_NUMBER() con ORDER BY fijo (docs/modelo.md)
  season_key     INTEGER NOT NULL REFERENCES dim_season  (season_key),
  team_key       INTEGER NOT NULL REFERENCES dim_team    (team_key),
  player_key     INTEGER NOT NULL REFERENCES dim_player  (player_key),
  zone_key       INTEGER NOT NULL REFERENCES dim_zone    (zone_key),
  context_key    INTEGER NOT NULL REFERENCES dim_context (context_key),
  game_id        BIGINT  NOT NULL,          -- dimensión degenerada: GAME_ID (para contar partidos)
  -- medidas aditivas
  shot_attempt   INTEGER NOT NULL,          -- siempre 1
  shot_made      INTEGER NOT NULL,          -- 0/1
  is_three       INTEGER NOT NULL,          -- 0/1 según SHOT_TYPE (fuente de verdad del valor)
  points         INTEGER NOT NULL,          -- 0, 2 o 3
  -- atributos degenerados (propios de cada tiro)
  shot_distance  INTEGER NOT NULL,          -- pies (entero)
  loc_x          DOUBLE  NOT NULL,          -- pies, -25..25 (positivo = izquierda del tirador)
  loc_y          DOUBLE  NOT NULL           -- pies desde la línea de fondo; aro en 5,25
);
