# ETAPA 8: resumen del análisis de datos reales

- Filas leídas: experiments=14, cpu_usage=504, thread_analysis=0, theoretical_performance=66.
- Mediciones exitosas: 14; dimensiones observadas: 2D.
- Políticas observadas: dynamic, static, static1.
- Configuraciones OpenMP con n=1: 12. Media/mediana coinciden con la muestra y no se puede estimar variabilidad ni IC para esas celdas.
- `thread_analysis.csv` no contiene mediciones; no se infieren estados de hilos.
- No hay casos experimentales 3D ni mediciones para 4–36 hilos; se muestran como ausentes, nunca como cero.
- Las eficiencias experimentales superiores a 1 y las diferencias entre `execution_time` y la suma de fases quedan señaladas para diagnóstico; no se interpretan causalmente.
- Las mediciones por CPU lógica son muestras del host durante cada ejecución; no equivalen a actividad de hilos OpenMP.
- `phase_consistency.csv` expone el residuo entre ejecución total y suma de fases; el umbral del 10 % es una alerta de diagnóstico, no un descarte automático.

Observaciones experimentales y limitaciones están separadas de cualquier hipótesis explicativa. Consultar `data_quality.csv`, `incomplete_configurations.csv` y las tablas estadísticas.
