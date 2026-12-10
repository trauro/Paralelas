# ETAPA 8: gráficos y análisis de resultados

## Reproducir

Las bibliotecas de graficación se declaran en
[requirements-stage8.txt](./requirements-stage8.txt). Configuración aislada:

```bash
python3 -m venv .venv-stage8
. .venv-stage8/bin/activate
python -m pip install -r requirements-stage8.txt
python scripts/plot_stage8.py
```

El script lee exclusivamente los cuatro CSV de `results/`, no ejecuta
benchmarks, conserva los valores faltantes y se detiene si falta algún archivo
o columna requerida. No reemplaza figuras existentes salvo con `--force`:

```bash
python scripts/plot_stage8.py --force
```

Se usaron Pandas, NumPy, Matplotlib y Seaborn en un virtualenv fuera del
Python global durante esta generación.

## Gráficos y tablas

`plots/` contiene diez figuras, cada una exportada a PNG y PDF:

1. `01_tiempo_ejecucion_vs_hilos`
2. `02_speedup_vs_hilos`
3. `03_eficiencia_vs_hilos`
4. `04_memoria_ram_vs_hilos`
5. `05_uso_cpu_proceso_vs_hilos`
6. `06_mapa_calor_cpu_logica`
7. `07_tiempo_carga_vs_hilos`
8. `08_comparacion_2d_vs_3d`
9. `09_escalabilidad_fisica_vs_hyperthreading`
10. `10_variabilidad_entre_repeticiones`

Las figuras distinguen GCC de ICPX. Los gráficos de speedup/eficiencia separan
la aplicación completa de la fase de cálculo: la primera se compara con el
speedup teórico de Amdahl y el ideal; la segunda usa el campo `speedup` del
runner, definido sobre `processing_time`. La curva teórica no representa datos
medidos. En el gráfico 2D/3D, 3D se indica como no disponible; no se dibuja un
cero ni se crean observaciones.

Tablas y auditoría:

- `plots/statistics_summary.csv`: media, mediana, desviación estándar muestral,
  mínimo, máximo e IC del 95 % por compilador, dimensión, dataset, resolución,
  política e hilos. El intervalo usa la distribución t de Student para los
  grados de libertad tabulados y aproximación normal para muestras mayores;
  con `n<2` deja desviación e intervalo vacíos.
- `plots/cpu_usage_statistics.csv`: estadísticas por configuración y CPU
  lógica.
- `plots/data_quality.csv`: validaciones de tipos, unidades, rangos,
  duplicados, matriz incompleta y datos faltantes.
- `plots/missing_values.csv`: faltantes por columna, sin imputación.
- `plots/incomplete_configurations.csv`: combinaciones de política/hilos no
  ejecutadas.
- `plots/phase_consistency.csv`: suma de fases frente a tiempo total y residuo.
- `plots/analysis_summary.md`: resumen generado por el script.

## Observaciones de estos datos

- Se leyeron 14 ejecuciones exitosas: todas son 2D, dataset `64`, en GCC e
  ICPX. Hay una referencia secuencial y seis combinaciones OpenMP por
  compilador: tres políticas en p=1 y p=2. No hay observaciones 3D ni para
  p=4–36.
- `cpu_usage.csv` aporta 504 muestras: 36 CPUs lógicas por cada una de las 14
  ejecuciones. Son medidas globales del servidor por CPU lógica; no identifican
  qué hilo OpenMP produjo la actividad. El CPU del proceso es otra métrica:
  está expresado como porcentaje de un núcleo y puede superar 100 %.
- `thread_analysis.csv` solo tiene encabezado. No se grafican tiempo activo,
  espera ni sincronización por hilo.
- No se detectaron configuraciones duplicadas, timestamps inválidos,
  dimensiones incoherentes, tiempos negativos ni porcentajes de CPU lógica
  fuera de 0–100 %. La matriz solicitada está incompleta en 54 celdas para los
  casos observados (27 por compilador). Hay 54 speedups experimentales vacíos
  en la tabla teórica; se mantienen vacíos.
- Cada configuración tiene `n=1`. Por ello media y mediana son el único valor,
  pero desviación estándar e intervalos de confianza no son estimables y quedan
  vacíos. El gráfico de variabilidad muestra observaciones puntuales, no
  dispersión inferida.
- El RSS pico observado está entre 63.070 y 71.332 MB. `current_ram_mb` está
  ausente en las 14 ejecuciones; se usa RSS pico y no se sustituye el faltante.
- Las cargas registradas van de 0.002296 a 0.024070 s. Los tiempos totales
  van de 0.003748 a 0.088118 s. Seis filas ICPX tienen un residuo
  `|execution_time − suma de fases|` superior al 10 % del total; quedan
  señaladas en `phase_consistency.csv` para diagnóstico. El 10 % es una alerta
  de revisión, no una regla que invalide o descarte automáticamente datos.
- En las muestras de cálculo p=2, GCC registró `static` 0.000584 s,
  `static,1` 0.001035 s y `dynamic` 0.005563 s; ICPX registró
  `static` 0.001720 s, `static,1` 0.000544 s y `dynamic` 0.002963 s. Son
  observaciones únicas y de duración submilisegundo; no bastan para declarar
  una política superior ni atribuir causas.
- La gráfica física/SMT separa el límite de 18 núcleos físicos de los hilos
  lógicos. No existen mediciones más allá de p=2; las curvas entre 4 y 36 son
  referencias teóricas, no escalabilidad observada. No se puede evaluar
  saturación o el efecto experimental de Hyper-Threading.

Las diferencias observadas son descriptivas. Sobrecarga, caché, frecuencia,
memoria, sincronización y desequilibrio son hipótesis posibles, no conclusiones
causales de este conjunto de datos.
