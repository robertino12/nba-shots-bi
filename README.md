# nba-shots-bi

Proyecto final de Tecnologías Aplicadas para Business Intelligence (UNLP, 2026).
Compara los tiros de campo de la NBA en las temporadas 2003-04 ("2004") y
2023-24 ("2024") mediante un modelo dimensional en DuckDB y un portal interactivo
en Streamlit.

## Qué preguntas responde

El portal tiene una página por pregunta de investigación:

1. **Distribución de tiros:** proporción de intentos de 2 y 3 puntos y su
   distribución por familia de zona.
2. **Desplazamiento espacial:** cambios en la cancha, en los 14 sectores del
   ETL y en los mapas de calor por coordenadas. La hipótesis de que aumenta la
   Restricted Area no se confirma: baja levemente.
3. **Eficiencia por zona:** FG% y puntos por tiro por familia; esta última
   métrica incorpora el valor adicional de los triples.
4. **Impacto en franquicias y jugadores:** franquicias con más triples por
   partido y jugadores líderes en intentos de triple, con sus medidas de
   eficiencia.

## Requisitos y puesta en marcha

Se necesita Python y los dos CSV de tiros, que no se distribuyen en el
repositorio.

1. Crear y activar el entorno:

   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   ```

   En macOS/Linux, activar con `source .venv/bin/activate`.

2. Instalar dependencias:

   ```shell
   pip install -r requirements.txt
   ```

3. Descargar `NBA_2004_Shots.csv` y `NBA_2024_Shots.csv` desde
   [Kaggle](https://www.kaggle.com/datasets/mexwell/nba-shots) o el
   [repositorio fuente](https://github.com/DomSamangy/NBA_Shots_04_25), y
   colocarlos en `data/raw/`.

4. Generar `db/nba.duckdb` y los archivos intermedios:

   ```shell
   python etl/run_all.py
   ```

   El ETL reconstruye la base desde cero y corre 55 validaciones. Los
   intermedios van a `data/interim/`; ambos directorios de salida están
   excluidos de Git.

5. Iniciar el portal:

   ```shell
   streamlit run app/streamlit_app.py
   ```

   Streamlit muestra la URL local en la consola. La base DuckDB debe existir
   antes de arrancar la app.

## Páginas y filtros

| Página | Archivo | Qué muestra |
|---|---|---|
| Distribución de tiros | `app/pages/1_Distribucion_de_tiros.py` | Porcentaje de triples, FG%, eFG%, puntos por tiro, FGA y 3PA por partido; barras de tiros de 2/3 y familias de zona. |
| Desplazamiento espacial | `app/pages/2_Desplazamiento_espacial.py` | Canchas comparables, cambio 2024−2004, sectores y heatmaps de coordenadas. |
| Eficiencia por zona | `app/pages/3_Eficiencia_por_zona.py` | FG% y puntos por tiro agrupados por familia de zona. |
| Impacto en franquicias y jugadores | `app/pages/4_Impacto_en_franquicias_y_jugadores.py` | Top 10 franquicias por 3PA por partido y top 10 jugadores por 3PA para cada temporada. |

Las páginas 1–3 ofrecen filtros de franquicia, jugador, período y momento del
período. La página 4 ofrece los filtros de período y momento. Las métricas se
calculan sobre los tiros que cumplen los filtros; en los indicadores por
partido, el denominador conserva los partidos elegibles del equipo o jugador,
sin reducirlo al número de cuartos o momentos seleccionados. La página espacial
necesita datos de ambas temporadas y avisa si los filtros dejan una temporada
sin tiros.

La página espacial usa `zone_sector` y `zone_sector_order` de
`vw_shots_enriched`; no reclasifica los CSV en el portal. Los sectores 13
("Triple - sector sin identificar") y 14 ("Campo propio - Backcourt") se
informan aparte del dibujo de la cancha. Los porcentajes de sectores y de
familias usan como denominador el total de intentos filtrados de esa temporada.
Los heatmaps por coordenadas omiten tiros con `LOC_Y > 47` en el dibujo, pero
normalizan sobre todos los intentos filtrados.

## Cómo leer las estadísticas

Las siglas se refieren a intentos de campo; no incluyen tiros libres:

| Métrica | Qué significa | Cálculo |
|---|---|---|
| **FGA** | Intentos de campo, convertidos o fallados (Field Goal Attempts). | Conteo de tiros. |
| **FGM** | Tiros de campo convertidos (Field Goals Made). | Conteo de aciertos. |
| **FG%** | Porcentaje de todos los intentos que terminaron en canasta. | `FGM / FGA`. |
| **3PA** | Intentos de triple, convertidos o fallados. | Conteo de tiros de 3. |
| **3P%** | Porcentaje de triples convertidos. | `3PM / 3PA`. |
| **eFG%** | Porcentaje efectivo: ajusta FG% porque un triple convertido vale un punto más que un doble. | `(FGM + 0,5 × 3PM) / FGA`. |
| **Puntos por tiro** | Puntos anotados por intento; incluye el valor de dobles y triples. | `puntos / FGA`. |
| **% de intentos por zona/familia** | Qué parte del volumen total de tiros pertenece a esa zona; no es un porcentaje de acierto. | `FGA de la zona / FGA totales × 100`. |
| **FGA/partido, 3PA/partido** | Volumen promedio por partido. En liga se divide por partidos y dos equipos; en franquicia por sus partidos; en jugador por sus partidos con intentos. | Intentos / partidos elegibles. |
| **pp (puntos porcentuales)** | Diferencia directa entre dos porcentajes. | Ej.: 39,5% − 18,7% = +20,8 pp. |

**Ejemplo de eFG%:** con 100 intentos, 40 aciertos y 10 triples convertidos,
FG% es 40%, mientras que eFG% es `(40 + 0,5 × 10) / 100 = 45%`. Así se
reconoce que esos triples aportaron más puntos.

### Cómo explicar los indicadores de distribución

Con los filtros de liga sin restringir, los seis indicadores de la página 1
se leen así (el cambio es 2024 menos 2004):

| Indicador | 2004 → 2024 | Interpretación |
|---|---:|---|
| Tiros de 3 (% de FGA) | 18,7% → 39,5% (**+20,8 pp**) | Cambió la selección: casi 4 de cada 10 intentos son triples en 2024. No significa que entren 4 de cada 10. |
| FG% | 43,9% → 47,4% (**+3,6 pp**) | De cada 100 intentos de campo, se convierten aproximadamente 47 en 2024. |
| eFG% | 47,1% → 54,7% (**+7,5 pp**) | El acierto ajustado por el valor extra de los triples; no es el porcentaje literal de tiros convertidos. |
| Puntos por tiro | 0,94 → 1,09 (**+0,15 puntos**) | Puntos promedio producidos por cada intento, incluidos los fallados. |
| FGA por equipo y partido | 79,8 → 88,9 (**+9,1 tiros**) | Aumentó el volumen general de lanzamientos. |
| 3PA por equipo y partido | 14,9 → 35,1 (**+20,2 triples**) | Los intentos de triple por equipo se multiplicaron por 2,35. |

Las variaciones de **pp** son restas entre porcentajes (no porcentajes de
crecimiento). Las cifras por partido son promedios por equipo; para la liga se
divide el total de intentos por partidos y por los dos equipos que juegan.
Para un jugador, el denominador son sus partidos con intentos.

En la página 1, los tiros de 2 y 3 se muestran apilados hasta 100%; la
distribución por familia usa barras horizontales lado a lado para comparar cada
porcentaje entre temporadas. En ambos gráficos, porcentajes y estadísticas
respetan los filtros seleccionados.

## Estructura principal

```text
data/raw/              CSV fuente (no incluidos en Git)
data/interim/          Parquet de staging e intermedios (generados por ETL)
etl/                   Pipeline pandas, DDL, vistas y validaciones
db/nba.duckdb          Modelo estrella y vistas (generado por ETL)
app/                   Portal Streamlit, consultas DuckDB y gráficos Plotly
docs/                  Diseño, decisiones, contrato, referencias y guía del ETL
notebooks/             Análisis exploratorio
```

La app consulta DuckDB en modo solo lectura mediante [app/data_access.py](app/data_access.py).
El detalle de las cuatro preguntas y los resultados de referencia están en
[docs/enunciado.md](docs/enunciado.md); la guía completa de documentos y el
estado del proyecto están en [docs/README.md](docs/README.md). Para preparar la
exposición, consultar la [guía breve de las páginas y sus hallazgos](docs/app.md).

## Validación local

- ETL: `python etl/run_all.py` debe terminar con **55/55 validaciones en verde**.
- Portal: las cuatro páginas se pueden ejecutar con Streamlit después de
  generar la base; durante la integración se ejecutaron con
  `streamlit.testing.v1.AppTest`.
- Resultados de referencia: triples de liga de **18,7% a 39,5%**; media
  distancia de **35,65% a 11,24%**; Restricted Area de **31,27% a 29,57%**;
  3PA por equipo y partido de **14,9 a 35,1**.

## Flujo de trabajo

El trabajo se organiza en ramas `etl` (pipeline y modelo) y `app` (portal).
No integrar en `main` hasta coordinarlo con Robertino.
