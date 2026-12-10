# Distancia de Hausdorff con morfología matemática y OpenMP

Proyecto de investigación para comparar implementaciones secuenciales y
paralelas de una distancia de Hausdorff basada en dilataciones morfológicas,
en 2D y 3D. La versión paralela estudia `schedule(static)`,
`schedule(static,1)` y `schedule(dynamic)` con G++ e Intel ICPX.

El proyecto conserva como referencia el código base y parte de los datasets de
[HausdorffDistanceComparison](https://github.com/Oyatsumi/HausdorffDistanceComparison).
Este README describe lo que existe en el repositorio y los resultados
registrados; no afirma que la matriz completa de rendimiento o el profiling
estén terminados.

## Contenido

- [Algoritmo e implementaciones](#algoritmo-e-implementaciones)
- [Hardware, compiladores y dependencias](#hardware-compiladores-y-dependencias)
- [Compilación Linux](#compilación-linux)
- [Datasets y validación](#datasets-y-validación)
- [Configuración y acceso remoto](#configuración-y-acceso-remoto)
- [Control de frecuencia CPU](#control-de-frecuencia-cpu)
- [Metodología de benchmarks](#metodología-de-benchmarks)
- [Profiling con Extrae y Paraver](#profiling-con-extrae-y-paraver)
- [Modelo de Amdahl](#modelo-de-amdahl)
- [Análisis y gráficos](#análisis-y-gráficos)
- [Estado de los resultados y limitaciones](#estado-de-los-resultados-y-limitaciones)
- [Reproducibilidad](#reproducibilidad)

## Algoritmo e implementaciones

Las versiones 2D operan sobre máscaras binarias y las versiones 3D sobre
volúmenes. En el modo de datasets, las imágenes PNG se leen en escala de grises
y los píxeles con valor mayor que cero se convierten en foreground. El
algoritmo expande ambas formas mediante vecindades de 8 píxeles (2D) o 26
voxels (3D), y cuenta iteraciones hasta que cada forma expandida cubre la
forma original contraria. La implementación devuelve esa cuenta como distancia
entera; no es una implementación de distancia euclídea.

Los ejecutables sin argumentos generan entradas sintéticas de 512 x 512 en 2D
y 128 x 128 x 32 en 3D. En modo de benchmark aceptan datasets:

```text
hausdorff_2d_<variant> --benchmark-2d image_a.png image_b.png
hausdorff_3d_<variant> --benchmark-3d slices_a_dir slices_b_dir
```

Los seis ejecutables OpenMP paralelizan bucles de inicialización, dilatación y
comprobación mediante `collapse(2)` o `collapse(3)`; la convergencia externa
continúa siendo secuencial. Las variantes son:

| Sufijo | Política |
|---|---|
| `static` | `schedule(static)` |
| `static1` | `schedule(static,1)` |
| `dynamic` | `schedule(dynamic)` |

El sufijo `static1` identifica la política `static,1`, no una cantidad de
hilos. Los ocho objetivos declarados en [CMakeLists.txt](./CMakeLists.txt)
son:

```text
hausdorff_2d_sequential   hausdorff_2d_static
hausdorff_2d_static1      hausdorff_2d_dynamic
hausdorff_3d_sequential   hausdorff_3d_static
hausdorff_3d_static1      hausdorff_3d_dynamic
```

## Hardware, compiladores y dependencias

El host de referencia es un Intel Xeon E5-2697 v4 de un socket, 18 núcleos
físicos, 36 hilos lógicos y 32 GB de RAM DDR4. Las versiones verificadas en
este entorno fueron:

- G++ 15.2.0 y Intel ICPX 2026.2.0.
- CMake 4.2.3 y GNU Make 4.4.1.
- OpenCV 4.10.0 (`core`, `imgcodecs`).
- GCC enlaza `libgomp`; ICPX enlaza `libiomp5`.

El proyecto requiere C++17, CMake, un compilador con soporte OpenMP y los
paquetes de desarrollo de OpenCV. `CMakeLists.txt` solicita OpenMP y OpenCV;
las versiones instaladas pueden diferir en otros servidores. La configuración
Release añade `-O3 -Wall -Wextra` en compiladores GNU/Intel compatibles (MSVC
usa `/O2 /W4`). No se fija aquí una versión de especificación OpenMP que no
haya sido verificada para cada compilador.

## Compilación Linux

Cada compilador debe usar un directorio CMake independiente. Los ejecutables
se generan en `bin/` dentro de su build:

```bash
cmake -S . -B build-gcc \
  -DCMAKE_CXX_COMPILER=g++ \
  -DCMAKE_BUILD_TYPE=Release
cmake --build build-gcc --parallel 18

cmake -S . -B build-icpx \
  -DCMAKE_CXX_COMPILER=icpx \
  -DCMAKE_CXX_FLAGS=--gcc-install-dir=/usr/lib/gcc/x86_64-linux-gnu/15 \
  -DCMAKE_BUILD_TYPE=Release
cmake --build build-icpx --parallel 18
```

La opción `--gcc-install-dir` resuelve una particularidad observada en este
host: ICPX seleccionaba headers de GCC 16 que no estaban instalados. Ajusta la
ruta al toolchain C++ instalado en otros equipos; no es un requisito universal
de ICPX. No compartas un `CMakeCache.txt` entre compiladores.

También existe [build.sh](./build.sh), que selecciona `build-gcc/` por defecto
o `build-icpx/` mediante `--icpx`:

```bash
bash build.sh --gcc
bash build.sh --icpx
```

El script no carga `.env` y no incorpora la opción `--gcc-install-dir`
específica del host. En este servidor, usa los comandos CMake anteriores para
ICPX si el script no configura correctamente el toolchain. **No uses
`--clean` sin revisar antes el contenido del build seleccionado**: elimina
recursivamente `build-gcc/` o `build-icpx/`, incluidos sus archivos de
resultados. CMake genera targets secuenciales y paralelos, y también crea un
directorio `results/` dentro de cada build.

## Datasets y validación

El runner de benchmarks selecciona 25 pares 2D: cinco resoluciones (64, 128,
256, 512 y 1024) con variantes sin sufijo y `s`, `d`, `w`, `dd`. También
selecciona tres pares de stacks del dataset thresholded BBBC026: A0/A1, C0/C1 y
E0/E1; cada stack configurado consta de 45 slices de 1392 x 1040. Hay datasets
2D mayores en el repositorio, pero no forman parte de la matriz configurada.
El runner comprueba dimensiones, archivos, slices y bytes antes de ejecutar.

Los scripts
[validate_implementations.py](./scripts/validate_implementations.py) y
[validate_implementations.sh](./scripts/validate_implementations.sh) comparan
las distancias paralelas con las secuenciales para entradas sintéticas y
varios conteos de hilos. Guardan ejecuciones de validación con identificadores
únicos bajo `build/results/`; no eliminan CSV existentes. Para usar ICPX, se
puede seleccionar el build con `BUILD_DIR=build-icpx` y el compilador mediante
`VALIDATION_COMPILER=icpx`.

```bash
python3 scripts/validate_implementations.py
# Alternativa Bash:
bash scripts/validate_implementations.sh

# Selección explícita del build ICPX:
BUILD_DIR=build-icpx VALIDATION_COMPILER=icpx \
  python3 scripts/validate_implementations.py
```

Esta comparación no constituye una prueba de ausencia de carreras de datos.
Las implementaciones paralelas dilatan escribiendo en celdas vecinas
compartidas; escrituras concurrentes sobre la misma máscara podrían constituir
una data race de C++. No se modificó aquí la matemática para ocultar ese riesgo.
La exactitud y seguridad concurrente necesitan validación adicional antes de
considerar los resultados científicos concluyentes.

## Configuración y acceso remoto

`scripts/run_benchmarks.py` y `scripts/profile_openmp.py` leen el archivo `.env`
como configuración. Parte de las herramientas auxiliares, como `build.sh`, no
lo carga. `.env.example` es una plantilla; copia y ajusta solo las variables
necesarias, y no publiques ni registres `.env` ni incluyas contraseñas en
comandos o documentación. Se recomienda autenticación SSH mediante llaves.

Variables relevantes:

| Variable | Uso |
|---|---|
| `CXX_DEFAULT`, `CXX_GCC`, `CXX_ICPX` | Selección de toolchain del runner |
| `OMP_THREADS` | Hilos por defecto del profiling; la matriz de benchmarks fija cada valor explícitamente |
| `OMP_PROC_BIND`, `OMP_PLACES` | Afinidad OpenMP; valores de plantilla: `close` y `cores` |
| `BENCHMARK_REPETITIONS`, `BENCHMARK_WARMUP` | Repeticiones y calentamientos del modo completo |
| `BENCHMARK_MAX_SERVER_CPU_PERCENT`, `BENCHMARK_SERVER_IDLE_WAIT_SECONDS` | Puerta opcional de carga previa del servidor |
| `BENCHMARK_TIMEOUT_SECONDS` | Timeout opcional por ejecución |
| `EXTRAE_HOME` | Ubicación de Extrae para profiling |
| `SSH_IP`, `SSH_USER`, `REMOTE_PROJECT_PATH` | Destino de `remote.sh`; configúralos solo en `.env` privado |

Si las variables de repeticiones no están definidas, el runner usa 10
mediciones y 2 calentamientos. Los valores presentes en `.env` prevalecen. Los
hilos del benchmark completo son una matriz fija; `OMP_THREADS` no sustituye
esa matriz.

[remote.sh](./remote.sh) contiene utilidades de conexión y transferencia:

```bash
bash remote.sh status
bash remote.sh ssh
bash remote.sh build --gcc
bash remote.sh pull-results
```

`remote.sh build` invoca `build.sh` en el host remoto. Para ICPX, comprueba
primero si se necesita la configuración de headers indicada en la sección de
compilación. `pull-results` copia `build/results/*`; los CSV de benchmarks y
análisis bajo `results/` requieren una transferencia aparte. `push-code`
excluye `.env`, `.git/` y `build/`, pero no excluye expresamente
`build-gcc/`, `build-icpx/`, `results/` ni los datasets: revisa qué va a
transferir antes de usarlo.

## Control de frecuencia CPU

[scripts/cpu_frequency.py](./scripts/cpu_frequency.py) detecta el driver,
Turbo Boost, governor y las políticas CPUFreq de los 36 CPUs lógicos. Para
aceptar la configuración requiere `intel_cpufreq`, Turbo Boost desactivado,
`scaling_max_freq=2300000` kHz en cada CPU y el governor `performance` donde
esté disponible. Si `performance` no aparece entre los governors soportados, se
conserva el governor actual y se registra su disponibilidad. La herramienta
no toca BIOS ni cambia Hyper-Threading, y no intenta establecer 2.8 GHz.

`scripts/run_all.sh` proporciona los modos coordinados:

```bash
bash scripts/run_all.sh --check
bash scripts/run_all.sh --test --compiler gcc
bash scripts/run_all.sh --full --compiler gcc
bash scripts/run_all.sh --resume
bash scripts/run_all.sh --resume etapa5-gcc-01 --compiler gcc
bash scripts/run_all.sh --plots-only
```

`--check` solo lee y registra el estado; no lo modifica. `--test` ejecuta la
suite Python y un smoke test 2D limitado. `--full` y `--resume` guardan el
estado CPUFreq original, aplican la configuración experimental, la verifican
antes de iniciar el runner y restauran los valores originales al terminar,
fallar o recibir SIGINT/SIGTERM. Si la configuración no se puede aplicar o
verificar, no empieza el benchmark. `--plots-only` no configura CPUFreq.
`--resume` reutiliza el último ID completo guardado, o puede recibir uno
explícito.

Los valores originales se guardan en un archivo de estado único en
`results/`; el CSV [results/cpu_frequency.csv](./results/cpu_frequency.csv)
registra por CPU lógico el driver, governor, límites mínimo/máximo, estado
Turbo, frecuencia observada y fuente de la lectura en cada transición. El
runner añade a cada fila de `experiments.csv` el estado Turbo, el driver,
governor, límite máximo y la fuente de frecuencia. `cpu_frequency_mhz` es una
media de muestras observadas durante el proceso, no una promesa de frecuencia
fija: usa `cpuinfo_cur_freq` si el kernel lo expone y, en su defecto,
`scaling_cur_freq`.

Si el proceso se termina abruptamente con SIGKILL o se pierde alimentación,
el trap del shell no puede restaurar CPUFreq. El archivo de estado permanece
para una restauración manual:

```bash
python3 scripts/cpu_frequency.py --restore \
  --experiment-id ID \
  --state-file results/cpu_frequency_state_ID_TOKEN.json
```

Durante restauración, Turbo se restaura antes de recuperar un límite original
superior a 2.3 GHz. Si el estado original tenía Turbo desactivado y un máximo
configurado superior a 2.3 GHz, se conserva el límite de 2.3 GHz en vez de
intentar escribir una frecuencia mayor con Turbo apagado; esta excepción queda
registrada en `cpu_frequency.csv`.

La comprobación de solo lectura ejecutada el 2026-12-10 registró los 36 CPUs
lógicos con driver `intel_cpufreq`, Turbo Boost desactivado, governor
`performance` y máximo de 2300000 kHz. El governor observado difiere de
`schedutil`, que se indicó como estado anterior; `--check` no modificó la
configuración del host. La observación quedó en
[results/cpu_frequency.csv](./results/cpu_frequency.csv).

## Metodología de benchmarks

El runner [scripts/run_benchmarks.py](./scripts/run_benchmarks.py) se ejecuta
en Linux en el host donde se invoca. No establece SSH ni instala dependencias.
El modo por defecto es un smoke test 2D acotado: usa el dataset `64`, ejecuta
una referencia secuencial y seis combinaciones OpenMP (tres políticas, 1 y 2
hilos), sin calentamientos. La matriz completa requiere `--mode full`.

El modo completo evalúa 1, 2, 4, 6, 8, 12, 16, 18, 24, 32 y 36 hilos por
política y dataset. Hasta 18 se etiquetan como `physical_cores`; 24, 32 y 36
como `logical_threads` (SMT/Hyper-Threading). La etiqueta clasifica el conteo;
la afinidad realmente observada se registra aparte.

Las fases medidas son carga, preparación, cálculo de Hausdorff y tiempo total.
Se registran distancia, dimensiones, elementos, tamaño de entrada, compilador,
commit, timestamp, orden, configuración OpenMP y afinidad. También se miden:

- CPU del proceso como porcentaje de un núcleo; puede superar 100 %.
- Uso del servidor y uso por CPU lógica con muestras de `/proc/stat`; son
  métricas globales y no identifican qué hilo OpenMP ocupó cada CPU.
- RSS actual y pico del proceso, además de memoria global del servidor cuando
  puede obtenerse.
- Frecuencia de CPU cuando el sistema expone una muestra.

El runner establece `OMP_NUM_THREADS`, `OMP_PROC_BIND`, `OMP_PLACES` y
`OMP_DYNAMIC=FALSE`, mide afinidad de workers, registra el orden y puede
esperar a que baje la carga del servidor si se configuró el umbral. El orden
completo ejecuta referencias secuenciales primero y baraja de forma
reproducible las otras configuraciones por ID, compilador y dataset.

La matriz de 28 datasets, 3 políticas, 11 conteos, 10 repeticiones y 2
calentamientos requiere **11 424 ejecuciones por compilador**, incluyendo
calentamientos y referencias secuenciales; ambos compiladores requieren
22 848. Consulta el plan antes de ejecutar:

```bash
python3 scripts/run_benchmarks.py --mode smoke --compiler gcc
python3 scripts/run_benchmarks.py --mode full --compiler gcc --plan-only
```

Solo después de autorizar una ejecución completa:

```bash
python3 scripts/run_benchmarks.py --mode full --compiler gcc \
  --experiment-id etapa5-gcc-01
```

Usa el mismo `--experiment-id` para reanudar; los casos correctos se omiten y
los fallidos se reintentan. Un ID nuevo genera una serie distinta. Los CSV se
anexan sin truncar los anteriores.

Los resultados van a `results/`, independientes de `build/results/`:

- `experiments.csv`: una fila por ejecución, incluidas calentamientos y
  fallos, con las fases, estado, recursos y configuración.
- `cpu_usage.csv`: muestras reales por CPU lógica, vinculadas al caso.
- `cpu_frequency.csv`: estado y observaciones CPUFreq por CPU lógico, más las
  transiciones de configuración/restauración.
- `errors.csv`: detalle de procesos fallidos, carga rechazada o salida
  inválida; se crea cuando hace falta.

Al añadir campos de CPU a un `experiments.csv` histórico, el runner extiende su
cabecera y preserva las filas existentes; los campos que no se midieron en
ejecuciones antiguas quedan vacíos.

Los speedups del runner se basan en tiempos comparables de cálculo, no en
tiempo total:

```text
S(p) = mediana(T_secuencial) / T_cálculo_paralelo(p)
E(p) = S(p) / p
S_OMP(p) = mediana(T_OpenMP(1)) / T_OpenMP(p)
```

Los datos se comparan dentro del mismo compilador y dataset; la carga y la
preparación no se mezclan con el cálculo. La metodología y el esquema completo
están en [ETAPA5_BENCHMARKS.md](./ETAPA5_BENCHMARKS.md).

## Profiling con Extrae y Paraver

La infraestructura está en
[scripts/profile_openmp.py](./scripts/profile_openmp.py) y
[scripts/extrae_openmp.xml.in](./scripts/extrae_openmp.xml.in). Verifica las
herramientas y runtimes antes de intentar trazar:

```bash
python3 scripts/profile_openmp.py --check
```

Extrae, Paraver/wxParaver y `mpi2prv` no están instalados en el entorno
verificado; no hay trazas generadas ni versión efectiva de esas herramientas.
Aunque existen `libgomp` y `libiomp5`, eso no demuestra compatibilidad de cada
runtime con la biblioteca de instrumentación. La compatibilidad con GCC e ICPX
requiere una instalación compatible y un piloto independiente por toolchain.

Con Extrae instalado y `EXTRAE_HOME` configurado, se genera una traza
instrumentada por ejecución, por ejemplo:

```bash
python3 scripts/profile_openmp.py --compiler gcc --dimension 2d \
  --dataset 64 --schedule static --threads 2 --experiment-id etapa6-pilot
```

Las trazas se organizan por compilador, dimensión, dataset, política, hilos e
ID de experimento bajo `traces/`; las rutas existentes no se sobrescriben.
Paraver debe interpretar estados y eventos con el `.pcf` de la traza. Los
hilos esperando, bloqueados o en sincronización no prueban que el núcleo
físico esté ocioso. El procedimiento está en
[ETAPA6_PROFILING.md](./ETAPA6_PROFILING.md) y
[traces/paraver/README.md](./traces/paraver/README.md).

Las ejecuciones instrumentadas son diagnósticas: no se mezclan con los
benchmarks principales ni con sus speedups. `results/thread_analysis.csv`
contiene actualmente solo el encabezado; no se han inventado tiempos activos,
inactivos o de sincronización.

## Modelo de Amdahl

El modelo usado es:

```text
f = T_paralelizable / T_secuencial
S(p) = 1 / ((1 - f) + f/p)
E(p) = S(p) / p
```

El CSV secuencial de la Etapa 2 no conserva tiempos separados de carga,
preparación y cálculo; por eso no permite obtener directamente `f` para esos
datasets. El análisis actual limita la fracción numérica a las mediciones
reales del smoke 2D/64 de Etapa 5 y documenta sus supuestos. El tiempo de
cálculo también incluye control de convergencia secuencial, de modo que usarlo
como fracción paralelizable es optimista.

La ley ideal de Amdahl no modela recursos compartidos, ancho de banda,
frecuencia ni el comportamiento de Hyper-Threading. Las cantidades mayores
que 18 son extrapolaciones algebraicas del mismo modelo, no predicciones
calibradas de SMT. El procedimiento, las comparaciones limitadas y el CSV se
describen en
[ETAPA7_ANALISIS_RENDIMIENTO.md](./ETAPA7_ANALISIS_RENDIMIENTO.md) y
[results/theoretical_performance.csv](./results/theoretical_performance.csv).

## Análisis y gráficos

El análisis reproducible está en
[scripts/plot_stage8.py](./scripts/plot_stage8.py). Las dependencias Python
están enumeradas en [requirements-stage8.txt](./requirements-stage8.txt); se
pueden instalar en un entorno virtual aislado:

```bash
python3 -m venv .venv-stage8
. .venv-stage8/bin/activate
python -m pip install -r requirements-stage8.txt
python scripts/plot_stage8.py
```

El script lee `results/experiments.csv`, `cpu_usage.csv`,
`thread_analysis.csv` y `theoretical_performance.csv`; valida las columnas,
tipos y calidad, conserva ausencias y no imputa ceros. Crea gráficos PNG/PDF,
tablas estadísticas y reportes en `plots/`. Para no sobrescribir esos
resultados, el script requiere `--force` para reemplazarlos.

Las diez figuras cubren tiempo, speedup, eficiencia, RAM, CPU del proceso,
mapa de calor por CPU lógica, carga, comparación 2D/3D, rango físico/SMT y
variabilidad. Se distingue cada compilador y se separa el speedup total del
speedup de cálculo. Las tablas incluyen estadísticas agrupadas, auditoría de
datos, configuraciones incompletas y consistencia de fases. Si hay una sola
repetición, desviación estándar e intervalo de confianza no son estimables.

## Estado de los resultados y limitaciones

Al generar los gráficos, los CSV contenían 14 ejecuciones exitosas: smoke 2D,
dataset `64`, p=1 y p=2, para GCC e ICPX. Había 504 muestras globales de uso
por CPU lógica, 66 filas teóricas y ningún análisis numérico por hilo. No
había mediciones 3D ni muestras repetidas suficientes para inferencia
estadística. El directorio `plots/` contiene diez figuras en PNG y PDF y las
tablas producidas por el análisis. Estos datos describen un piloto, no una
comparación concluyente de políticas ni una evaluación de escalabilidad.

Limitaciones que deben acompañar la interpretación:

- **Corrección concurrente:** las escrituras de dilatación a vecinos
  compartidos pueden presentar data races. Los smoke tests y la comparación
  de distancias no sustituyen análisis de carreras ni una validación amplia.
- **Hardware:** Hyper-Threading comparte recursos físicos; 36 hilos no
  equivalen a 36 núcleos. Carga externa, turbo/frecuencia, afinidad y memoria
  pueden variar entre ejecuciones.
- **Modelo:** Amdahl asume una fracción paralelizable fija y procesadores
  equivalentes; no predice con precisión SMT ni los costes reales de OpenMP.
- **Mediciones:** CPU por lógica es actividad global del sistema, no consumo
  atribuible al programa. La frecuencia y memoria global dependen de la
  disponibilidad de interfaces del host. Una muestra única no permite
  calcular variabilidad o intervalos fiables.
- **Datasets:** el modo completo está configurado para 25 pares 2D hasta
  1024 y tres pares 3D. No representa todos los tamaños ni todos los tipos de
  imágenes posibles.
- **Profiling:** instrumentación añade sobrecarga; sin Extrae/Paraver instalados
  no se han observado estados, esperas, sincronización ni desequilibrio por
  hilo.
- **Resultados actuales:** hay anomalías de comparabilidad entre fase y tiempo
  total en parte de las muestras ICPX, documentadas en los reportes de Etapa
  7–8. No se atribuyen a una causa sin evidencia.

El script de plots y
[ETAPA8_GRAFICOS_Y_ANALISIS.md](./ETAPA8_GRAFICOS_Y_ANALISIS.md) conservan los
detalles de calidad y las observaciones descriptivas. No se afirma causalidad
ni superioridad de un schedule con las muestras actuales.

## Reproducibilidad

Flujo recomendado, ejecutado en el servidor objetivo:

1. Instalar o verificar CMake, Make, un toolchain C++17 con OpenMP y OpenCV
   `core`/`imgcodecs`; no instalar dependencias automáticamente mediante los
   scripts del proyecto.
2. Configurar y compilar GCC e ICPX en `build-gcc/` y `build-icpx/`,
   respectivamente. Verificar los ocho ejecutables en `bin/`.
3. Ejecutar los validadores de implementaciones y conservar su CSV único.
4. Completar primero un smoke test; luego inspeccionar
   `--mode full --plan-only` y obtener autorización antes de iniciar la matriz.
5. Mantener el mismo ID al reanudar, proteger los CSV anteriores y registrar
   el commit, la toolchain y la configuración OpenMP.
6. Instalar Extrae/Paraver solo con autorización, verificar la compatibilidad
   y generar perfiles separados del benchmark.
7. Regenerar el modelo teórico y gráficos a partir de los CSV guardados; no
   completar celdas ausentes con valores simulados.

Scripts y resultados principales:

- [scripts/](./scripts/): ejecución, validación, profiling, modelo, plots y
  pruebas asociadas.
- [results/](./results/): CSV de experimentos, CPU, análisis por hilo y modelo.
- [plots/](./plots/): figuras PNG/PDF y reportes/tablas derivados.
- [traces/](./traces/): destino estructurado de las futuras trazas.
- [ETAPA5_BENCHMARKS.md](./ETAPA5_BENCHMARKS.md),
  [ETAPA6_PROFILING.md](./ETAPA6_PROFILING.md),
  [ETAPA7_ANALISIS_RENDIMIENTO.md](./ETAPA7_ANALISIS_RENDIMIENTO.md) y
  [ETAPA8_GRAFICOS_Y_ANALISIS.md](./ETAPA8_GRAFICOS_Y_ANALISIS.md):
  procedimientos detallados por etapa.
