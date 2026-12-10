# ETAPA 6: profiling OpenMP con Extrae y Paraver

## Verificación en este host

Host verificado: Intel Xeon E5-2697 v4, 36 CPUs lógicas. `.env` especifica
GCC por omisión, ICPX alternativo, `OMP_THREADS=36`, `OMP_PROC_BIND=close` y
`OMP_PLACES=cores`.

Extrae, Paraver/wxParaver y `mpi2prv` no están instalados ni en `PATH`; por
tanto no se pudo identificar una versión ni generar/abrir una traza. No se
instaló ningún paquete. El host sí tiene las bibliotecas de ejecución `libgomp`
y `libiomp5`; también están presentes libxml2, libunwind, zlib y MPI
(Open MPI 5.0.10; `mpicc`, `mpicxx` y `mpirun`). No se encontró PAPI ni la
biblioteca compartida BFD. La presencia de bibliotecas de ejecución no confirma
que estén disponibles los encabezados de desarrollo requeridos.

Los ejecutables de GCC enlazan `libgomp`; los de ICPX enlazan `libiomp5` (la
dependencia transitiva `libgomp` también aparece en el binario ICPX). CMake
compiló ambos toolchains, pero esto no demuestra compatibilidad de Extrae. La
documentación de Extrae declara soporte GNU e Intel cuando se construye con
`--enable-openmp-gnu` y `--enable-openmp-intel`. La compatibilidad efectiva de
cada biblioteca de instrumentación requiere verificar el paquete instalado y
una traza de prueba por toolchain. Sin Extrae no se puede completar esa
verificación.

Dependencias: Extrae necesita una distribución compatible de su biblioteca de
instrumentación, configuración XML mediante libxml2, `mpi2prv` para combinar
trazas y el runtime OpenMP objetivo. Su guía de instalación documenta MPI y
PAPI como entradas necesarias al configurar/construir Extrae. MPI está
disponible en este host; PAPI no se encontró, por lo que la construcción local
de Extrae queda bloqueada hasta resolver esa dependencia. libunwind se usa para
callstacks; BFD/elfutils pueden traducir direcciones. Esta plantilla desactiva
contadores y callstacks para reducir sobrecarga, pero desactivar contadores al
ejecutar no elimina el requisito de PAPI al construir Extrae. Las esperas/locks
se instrumentan, lo que añade sobrecarga propia. Confirmar las dependencias de
desarrollo y opciones exactas para la distribución elegida antes de instalarla.

## Archivos y ejecución

- [scripts/profile_openmp.py](./scripts/profile_openmp.py): verificación de
  herramientas y generación de una traza por invocación.
- [scripts/extrae_openmp.xml.in](./scripts/extrae_openmp.xml.in): plantilla
  Extrae para OpenMP, pthread locks y salida Paraver.
- [traces/paraver/README.md](./traces/paraver/README.md): procedimiento común
  de comparación de timelines e interpretación de objetos thread/CPU.
- [results/thread_analysis.csv](./results/thread_analysis.csv): esquema
  requerido; actualmente solo tiene encabezado, no métricas inventadas.

Sin modificar el entorno, el diagnóstico se repite con:

```bash
python3 scripts/profile_openmp.py --check
```

Después de instalar Extrae/Paraver con autorización y configurar `EXTRAE_HOME`
en `.env`, el script admite una configuración por invocación:

```bash
python3 scripts/profile_openmp.py --compiler gcc --dimension 2d \
  --dataset 64 --schedule static --threads 2 --experiment-id etapa6-pilot
python3 scripts/profile_openmp.py --compiler gcc --dimension 2d \
  --dataset 64 --schedule static1 --threads 2 --experiment-id etapa6-pilot
python3 scripts/profile_openmp.py --compiler gcc --dimension 2d \
  --dataset 64 --schedule dynamic --threads 2 --experiment-id etapa6-pilot
```

El número de hilos por omisión, afinidad y lugares se leen de `.env`; `--threads`
permite fijar la configuración que se compara. Para ICPX se cambia
`--compiler icpx`. Cada invocación crea un directorio irrepetible:

`traces/<compiler>/<dimension>/<dataset>/<schedule>/<N>threads/<experiment_id>/<run_id>/`

El directorio contiene la XML renderizada, stdout/stderr, manifest y, cuando
Extrae produce sus intermedios y `mpi2prv` termina bien, los archivos `.prv`,
`.pcf` y `.row`. Si el directorio ya existe, no se sobrescribe. La ejecución
usa el modo `--benchmark-*`, que no escribe los CSV heredados.

## Lectura y métricas

Extrae captura eventos OpenMP y puede recoger locks; Paraver ofrece trazas con
registros de estados, eventos puntuales y relaciones. La guía de
[Paraver](https://tools.bsc.es/paraver/tool_structure) explica que los estados
no tienen semántica universal: se deben interpretar con las etiquetas del
`.pcf` generado junto a la traza.

- Un estado del thread indica actividad/espera de ese thread; no prueba que el
  núcleo físico esté ocioso.
- La utilización de CPUs lógicas requiere inspeccionar la vista de recursos y
  los datos de ubicación temporal de threads. Una traza solo del proceso no
  revela todo el trabajo ajeno al proceso en el servidor.
- Barreras, locks y espera del runtime deben separarse por las categorías que
  realmente estén presentes en el `.pcf`. Si no hay una categoría explícita, no
  se asigna un tiempo numérico de sincronización.
- El equilibrio de carga se compara entre threads dentro del mismo intervalo y
  región; la política y los hilos se obtienen del manifiesto del directorio.

No hay un extractor numérico automatizado para `thread_analysis.csv` porque
Paraver/Extrae están ausentes y sus eventos no se pueden validar. Por ahora el
CSV queda header-only. No escribir `execution_time`, `active_time`, `idle_time`
ni `synchronization_time` a partir de estimaciones visuales.

Los tiempos y métricas de una traza instrumentada son diagnósticos y **no se
usan** en `results/experiments.csv` ni para calcular el speedup principal. Se
debe comparar después con la ejecución sin instrumentación y reportar la
sobrecarga; aún no puede cuantificarse en este host.

Referencias oficiales:

- [Extrae quick start](https://tools.bsc.es/doc/html/extrae/quick-guide.html)
- [Extrae XML configuration](https://tools.bsc.es/doc/html/extrae/xml.html)
- [Extrae build/install options](https://tools.bsc.es/doc/html/extrae/configure-installation.html)
- [Paraver trace record structure](https://tools.bsc.es/paraver/tool_structure)
