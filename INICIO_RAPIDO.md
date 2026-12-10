# INICIO RÁPIDO - ETAPA 2

## Archivos Principales

### Código Compilable
- **src/hausdorff_2d_sequential.cpp** - Versión 2D (512×512)
- **src/hausdorff_3d_sequential.cpp** - Versión 3D (128×128×32)
- **src/Profiler.h** - Sistema de mediciones

### Compilación
`ash
mkdir build && cd build
cmake -G "Visual Studio 17 2022" -A x64 ..
cmake --build . --config Release
`

### Ejecución
`ash
./bin/Release/hausdorff_2d_seq
./bin/Release/hausdorff_3d_seq
`

### Resultados
- **build/results/hausdorff_2d_sequential.csv** - Datos 2D
- **build/results/hausdorff_3d_sequential.csv** - Datos 3D

## Documentación Principal

1. **ETAPA2_COMPILACION.md** - Cómo compilar
2. **ETAPA2_RESUMEN.md** - Qué se implementó
3. **ETAPA2_DATOS_GENERADOS.md** - Análisis de datos

## Métricas en CSVs

| Campo | Significado |
|-------|------------|
| timestamp | Cuándo se ejecutó |
| time_seconds | Tiempo total (s) |
| cpu_time_seconds | Tiempo CPU (s) |
| peak_rss_mb | RAM máxima (MB) |
| hausdorff_distance | Distancia Hausdorff |

## Características Verificadas

✓ Código C++17  
✓ Sin OpenMP  
✓ Versiones secuenciales  
✓ Mediciones completas  
✓ CSVs generados  
✓ Compilable  

## Próximo Paso

ETAPA 3: Agregar versiones con OpenMP
