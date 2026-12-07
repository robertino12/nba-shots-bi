# Historial de cambios de la app

Este documento registra los cambios realizados en el portal, sus motivos y las verificaciones ejecutadas. Se actualiza junto con cada cambio de la app.

## 2026-12-02 — Cancha base para los shot charts

- **Plan:** Paso 4B, tareas 1 y 2.
- **Cambio:** se implementó `draw_court(fig)` en `app/court.py`. Dibuja la media cancha en pies con sus marcas principales y fija los ejes con escala 1:1 para superponer las coordenadas de los tiros.
- **Motivo:** establecer una base reutilizable para los shot charts antes de construir los heatmaps.
- **Verificación:** compilación de los módulos de `app` y prueba de serialización Plotly con 5.000 tiros de 2004. La figura produjo 10 marcas de cancha y 4.991 tiros quedaron dentro del límite de media cancha (`LOC_Y <= 47`).
- **Estado inicial:** la función quedó lista para conectarse a una página; esa integración se registra en la entrada siguiente.

## 2026-12-02 — Heatmaps y desplazamiento espacial

- **Plan:** Paso 4B, tareas 3 y 4.
- **Cambio:** se agregó `app/shot_charts.py` para producir los heatmaps de 2004 y 2024 y el mapa de diferencia (`2024 - 2004`), y `app/pages/2_Desplazamiento_espacial.py` para mostrarlos en Streamlit a partir de los CSV crudos.
- **Criterios:** bins de 2 pies compartidos; ambas temporadas usan la misma escala secuencial; cada celda muestra su proporción sobre todos los intentos de esa temporada. Se excluyen del gráfico coordenadas fuera de la media cancha (`LOC_Y < 0` o `LOC_Y > 47`); por eso las celdas visibles suman aproximadamente 99,8% en cada temporada. En el mapa diferencial, azul indica disminución, rojo aumento y blanco sin cambio.
- **Verificación:** compilación y diagnósticos Pylance sin errores; se generaron las tres figuras con los 189.803 tiros de 2004 y 218.701 de 2024. Las grillas comparten forma `(24, 25)` y escala entre temporadas, y el diferencial coincide con `distribución_2024 - distribución_2004`. La página se abrió en el navegador integrado y mostró los tres gráficos.
- **Estado:** la página espacial ya funciona con datos crudos; todavía no incluye filtros por franquicia, jugador ni contexto.

## 2026-12-02 — Corrección de imports en la página espacial

- **Problema:** al ejecutar `streamlit run app/streamlit_app.py`, la página fallaba con `ModuleNotFoundError: No module named 'app'`.
- **Cambio:** se reemplazaron los imports de paquete `app.*` por imports entre módulos hermanos (`shot_charts` y `court`), compatibles con la ruta de ejecución de las páginas de Streamlit.
- **Verificación:** la página se ejecutó con el comando de Streamlit usando el entorno virtual y se comprobó en el navegador que cargaba sus tres gráficos; compilación y diagnósticos Pylance sin errores.

## 2026-12-02 — Comparación agregada por zonas del TP

- **Decisión:** las zonas agregadas pasan a ser la comparación principal porque un bin de 2 pies representa una proporción muy pequeña del total. Se conserva el heatmap fino, pero queda como detalle desplegable.
- **Cambio:** se agregó `app/zone_charts.py` y se actualizó la página espacial para mostrar porcentajes por zona y el cambio 2024−2004 en puntos porcentuales. Las figuras usan `width="stretch"` para evitar el aviso de deprecación de Streamlit.
- **Clasificación:** `BASIC_ZONE` define la zona (aro restringido, pintura, media distancia, triple y campo propio); `ZONE_NAME` define los cinco sectores cuando corresponde. Los 141 registros `Above the Break 3` + `Back Court` se muestran aparte como sector sin identificar. Izquierda/derecha mantienen la perspectiva del tirador.
- **Verificación:** las categorías cubren el 100% de los tiros de cada temporada; la media distancia agregada da 35,65% en 2004 y 11,24% en 2024, consistente con las referencias (35,6% y 11,2%). La Restricted Area queda en 31,3% → 29,6% y la página presenta ambos gráficos agregados más los heatmaps colapsados.
- **Pendiente de integración:** la base actual elimina `ZONE_NAME`; antes de pasar la página a DuckDB, ETL debe exponer el sector agregado en la vista enriquecida. Ver pendiente P2 en `docs/decisiones.md`.
- **Fuera del resumen principal:** el corte de triple profundo a más de 8 metros queda como análisis avanzado opcional; Backcourt se presenta como categoría separada.

## 2026-12-02 — Distribución por zonas sobre la cancha

- **Cambio:** se reemplazó el gráfico de barras de distribución por dos esquemas de media cancha lado a lado (2004 y 2024). Las 12 zonas espaciales se colorean según su porcentaje del total de intentos y muestran el valor directamente en la cancha. Se conserva debajo el gráfico de cambio en puntos porcentuales y los heatmaps de coordenadas dentro del desplegable.
- **Comparabilidad:** ambas canchas usan la misma escala de color. La geometría de los sectores es esquemática; las cifras se calculan con la clasificación `BASIC_ZONE` + `ZONE_NAME`. Los tiros de triple sin sector y Backcourt se informan aparte, fuera del esquema.
- **Verificación:** con los CSV de ambas temporadas se comprobaron las 12 zonas mapeadas y la escala compartida 0–35%. El navegador mostró los porcentajes (por ejemplo, Restricted Area: 31,3% → 29,6%), el cambio en puntos porcentuales, las categorías fuera del mapa (con `<0.1%` cuando corresponde) y los tres heatmaps dentro del desplegable.

## 2026-12-07 — Storytelling (Paso 7)

- **Plan:** Paso 7.
- **Cambio:** portada (`app/streamlit_app.py`) con la pregunta central, tres cifras de liga leídas de la base y el recorrido con `st.page_link`. Cada página abre con un mensaje calculado con los datos filtrados y una línea de "qué mirar", y cierra con un enlace al paso siguiente. Nueva página `5_Conclusiones.py` (hallazgos, gráfico volumen vs. rendimiento, recomendaciones y límites). Nuevo módulo `app/story.py` con los colores de temporada, la detección de vista de liga y los bloques de texto comunes.
- **Anotaciones:** se probaron cuadros con flecha en los gráficos de las páginas 1, 2, 3 y 5 y se sacaron porque no aportaban; el mensaje queda en el texto de cada página.
- **Colores:** 2004/2024 se definen una sola vez en `story.py`. El gráfico apilado de la página 1 mantiene azul para tiros de 2 y rojo para tiros de 3 (se probó pasarlo a grises y se descartó).
- **Corrección de datos:** el plan decía que el triple de esquina era el tiro más rentable; según la base, en 2024 el aro rinde 1,33 puntos por tiro y el triple de esquina 1,17. Las recomendaciones se escribieron con la cifra correcta.
- **Verificación:** Streamlit AppTest de la portada y las cinco páginas (navegando desde el punto de entrada con `switch_page`) sin excepciones, con y sin filtros (Boston Celtics + 4Q). Las cifras de la portada (39,5%, 11,2%, 54,7%) coinciden con `referencia.md`.

## 2026-12-07 — Se quitan los heatmaps por coordenadas de la página 2

- **Cambio:** se eliminó el desplegable "Ver heatmaps por coordenadas" de `2_Desplazamiento_espacial.py`, junto con la carga de coordenadas que solo usaba esa sección. La página queda con las canchas por sector, el gráfico de cambio y los indicadores.
- **Motivo:** decisión del equipo; el análisis espacial se cuenta con los sectores del ETL.
- **Sin uso desde este cambio:** `app/shot_charts.py` y `load_spatial_coordinates` en `app/data_access.py` (no se borraron).

## 2026-12-07 — Conclusiones sin gráfico

- **Cambio:** se quitó de `5_Conclusiones.py` el gráfico de dispersión "Volumen ganado o perdido vs. rendimiento de cada zona" y su nota. La página queda con hallazgos, recomendaciones y límites en texto. También se quitó de la presentación.
- **Motivo:** decisión del equipo: el gráfico resultaba rebuscado.
