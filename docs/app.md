# Guía breve para exponer el portal

## Idea central

Comparamos todos los tiros de temporada regular de la NBA en 2003-04 y
2023-24: **189.803 tiros en 2004 y 218.701 en 2024**. El portal recorre cuatro
preguntas: qué tiros se eligen, dónde se lanzan, qué tan efectivos son y quiénes
lideran el cambio.

## Guion del storytelling (Paso 7)

El portal se recorre como una historia de cinco pasos. Cada página abre con
su **mensaje** (la conclusión, calculada con los datos filtrados) y una línea
de **qué mirar**, y cierra con un enlace al paso siguiente.

| Paso | Dónde | Mensaje |
|---|---|---|
| Portada | `streamlit_app.py` | Pregunta central y 3 cifras: triples 18,7% → 39,5%, media distancia 35,6% → 11,2%, eFG% 47,1% → 54,7% |
| 1. Qué cambió | Página 1 | El triple duplica su peso (×2,4 triples por equipo y partido) |
| 2. Dónde | Página 2 | Se vacía la media distancia y crecen los triples |
| 3. Por qué tiene sentido | Página 3 | Puntos por tiro: aro 1,33, triple de esquina 1,17, frontal 1,08, media distancia 0,84 (2024) |
| 4. Quiénes | Página 4 | Todas las franquicias suben; en 2024 la que menos triples tira supera a la que más tiraba en 2004 |
| 5. Qué hacer | Página 5 | Recomendaciones para un cuerpo técnico y límites del análisis |

Los gráficos no llevan anotaciones (cuadros con flecha): el mensaje está en
el texto de arriba de cada página.

**Colores:** 2004 es siempre azul (`#2166AC`) y 2024 rojo (`#B2182B`),
definidos en `app/story.py`. En el gráfico apilado de la página 1, los mismos
colores marcan tiros de 2 (azul) y de 3 (rojo).

## Recorrido página por página

### 1. Distribución de tiros

**Pregunta:** ¿cambió la proporción de tiros de dos y tres puntos?

- Los indicadores resumen triples, FG%, eFG%, puntos por tiro y FGA/3PA por
  equipo y partido.
- Las barras apiladas muestran cómo se reparte el total entre tiros de dos y
  tres puntos. Debajo, barras horizontales lado a lado comparan qué porcentaje
  del total corresponde a cada familia en cada temporada; las etiquetas
  muestran los valores y el hover, el número de intentos.
- **Hallazgo:** el triple pasó de **18,7% a 39,5%** de los intentos; los
  triples por equipo y partido subieron de **14,9 a 35,1**. El eFG% mejoró de
  **47,1% a 54,7%**.

#### Cómo explicar los seis indicadores de arriba

Los valores de la captura aparecen con los filtros de liga sin restringir.
Cada delta compara 2024 contra 2004:

| Indicador | Qué dice el valor | Comparación | Cómo explicarlo al exponer |
|---|---|---|---|
| **Tiros de 3: 39,5%** | De todos los tiros intentados en 2024, casi 4 de cada 10 fueron triples. Es selección de tiro, no acierto. | 18,7% → 39,5% (**+20,8 puntos porcentuales**) | «El triple pasó de ser menos de uno de cada cinco intentos a casi dos de cada cinco». |
| **FG%: 47,4%** | Por cada 100 tiros de campo intentados, se anotaron unos 47. Incluye tiros de 2 y de 3. | 43,9% → 47,4% (**+3,6 puntos porcentuales**) | «La precisión general mejoró alrededor de cuatro canastas por cada 100 intentos». |
| **eFG%: 54,7%** | Acierto ajustado por el valor extra del triple; no es la proporción literal de tiros que entraron. | 47,1% → 54,7% (**+7,5 puntos porcentuales**) | «Además de acertar más, el mayor uso del triple aumenta el valor promedio de cada acierto». |
| **Puntos por tiro: 1,09** | Cada intento produjo, en promedio, 1,09 puntos; los fallos también cuentan en el denominador. | 0,94 → 1,09 (**+0,15 puntos por intento**) | «En promedio, cada lanzamiento generó quince centésimas más de punto». |
| **FGA por equipo y partido: 88,9** | Cada equipo intentó cerca de 89 tiros de campo por partido. | 79,8 → 88,9 (**+9,1 tiros**) | «El volumen total de tiro también creció, aunque mucho menos que el triple». |
| **3PA por equipo y partido: 35,1** | Cada equipo intentó unos 35 triples por partido. | 14,9 → 35,1 (**+20,2 triples**) | «El volumen de triples por equipo y partido se multiplicó por 2,35». |

**Fórmulas que ayudan a distinguirlos:** tiros de 3 (%) =
`3PA / FGA × 100` (qué se elige); FG% = `FGM / FGA × 100` (qué proporción
entra); eFG% = `(FGM + 0,5 × 3PM) / FGA × 100` (acierto ajustado por triples);
puntos por tiro = `puntos / FGA`; FGA/partido y 3PA/partido = intentos
divididos por partidos elegibles. En los totales de liga, el promedio por
equipo divide además por los dos equipos que juegan cada partido.

Las flechas en verde indican que el valor subió. En los porcentajes, `pp`
significa **puntos porcentuales**: 39,5% − 18,7% = +20,8 pp. En las otras
métricas se muestra la diferencia en la unidad original (puntos o intentos).

**Cómo contarlo:** «En veinte años, los equipos más que duplicaron sus intentos
de triple por partido y aumentaron su eficiencia global».

### 2. Desplazamiento espacial

**Pregunta:** ¿a qué lugares de la cancha se desplazó el volumen?

- Las dos canchas tienen la misma escala de color; cada rótulo muestra el
  porcentaje de intentos en ese sector. El gráfico inferior muestra el cambio
  2024 menos 2004 en puntos porcentuales: rojo indica aumento, azul reducción
  y gris un cambio pequeño.
- El ETL define las etiquetas y el orden de los **14 sectores**. Doce aparecen
  sobre la cancha; el triple sin sector y Backcourt se informan aparte.
- **Hallazgos:** la media distancia cayó de **35,6% a 11,2%**; los triples de
  esquina subieron de **5,0% a 10,1%**, y el triple frontal de **13,5% a
  29,2%**. La Restricted Area, en cambio, bajó de **31,3% a 29,6%**; la
  pintura fuera de esa área creció de **14,4% a 19,7%**.
- **Dato metodológico:** 109 tiros en 2004 y 32 en 2024 se etiquetan como
  triples sin sector identificable y se muestran fuera del esquema, sin
  asignarles una ubicación inventada.

**Cómo contarlo:** «Se vacía la media distancia y crecen los triples, sobre
todo los frontales».

### 3. Eficiencia por zona

**Pregunta:** ¿cómo cambió el acierto y el rendimiento de cada familia?

- Las barras agrupadas comparan el **FG%** (proporción de tiros convertidos) y
  los **puntos por tiro** (puntos anotados divididos por intentos) en cada
  familia. El hover informa cuántos intentos forman la muestra.
- **Hallazgos:** el FG% subió en las principales zonas de cancha. En la
  Restricted Area pasó de **58,2% a 66,3%**; en media distancia, de **38,2% a
  41,9%**; en el triple frontal, de **34,0% a 36,0%**. Campo propio es la
  excepción (2,4% a 1,8% de acierto) y representa menos del 0,2% de los tiros.
  El eFG% de liga —que pondera el valor extra del triple— aumentó de **47,1% a
  54,7%**.
- Un tiro de media distancia rindió aproximadamente **0,76 puntos por intento
  en 2004**; un triple de esquina, **1,13**. En 2024 fueron **0,84** y **1,17**,
  respectivamente.

**Cómo contarlo:** «No basta con mirar el porcentaje de acierto: un triple
puede producir más puntos por intento que un tiro de dos, incluso con un
porcentaje parecido».

### 4. Impacto en franquicias y jugadores

**Pregunta:** ¿qué equipos y jugadores destacan por el volumen de triples?

- Los gráficos de barras muestran las diez franquicias con más triples por
  partido de cada temporada.
- Las tablas muestran los diez jugadores con más intentos de triple (3PA), y
  agregan 3P% y eFG% para dar contexto de eficiencia.
- **Ejemplos con los filtros de liga:** la franquicia de Seattle/OKC lideró en
  2004 con **23,6 triples por partido**; Boston lideró en 2024 con **42,5**.
  Baron Davis encabezó 2004 con **582 triples intentados** y Stephen Curry
  2024 con **876**.

**Cómo contarlo:** «El cambio se ve a escala de liga y también en franquicias y
jugadores concretos; volumen y eficiencia se leen juntos, no como si fueran lo
mismo».

### 5. Conclusiones

**Pregunta:** ¿qué le aporta esto a la toma de decisiones?

- Resume los cuatro hallazgos con cifras de liga (esta página no tiene filtros).
- **Recomendaciones:** construir el ataque sobre el aro y el triple; dentro del
  triple, buscar la esquina (rinde más que el frontal y es solo el 10% de los
  tiros); valorar a los tiradores; usar la media distancia como recurso.
- **Ojo:** el tiro más rentable es el **aro** (1,33 puntos por tiro), no el
  triple de esquina (1,17), que es el triple más rentable.

**Cómo contarlo:** «La liga no tira más triples por moda: los movió hacia los
tiros que más puntos dan por intento, y eso subió el eFG% casi 8 puntos».

## Cierre y cautelas

La historia que conectan las páginas es: **más triples, menos media distancia,
mayor eficiencia global y cambios visibles en quién concentra el volumen**.

Es una comparación descriptiva entre dos temporadas, no una prueba de que una
causa específica haya producido los cambios. Los filtros de franquicia,
jugador y contexto modifican las muestras; al comparar páginas, conviene
mantenerlos iguales. En tasas por partido, el denominador conserva los partidos
elegibles aunque se filtre un cuarto o momento.

## Qué significa cada estadística

Las estadísticas de tiro no incluyen tiros libres.

| Sigla | Explicación sencilla | Fórmula |
|---|---|---|
| **FGA** | Todos los tiros de campo intentados, entren o no. | Conteo de intentos |
| **FGM** | Tiros de campo convertidos. | Conteo de aciertos |
| **FG%** | De cada 100 tiros de campo, cuántos entraron. | `FGM / FGA` |
| **3PA** | Intentos de triple, entren o no. | Conteo de triples intentados |
| **3PM** | Triples convertidos. | Conteo de triples anotados |
| **3P%** | De cada 100 triples intentados, cuántos entraron. | `3PM / 3PA` |
| **eFG%** | Acierto ajustado para reconocer que un triple vale un punto extra frente a un doble. | `(FGM + 0,5 × 3PM) / FGA` |
| **Puntos por tiro** | Puntos producidos, en promedio, por cada intento. | `puntos anotados / FGA` |
| **% de intentos** | Parte del volumen total que corresponde a una zona o familia; no mide acierto. | `FGA de esa zona / FGA totales × 100` |
| **Intentos por partido** | Volumen medio durante los partidos elegibles. | Intentos / partidos elegibles |
| **pp** | Puntos porcentuales: resta entre porcentajes, no porcentaje de crecimiento. | `porcentaje nuevo − porcentaje anterior` |

**Ejemplo:** con 100 intentos, 40 canastas y 10 triples convertidos, FG% es
40%, pero eFG% es 45%: `(40 + 0,5 × 10) / 100`. Los triples cuentan en FGM y,
además, reciben el ajuste de medio acierto para reflejar su punto adicional.

Para FGA/partido y 3PA/partido de liga, se divide por partidos y por los dos
equipos que juegan; para una franquicia o jugador, por sus partidos con tiros.
Al filtrar un cuarto o momento, cambia el numerador, pero no se reduce ese
denominador de partidos.

## Para mostrar el portal

Después de generar `db/nba.duckdb` con `python etl/run_all.py`, ejecutar:

```shell
streamlit run app/streamlit_app.py
```

Contrato de datos y decisiones: [modelo](modelo.md), [referencias](referencia.md)
y [registro de cambios del portal](historial-app.md).
