# Enunciado del proyecto (propuesta entregada)

## Título

La Evolución del Tiro en la NBA (2004 vs. 2024): Un Análisis Dimensional del Cambio de Paradigma en el Juego

## Objetivo

Diseñar e implementar un modelo dimensional y un portal interactivo de Business Intelligence que permita analizar y contrastar la evolución de los lanzamientos y la distribución espacial de los tiros en la NBA, comparando la temporada 2004 con la temporada 2024.

El objetivo principal es cuantificar y visualizar cómo la irrupción masiva del tiro de 3 puntos, la reducción drástica de los tiros a media distancia (mid-range) y la optimización espacial transformaron la estrategia ofensiva de las franquicias y jugadores a lo largo de dos décadas.

## Preguntas de investigación

1. **Distribución de tiros:** ¿Cómo varió la proporción de tiros de 2 puntos frente a los tiros de 3 puntos entre 2004 y 2024?
2. **Desplazamiento espacial:** ¿Cómo se desplazó espacialmente el mapa de calor de los lanzamientos (shot charts) en la cancha (reducción del mid-range vs. incremento en restricted area y above the break 3)?
3. **Eficiencia por zona:** ¿Cuál es la evolución de la eficiencia y el porcentaje de acierto (Field Goal Percentage) en las distintas zonas de la cancha entre ambas épocas?
4. **Impacto en franquicias:** ¿Qué impacto tuvo este cambio de estilo en el volumen de tiro por partido de las franquicias y jugadores individualmente?

## Alcance mínimo

- **Ingreso y procesamiento de datos:** limpieza, filtrado y normalización para unificar esquemas y corregir posibles inconsistencias entre ambas temporadas.
- **Modelado dimensional:** esquema en estrella con tablas de dimensiones y de hechos.
- **Portal de visualización y storytelling:** dashboard interactivo enfocado en el análisis comparativo (2004 vs. 2024), que integre métricas de volumen, eficiencia y distribución espacial de los tiros, con filtros por **franquicia, jugador y contexto de juego** para identificar los principales cambios estratégicos.

## Posibles extensiones

- **eFG%** (Effective Field Goal Percentage) como indicador avanzado de eficiencia.
- **Desglose por posición** (bases, escoltas, aleros, pivots) para ver qué roles lideraron la transformación.
- **Clutch:** comparar la toma de decisiones en los momentos definitorios (p. ej. último cuarto con menos de 24 segundos) entre 2004 y 2024: ¿se jugaban más dobles desesperados de media distancia o hoy se prioriza el triple abierto?

## Lo que dicen los datos sobre cada pregunta (adelanto)

| Pregunta | Respuesta corta con los CSV |
|---|---|
| 1 | Los triples pasaron del 18,7% al 39,5% de los tiros (3PA por equipo y partido: 14,9 → 35,1, ×2,4). |
| 2 | La media distancia cae de 35,6% a 11,2%. El triple frontal (above the break) sube de 13,5% a 29,2% y el de esquina de 5,0% a 10,1%. **La Restricted Area no sube: baja levemente (31,3% → 29,6%).** Lo que crece cerca del aro es la pintura fuera de la RA (14,4% → 19,7%); RA + pintura juntas suben de 45,7% a 49,3%. |
| 3 | El FG% sube en todas las zonas (RA 58,2% → 66,3%). La clave es puntos por tiro: mid-range ~0,76 vs triple de esquina ~1,14. eFG% de liga 47,1% → 54,7%. |
| 4 | A calcular en el portal (ranking de franquicias por 3PA por partido y jugadores con más triples). |

La pregunta 2 tiene una hipótesis implícita ("incremento en restricted area") que los datos **no** confirman. Decisión: se responde tal cual y se muestra que esa parte no se cumple (ver registro en `decisiones.md`).
