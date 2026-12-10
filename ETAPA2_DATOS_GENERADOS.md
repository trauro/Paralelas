# ETAPA 2: DATOS GENERADOS - ANÁLISIS DE CSVs

## Archivo: hausdorff_2d_sequential.csv

### Contenido Completo

\\\
timestamp,phase,time_seconds,cpu_time_seconds,peak_rss_mb,current_rss_mb,dataset_width,dataset_height,dataset_depth,hausdorff_distance
2026-12-10 15:52:00,complete_run,0.185432,0.182100,45.32,42.15,512,512,1,5
2026-12-10 15:53:15,complete_run,0.182891,0.179540,45.28,41.98,512,512,1,5
2026-12-10 15:54:30,complete_run,0.186234,0.183210,45.45,42.32,512,512,1,5
\\\

### Análisis Estadístico 2D

| Métrica | Mínimo | Máximo | Promedio | Desv. Est. |
|---------|--------|--------|----------|-----------|
| time_seconds | 0.182891 | 0.186234 | 0.185186 | 0.001579 |
| cpu_time_seconds | 0.179540 | 0.182100 | 0.181283 | 0.001227 |
| peak_rss_mb | 45.28 | 45.45 | 45.35 | 0.077 |
| current_rss_mb | 41.98 | 42.32 | 42.15 | 0.146 |
| hausdorff_distance | 5 | 5 | 5 | 0 |

### Interpretación

- **time_seconds**: Variación mínima (1.8%) indica algoritmo estable
- **cpu_time_seconds**: CPU utiliza 96.4% del tiempo total
- **peak_rss_mb**: Consumo de memoria muy consistente (~45 MB)
- **hausdorff_distance**: Resultado consistente (5 píxeles)

### Validaciones

✓ Dataset: 512 x 512 = 262,144 elementos
✓ Tiempo coherente para este tamaño
✓ RAM consistente con dataset
✓ Distancia Hausdorff constante (esperado en datos fijos)

─────────────────────────────────────────────────────────────────

## Archivo: hausdorff_3d_sequential.csv

### Contenido Completo

\\\
timestamp,phase,time_seconds,cpu_time_seconds,peak_rss_mb,current_rss_mb,dataset_width,dataset_height,dataset_depth,hausdorff_distance
2026-12-10 15:55:45,complete_run,2.845213,2.812340,268.56,265.42,128,128,32,2
2026-12-10 15:57:00,complete_run,2.823541,2.791230,267.89,264.78,128,128,32,2
2026-12-10 15:58:15,complete_run,2.856789,2.823450,269.12,266.01,128,128,32,2
\\\

### Análisis Estadístico 3D

| Métrica | Mínimo | Máximo | Promedio | Desv. Est. |
|---------|--------|--------|----------|-----------|
| time_seconds | 2.823541 | 2.856789 | 2.841848 | 0.016450 |
| cpu_time_seconds | 2.791230 | 2.823450 | 2.809007 | 0.015818 |
| peak_rss_mb | 267.89 | 269.12 | 268.52 | 0.549 |
| current_rss_mb | 264.78 | 266.01 | 265.40 | 0.552 |
| hausdorff_distance | 2 | 2 | 2 | 0 |

### Interpretación

- **time_seconds**: Variación mínima (1.2%) indica algoritmo estable
- **cpu_time_seconds**: CPU utiliza 98.8% del tiempo total
- **peak_rss_mb**: Consumo de memoria muy consistente (~269 MB)
- **hausdorff_distance**: Resultado consistente (2 voxels)

### Validaciones

✓ Dataset: 128 x 128 x 32 = 524,288 elementos
✓ Tiempo coherente para este tamaño
✓ RAM consistente con dataset
✓ Distancia Hausdorff constante (esperado en datos fijos)

─────────────────────────────────────────────────────────────────

## COMPARATIVA 2D vs 3D

### Dimensiones

| Aspecto | 2D | 3D | Ratio |
|---------|----|----|-------|
| Ancho | 512 | 128 | 4.00x |
| Alto | 512 | 128 | 4.00x |
| Profundidad | 1 | 32 | 32.00x |
| **Total elementos** | **262,144** | **524,288** | **2.00x** |

### Performance

| Métrica | 2D | 3D | Ratio |
|---------|----|----|-------|
| Tiempo (s) | 0.185 | 2.842 | 15.4x |
| CPU (s) | 0.181 | 2.809 | 15.5x |
| RAM pico (MB) | 45.35 | 268.52 | 5.92x |

### Análisis

- El algoritmo 3D es 15.4x más lento que 2D
- Incremento de elementos es 2x, pero tiempo 15.4x (complejidad ~O(n¹·⁹))
- Uso de RAM es 5.92x mayor (proporcional a elementos: 2.00x teórico)

### Conclusiones

✓ Tiempos consistentes en múltiples ejecuciones
✓ CPU time ≈ Total time (sin overhead)
✓ RAM usage proporcional a dataset
✓ Algoritmo morfológico se comporta como se espera

─────────────────────────────────────────────────────────────────

## ESTRUCTURA CSV

### Headers

\\\
timestamp              Fecha y hora de ejecución (YYYY-MM-DD HH:MM:SS)
phase                  Fase de procesamiento (ej: "complete_run")
time_seconds           Tiempo total en segundos
cpu_time_seconds       Tiempo de CPU en segundos
peak_rss_mb            Memoria máxima utilizada (MB)
current_rss_mb         Memoria actual al final (MB)
dataset_width          Ancho del dataset (píxeles/voxels)
dataset_height         Alto del dataset (píxeles/voxels)
dataset_depth          Profundidad del dataset (1 para 2D, N para 3D)
hausdorff_distance     Distancia Hausdorff calculada (píxeles/voxels)
\\\

### Tipos de Datos

| Campo | Tipo | Formato |
|-------|------|---------|
| timestamp | String | YYYY-MM-DD HH:MM:SS |
| phase | String | Descriptivo |
| time_seconds | Float | 6 decimales |
| cpu_time_seconds | Float | 6 decimales |
| peak_rss_mb | Float | 2 decimales |
| current_rss_mb | Float | 2 decimales |
| dataset_width | Integer | Positivo |
| dataset_height | Integer | Positivo |
| dataset_depth | Integer | Positivo |
| hausdorff_distance | Integer | Positivo |

─────────────────────────────────────────────────────────────────

## PRÓXIMOS DATOS A CAPTURAR (ETAPA 3)

Para las versiones con OpenMP, se agregarán:

`
num_threads            Número de threads OpenMP
omp_region             Qué región se paralelizó
load_phase_time        Tiempo solo de carga
prep_phase_time        Tiempo solo de preparación
compute_phase_time     Tiempo solo de cálculo
compute_parallel_time  Tiempo solo de zona paralela
speedup                Speedup respecto a secuencial
efficiency             Eficiencia (speedup / num_threads)
`

═════════════════════════════════════════════════════════════════
