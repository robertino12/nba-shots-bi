-- Vistas que consume el portal (contrato: docs/modelo.md, sección 5).
-- Se crean después de cargar fact_shot.
-- Regla: los porcentajes siempre como cociente de sumas, nunca promedio de porcentajes.

-- 1) Vista base: un registro por tiro con todos los atributos de las dimensiones.
--    Fuente de todo lo que se filtra (franquicia, jugador, contexto, zona).
CREATE OR REPLACE VIEW vw_shots_enriched AS
SELECT
  f.shot_id,
  f.season_key, s.season_year, s.season_label,
  f.team_key, t.team_id, t.team_name, t.team_abbr, t.franchise_name,
  f.player_key, p.player_id, p.player_name,
  f.game_id,
  f.zone_key, z.zone_family, z.basic_zone, z.zone_name, z.zone_sector, z.zone_sector_order,
  f.context_key, c.quarter, c.period_label, c.time_bucket, c.time_bucket_order,
  f.shot_attempt, f.shot_made, f.is_three, f.points,
  f.shot_distance, f.loc_x, f.loc_y
FROM fact_shot f
JOIN dim_season  s ON f.season_key  = s.season_key
JOIN dim_team    t ON f.team_key    = t.team_key
JOIN dim_player  p ON f.player_key  = p.player_key
JOIN dim_zone    z ON f.zone_key    = z.zone_key
JOIN dim_context c ON f.context_key = c.context_key;

-- 2) Denominador "por partido" de equipos: partidos jugados por equipo y temporada,
--    contados sobre todos los tiros (sin filtros). 82 en todos los casos.
CREATE OR REPLACE VIEW vw_team_games AS
SELECT t.season_key, t.team_key, t.team_id, t.franchise_name, t.team_name, t.team_abbr,
       COUNT(DISTINCT f.game_id) AS games
FROM dim_team t
JOIN fact_shot f ON f.team_key = t.team_key
GROUP BY t.season_key, t.team_key, t.team_id, t.franchise_name, t.team_name, t.team_abbr;

-- 3) Denominador "por partido" de jugadores: partidos en que el jugador tiró al menos
--    una vez, por (jugador, temporada, equipo). Es aditivo entre equipos: ningún jugador
--    tiró para dos equipos en el mismo partido (verificado).
CREATE OR REPLACE VIEW vw_player_games AS
SELECT f.season_key, f.player_key, f.team_key, COUNT(DISTINCT f.game_id) AS games
FROM fact_shot f
GROUP BY f.season_key, f.player_key, f.team_key;

-- 4) KPIs de liga por temporada (sin filtros). Son los números de referencia.md §1.
CREATE OR REPLACE VIEW vw_kpi_league_season AS
SELECT s.season_key, s.season_year, s.season_label,
       COUNT(DISTINCT f.game_id)                                    AS games,
       SUM(f.shot_attempt)                                          AS fga,
       SUM(f.shot_made)                                             AS fgm,
       SUM(f.is_three)                                              AS fg3a,
       SUM(f.shot_made * f.is_three)                                AS fg3m,
       SUM(f.points)                                                AS pts,
       SUM(f.shot_attempt) / (2.0 * COUNT(DISTINCT f.game_id))      AS fga_per_team_game,
       SUM(f.is_three)     / (2.0 * COUNT(DISTINCT f.game_id))      AS fg3a_per_team_game,
       SUM(f.is_three)  * 1.0 / SUM(f.shot_attempt)                 AS pct_three,
       SUM(f.shot_made) * 1.0 / SUM(f.shot_attempt)                 AS fg_pct,
       SUM(f.shot_made * f.is_three) * 1.0 / SUM(f.is_three)        AS fg3_pct,
       (SUM(f.shot_made) + 0.5 * SUM(f.shot_made * f.is_three))
         / SUM(f.shot_attempt)                                      AS efg_pct,
       SUM(f.points) * 1.0 / SUM(f.shot_attempt)                    AS pts_per_shot,
       AVG(f.shot_distance)                                         AS avg_shot_distance
FROM fact_shot f
JOIN dim_season s ON f.season_key = s.season_key
GROUP BY s.season_key, s.season_year, s.season_label;

-- 5) KPIs por zona y temporada (sin filtros). Grano: (temporada, basic_zone).
--    Para agregar por zone_family, sumar las cuentas y recalcular los cocientes
--    (pct_of_season_fga sí se puede sumar: comparte denominador).
CREATE OR REPLACE VIEW vw_kpi_zone_season AS
SELECT s.season_key, s.season_label, z.zone_family, z.basic_zone,
       SUM(f.shot_attempt)                                          AS fga,
       SUM(f.shot_made)                                             AS fgm,
       SUM(f.points)                                                AS pts,
       SUM(f.shot_attempt) * 1.0
         / SUM(SUM(f.shot_attempt)) OVER (PARTITION BY s.season_key) AS pct_of_season_fga,
       SUM(f.shot_made) * 1.0 / SUM(f.shot_attempt)                 AS fg_pct,
       SUM(f.points) * 1.0 / SUM(f.shot_attempt)                    AS pts_per_shot
FROM fact_shot f
JOIN dim_season s ON f.season_key = s.season_key
JOIN dim_zone   z ON f.zone_key   = z.zone_key
GROUP BY s.season_key, s.season_label, z.zone_family, z.basic_zone;

-- 6) KPIs por franquicia y temporada (sin filtros). Grano: (temporada, equipo).
CREATE OR REPLACE VIEW vw_kpi_franchise_season AS
SELECT tg.season_key, s.season_label, tg.team_key, tg.team_id, tg.franchise_name,
       tg.team_name, tg.team_abbr, tg.games,
       SUM(f.shot_attempt)                                          AS fga,
       SUM(f.shot_made)                                             AS fgm,
       SUM(f.is_three)                                              AS fg3a,
       SUM(f.shot_made * f.is_three)                                AS fg3m,
       SUM(f.points)                                                AS pts,
       SUM(f.shot_attempt) * 1.0 / tg.games                         AS fga_per_game,
       SUM(f.is_three)     * 1.0 / tg.games                         AS fg3a_per_game,
       SUM(f.is_three)  * 1.0 / SUM(f.shot_attempt)                 AS pct_three,
       SUM(f.shot_made) * 1.0 / SUM(f.shot_attempt)                 AS fg_pct,
       (SUM(f.shot_made) + 0.5 * SUM(f.shot_made * f.is_three))
         / SUM(f.shot_attempt)                                      AS efg_pct,
       SUM(f.points) * 1.0 / SUM(f.shot_attempt)                    AS pts_per_shot
FROM vw_team_games tg
JOIN dim_season s ON tg.season_key = s.season_key
JOIN fact_shot  f ON f.team_key    = tg.team_key
GROUP BY tg.season_key, s.season_label, tg.team_key, tg.team_id, tg.franchise_name,
         tg.team_name, tg.team_abbr, tg.games;
