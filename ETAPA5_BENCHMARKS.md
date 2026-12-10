# ETAPA 5: ejecución y registro de experimentos

## Alcance actual

`scripts/run_benchmarks.py` ejecuta experimentos en Linux sobre el host donde
se invoca. No usa SSH ni instala dependencias. El modo predeterminado es un
smoke test limitado; la matriz completa requiere `--mode full`.

Los ocho ejecutables aceptan entrada real:

- 2D: `--benchmark-2d image_a.png image_b.png`
- 3D: `--benchmark-3d slices_a_dir slices_b_dir`

La carga de PNG escala de grises se mide por separado. La preparación convierte
cada píxel no cero en foreground (`pixel > 0`) y el tiempo de Hausdorff se mide
aparte. Las rutinas matemáticas existentes no se modificaron.

## Datasets

El modo completo selecciona 28 datasets:

- 25 pares 2D, con tamaños 64, 128, 256, 512 y 1024; cada tamaño tiene las
  variantes de directorio sin sufijo y con `s`, `d`, `w` y `dd`.
- Tres pares 3D thresholded de BBBC026: A0/A1, C0/C1 y E0/E1. Cada stack
  disponible contiene 45 slices de 1392 x 1040.

Se excluyen los datasets 2D mayores a 1024 y los stacks no seleccionados. El
runner comprueba archivos, resolución, cantidad de slices y bytes de entrada.

## Configuración

El archivo `.env` se lee como datos; no se ejecuta como código shell. Se usan:

- `CXX_DEFAULT`, `CXX_GCC`, `CXX_ICPX`: compilador predeterminado y nombres de
  compilador.
- `BENCHMARK_REPETITIONS`, `BENCHMARK_WARMUP`: repeticiones y calentamientos.
- `OMP_PROC_BIND`, `OMP_PLACES`: política de afinidad.
- Opcionales: `BENCHMARK_MAX_SERVER_CPU_PERCENT` y
  `BENCHMARK_SERVER_IDLE_WAIT_SECONDS` habilitan una puerta de carga del
  servidor; `BENCHMARK_TIMEOUT_SECONDS` limita cada proceso.

Los valores de hilos vienen de la matriz solicitada:
`1, 2, 4, 6, 8, 12, 16, 18, 24, 32, 36`. Hasta 18 se etiqueta como uso de
núcleos físicos; 24, 32 y 36 como uso de hilos lógicos.

Antes de ejecutar una configuración experimental, el runner comprueba
CPUFreq: driver `intel_cpufreq`, 36 CPUs lógicos online, Turbo Boost
desactivado y `scaling_max_freq=2300000` kHz en todas las políticas. Se fija
`performance` cuando está disponible; si no está soportado, se registra el
governor existente. El límite se mantiene en 2.3 GHz; el código no intenta
forzar 2.8 GHz.

La orquestación nueva está en `scripts/run_all.sh` y el control del sistema en
`scripts/cpu_frequency.py`. `--check` es de solo lectura; `--test` ejecuta la
suite Python y un smoke test acotado; `--full` y `--resume` capturan el estado
actual, aplican y validan CPUFreq antes de iniciar benchmarks y restauran el
estado original al finalizar o fallar. Si el estado original tenía Turbo
desactivado y un máximo configurado superior a 2.3 GHz, la restauración limita
el máximo a 2.3 GHz en vez de escribir un límite mayor con Turbo apagado; se
anota en `cpu_frequency.csv`. Un fallo de configuración aborta el runner. Una
terminación no capturable como SIGKILL requiere restaurar usando el archivo de
estado conservado en `results/`.

## Compilación independiente

```bash
cmake -S . -B build-gcc -DCMAKE_CXX_COMPILER=g++ -DCMAKE_BUILD_TYPE=Release
cmake --build build-gcc --parallel 18
```

En este host, ICPX seleccionaba GCC 16 aunque solo están instalados los headers
de C++ de GCC 15. La configuración verificada usa explícitamente el toolchain
disponible:

```bash
cmake -S . -B build-icpx -DCMAKE_CXX_COMPILER=icpx \
  -DCMAKE_CXX_FLAGS=--gcc-install-dir=/usr/lib/gcc/x86_64-linux-gnu/15 \
  -DCMAKE_BUILD_TYPE=Release
cmake --build build-icpx --parallel 18
```

Los dos directorios conservan cachés CMake independientes. CMake vincula
OpenCV `core`/`imgcodecs` a los ocho objetivos y OpenMP a los seis paralelos.

## Ejecución y reanudación

Smoke test (modo predeterminado, dataset 2D `64`, sin calentamientos, una
medición por caso):

```bash
python3 scripts/run_benchmarks.py --mode smoke
```

Se puede escoger otro par 2D para un piloto acotado y añadir un timeout:

```bash
python3 scripts/run_benchmarks.py --mode smoke --smoke-dataset 1024 \
  --timeout-seconds 30 --compiler gcc --experiment-id pilot-1024-gcc
```

Consultar el tamaño de la matriz sin ejecutarla:

```bash
python3 scripts/run_benchmarks.py --mode full --plan-only
```

Solo después de autorizar la matriz completa:

```bash
python3 scripts/run_benchmarks.py --mode full --compiler gcc \
  --experiment-id etapa5-gcc-01
```

Para reanudar, se reutiliza el mismo `--experiment-id`. Las ejecuciones
correctas se omiten; los casos fallidos se vuelven a intentar. Un ID nuevo
genera otra serie, y los CSV se anexan sin truncar resultados anteriores.

Con 28 datasets, 3 políticas OpenMP, 11 cantidades de hilos, 10 repeticiones y
2 calentamientos, son **11 424 ejecuciones por compilador**: 9 240 paralelas
medidas, 1 848 calentamientos paralelos, 280 referencias secuenciales medidas
y 56 calentamientos secuenciales. Usar ambos compiladores duplica el total a
22 848.

## Resultados CSV

Los archivos se crean en `results/`:

- `experiments.csv`: una fila por ejecución, incluidos calentamientos y fallos.
  Registra ID/caso, fecha UTC, commit, compilador, dataset y dimensiones,
  elementos y bytes, política, hilos, repetición, tiempos, distancia,
  recursos, configuración OpenMP, afinidad observada, orden y speedups.
  También registra Turbo Boost, driver, governor, máximo de CPUFreq y fuente
  de la muestra de frecuencia. Al migrar un CSV antiguo, el runner conserva
  sus filas y extiende la cabecera; datos históricos no medidos quedan vacíos.
- `cpu_usage.csv`: muestras observadas por procesador lógico, asociadas al ID
  del experimento/caso. No contiene porcentajes sintetizados.
- `cpu_frequency.csv`: observaciones por CPU lógico de estado Turbo, driver,
  governor, límites de frecuencia, lectura actual y su fuente, etiquetadas
  por evento e identificador de experimento.
- `errors.csv`: se crea al primer proceso fallido, puerta de carga rechazada o
  salida sin métricas válidas.

`processing_time` se utiliza para speedup y eficiencia, evitando mezclar carga
o preparación con el cálculo:

- `speedup = mediana(T_secuencial) / processing_time`.
- `efficiency = speedup / threads`.
- `openmp_speedup = mediana(T_OpenMP(1)) / processing_time`, dentro de la
  misma política de scheduling.

El uso de CPU del proceso se expresa como porcentaje de un núcleo (100 % =
un núcleo ocupado); el uso del servidor es una métrica global distinta. El
RSS pico del proceso procede del recurso del proceso hijo. CPU global por
procesador lógico se calcula con deltas reales de `/proc/stat`; frecuencia y
memoria global se dejan vacías cuando el host no proporciona la muestra.
`cpu_frequency_mhz` es una media de muestras reales durante la ejecución; no
demuestra que la frecuencia permanezca fija. Se prefiere `cpuinfo_cur_freq` y
se usa `scaling_cur_freq` como respaldo, con la fuente registrada por separado.
`affinity_verified` indica si se observaron hilos trabajadores y sus máscaras
coincidieron con los grupos de siblings de núcleos; `not_observed` no equivale
a afinidad verificada.

## Validación efectuada y límites

- Los ocho objetivos compilaron con GCC y con ICPX en sus builds separados.
- Se ejecutó el smoke test 2D `64` con ambas toolchains; las siete distancias
  observadas por compilador coincidieron (`4`). El smoke no valida todos los
  datasets ni constituye una comparación de rendimiento estadística.
- Los tres schedules OpenMP 3D también se probaron con una fixture temporal de
  una slice enlazada desde el dataset real; los tres terminaron con la misma
  distancia que la referencia secuencial. No se ejecutó el stack 3D completo.
- Los CSV de `build/results/` no se usan como destino del runner; los nuevos
  resultados se escriben en `results/`.
- El smoke de 64 x 64 es demasiado pequeño para extrapolar una duración total
  defendible, en especial para los stacks 3D de 65 145 600 voxels. La duración
  de la matriz queda pendiente de pilotos representativos 2D/3D; no se inventa
  una estimación.
- Las versiones OpenMP existentes escriben vecinos compartidos durante la
  dilatación. No se alteró ese algoritmo, pero los posibles data races deben
  resolverse o caracterizarse antes de tratar la matriz como evidencia
  científica concluyente.
