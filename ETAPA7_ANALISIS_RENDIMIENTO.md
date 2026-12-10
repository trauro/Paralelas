# ETAPA 7: modelo teórico y contraste experimental

## Fuentes y alcance de los datos

El análisis usa exclusivamente [los CSV secuenciales de la Etapa 2](./build/results/)
y [los resultados medidos de la Etapa 5](./results/experiments.csv), además de
las fases y regiones OpenMP que aparecen en [el código secuencial](./src/) y
en las implementaciones paralelas.

Las tres ejecuciones guardadas de Etapa 2 corresponden a datos sintéticos:
512 x 512 en 2D y 128 x 128 x 32 en 3D. Su media recalculada directamente del
CSV es 0.184852333 s y 2.841847667 s, respectivamente. El CSV solo tiene una
fila `complete_run` por ejecución; no conserva las medidas de carga,
preparación ni cálculo. El código mide e imprime esas fases, pero no las
escribe como filas separadas. Tampoco se conservó una transcripción de esas
salidas. Por ello no es posible asignar tiempos numéricos de carga/cálculo ni
una fracción paralelizable para esos dos casos de Etapa 2. Los tiempos CPU del
CSV no sustituyen el tiempo de una fase.

En la ruta secuencial predeterminada de Etapa 2, “carga” es generación de
imágenes/esferas sintéticas; no es lectura de imágenes desde disco. En el modo
de dataset real, carga, preparación, cálculo y total sí se miden por separado.

## Estimación de la fracción paralelizable

Para producir valores de Amdahl sin inferir fases ausentes, el modelo numérico
se limita al único dataset real disponible en los resultados de Etapa 5:
2D, dataset `64`, con una medición secuencial exitosa por compilador. Se usa:

`f = mediana(processing_time secuencial) / mediana(execution_time secuencial)`

`execution_time` es el tiempo total de la aplicación medido por el programa;
`processing_time` mide solo el cálculo Hausdorff. El resto del tiempo total se
trata como secuencial para este modelo. Es una **estimación optimista** de la
fracción paralelizable: el tiempo de cálculo también contiene el control
secuencial de convergencia (`while (!grownEnough)`, actualización de `dist` y
reducción/decisión), y no hay una medición separada de ese trabajo serial.

Con los valores guardados:

| Compilador | Total secuencial (s) | Cálculo (s) | f | Tiempo fuera de cálculo (s) |
|---|---:|---:|---:|---:|
| GCC | 0.024643104 | 0.000391345 | 0.015881 | 0.024251759 |
| ICPX | 0.003894717 | 0.000433627 | 0.111338 | 0.003461090 |

El tiempo fuera de cálculo es `execution_time - processing_time`; incluye
carga, preparación y otros costos de la ejecución y no debe interpretarse como
una medición aislada de carga ni como el tiempo estrictamente secuencial real:
el cálculo contiene control secuencial que no se mide por separado. El CSV
Etapa 2 no permite hacer esta misma descomposición para sus datasets sintéticos.

## Ley de Amdahl

Se evalúa:

`S(p) = 1 / ((1-f) + f/p)`

`E(p) = S(p) / p`

La tabla siguiente muestra las 11 cantidades de hilos solicitadas. En este
Xeon, hasta 18 hilos corresponden al máximo de núcleos físicos; 24, 32 y 36
incluyen Hyper-Threading. Los límites de speedup cuando `p` tiende a infinito
son aproximadamente 1.016 para GCC y 1.125 para ICPX bajo estas fracciones.

| p | Clase de hardware | S teórico GCC | E teórica GCC | S teórico ICPX | E teórica ICPX |
|---:|---|---:|---:|---:|---:|
| 1 | físicos | 1.000000 | 1.000000 | 1.000000 | 1.000000 |
| 2 | físicos | 1.008004 | 0.504002 | 1.058950 | 0.529475 |
| 4 | físicos | 1.012054 | 0.253013 | 1.091111 | 0.272778 |
| 6 | físicos | 1.013411 | 0.168902 | 1.102270 | 0.183712 |
| 8 | físicos | 1.014091 | 0.126761 | 1.107935 | 0.138492 |
| 12 | físicos | 1.014772 | 0.084564 | 1.113659 | 0.092805 |
| 16 | físicos | 1.015113 | 0.063445 | 1.116543 | 0.069784 |
| 18 | físicos | 1.015227 | 0.056401 | 1.117508 | 0.062084 |
| 24 | SMT | 1.015454 | 0.042311 | 1.119442 | 0.046643 |
| 32 | SMT | 1.015625 | 0.031738 | 1.120898 | 0.035028 |
| 36 | SMT | 1.015681 | 0.028213 | 1.121384 | 0.031150 |

Hyper-Threading no equivale a duplicar núcleos físicos. La fórmula ideal de
Amdahl asume procesadores equivalentes y trabajo divisible sin contención; no
modela recursos de ejecución compartidos por siblings, ancho de banda de
memoria, frecuencia, afinidad ni costos específicos del runtime. Por ello las
filas SMT son únicamente extrapolaciones algebraicas del mismo `f`, no una
predicción calibrada de rendimiento.

## Comparación experimental

[results/theoretical_performance.csv](./results/theoretical_performance.csv)
contiene el modelo para los tres schedules y cada cantidad de hilos. Se añade
la columna `schedule`, ausente en la lista solicitada, para que las mediciones
de `static`, `static1` (`static,1`) y `dynamic` no queden confundidas.

Las columnas experimentales se calculan con el speedup de **ejecución total**:

`S_exp(p) = mediana(execution_time secuencial) / mediana(execution_time OpenMP(p))`

Así su alcance corresponde al Amdahl de aplicación completa; se dejan vacías
las combinaciones sin observación real. El speedup `speedup` que ya guarda
Etapa 5 usa `processing_time` y es un resultado de cálculo solamente. No se
copia en la columna de speedup total ni se mezcla con carga/preparación.

Para p=2, el speedup ideal es 2 y su eficiencia ideal es 1. La comparación
total guardada produce:

| Compilador | Schedule | S teórico | E teórica | S experimental total | E experimental total |
|---|---|---:|---:|---:|---:|
| GCC | static | 1.008004 | 0.504002 | 5.983063 | 2.991531 |
| GCC | static,1 | 1.008004 | 0.504002 | 6.396005 | 3.198003 |
| GCC | dynamic | 1.008004 | 0.504002 | 2.940826 | 1.470413 |
| ICPX | static | 1.058950 | 0.529475 | 0.047260 | 0.023630 |
| ICPX | static,1 | 1.058950 | 0.529475 | 0.044199 | 0.022100 |
| ICPX | dynamic | 1.058950 | 0.529475 | 0.046361 | 0.023180 |

Estos speedups totales no deben leerse como una aceleración real demostrada:
GCC supera el ideal de 2 por la gran diferencia observada en carga secuencial
frente a las posteriores, mientras ICPX tiene tiempos totales que no concuerdan
con las fases. Se muestran para hacer visible el problema de comparabilidad,
no como evidencia de que una política aceleró o ralentizó el algoritmo.

Solo hay un smoke test por caso y por compilador, para dataset 64 y 1 o 2
hilos; no hay muestras experimentales para 4–36 hilos ni para 2D/3D grandes.
Los speedups del smoke no son evidencia estadística. Además, el orden registrado
ejecutó primero la referencia secuencial. Su carga fue 0.024070 s con GCC y
0.003385 s con ICPX, mientras las filas posteriores tienen cargas de
aproximadamente 0.0023–0.0036 s. Ese desequilibrio y la falta de repeticiones
impiden atribuir las diferencias de tiempo total a una política OpenMP.
En ICPX, los tiempos `execution_time` OpenMP (0.0559–0.0881 s) también son muy
superiores a la suma de carga, preparación y cálculo reportados en esas mismas
filas; se conservan como registrados, pero necesitan diagnóstico antes de
usarlos como evidencia.

Los valores `processing_time` de Etapa 5 sí permiten describir las muestras de
cálculo, sin concluir superioridad:

| Compilador | Schedule | Speedup de cálculo p=1 | Speedup de cálculo p=2 |
|---|---|---:|---:|
| GCC | static | 1.105067 | 0.670302 |
| GCC | static,1 | 0.638187 | 0.378283 |
| GCC | dynamic | 0.351702 | 0.070351 |
| ICPX | static | 0.722900 | 0.252112 |
| ICPX | static,1 | 1.127962 | 0.797315 |
| ICPX | dynamic | 1.170886 | 0.146344 |

Son muestras únicas de 64 x 64; el comportamiento errático y la escala
submilisegundo hacen que el overhead de medición/runtime pueda ser importante.
No hay trazas Extrae/Paraver disponibles para cuantificar espera,
sincronización o desequilibrio. La inicialización, dilatación y comprobación
por píxel aparecen paralelizadas en los fuentes OpenMP; el bucle de convergencia
permanece secuencial. No hay evidencia suficiente para asignar las variaciones
observadas a scheduling, sincronización, desequilibrio, memoria o saturación.

## Reproducibilidad y límites

Regenerar el CSV desde los experimentos ya guardados (no ejecuta benchmarks):

```bash
python3 scripts/theoretical_performance.py
```

El script no reemplaza resultados existentes; para regenerar explícitamente:

```bash
python3 scripts/theoretical_performance.py --force
```

El modelo requiere una referencia secuencial exitosa del mismo compilador,
dimensión y dataset. No rellena combinaciones no medidas. Las conclusiones
cuantitativas se limitan al smoke real 2D/64; para modelar las cargas de Etapa 2
se necesitan nuevas mediciones de fases comparables. No se ejecutó la matriz
completa ni se avanzó a la Etapa 8.
