# Análisis de trazas OpenMP en Paraver

Las trazas completas (`.prv`, `.pcf`, `.row`) se guardan por compilador,
dimensión, dataset, schedule, hilos e ID de experimento bajo `traces/`.
Extrae debe conservar el `.pcf` junto con el `.prv`: sus etiquetas de estados y
eventos son la autoridad para interpretar espera, barreras y llamadas runtime.

## Comparación repetible

1. Abrir cada `.prv` en Paraver y cargar el `.pcf` correspondiente.
2. Mantener el mismo intervalo temporal, zoom y nivel de objeto para las tres
   políticas.
3. En una vista de nivel **thread**, inspeccionar las bandas de estado y los
   eventos OpenMP por `omp_thread_id`. Usar las etiquetas del `.pcf` para
   separar ejecución de trabajo, espera/barrera y otras llamadas runtime.
4. En una vista de nivel **CPU**, inspeccionar la asignación de threads a CPUs
   lógicas y el estado de cada CPU si el trace y el sistema lo registraron.
5. Comparar por separado regiones de trabajo, distribución entre threads,
   barreras/locks y el tiempo total de la traza. Registrar los mismos filtros y
   límites temporales para `static`, `static1` (`schedule(static,1)`) y
   `dynamic`.
6. Exportar una tabla por thread solo cuando el análisis permita seleccionar de
   forma inequívoca los estados. No sumar etiquetas desconocidas ni tratar
   eventos puntuales como intervalos de actividad.

Paraver distingue objetos de **programa** (thread/task) de objetos de
**recursos** (CPU). Por ello un thread OpenMP esperando no implica que su CPU
física esté ociosa; y una CPU sin el thread analizado puede ejecutar otro
proceso o trabajo del sistema. El trace por proceso tampoco equivale a una
captura completa del sistema operativo.

No se incluye un `.cfg` de ventanas predefinido: Paraver no está instalado en
este host y los IDs/etiquetas de eventos deben confirmarse contra el `.pcf`
real de la versión de Extrae antes de guardar filtros o métricas. Esta guía es
el procedimiento común; no afirma que existan trazas ni tiempos extraídos.
