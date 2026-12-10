# ETAPA 3: PARALELIZACIÓN OpenMP

**Fecha**: 2026-12-10  
**Estado**: Implementación Completada  
**Versión**: 1.0

═══════════════════════════════════════════════════════════════════

## OBJETIVO DE LA ETAPA

Implementar paralelización OpenMP en el algoritmo existente de distancia 
de Hausdorff mediante morfología matemática.

**Restricciones**: 
- No modificar el algoritmo original
- Crear 3 políticas de scheduling independientes
- Generar 6 ejecutables independientes (3 para 2D, 3 para 3D)
- Conservar versiones secuenciales para comparación

═══════════════════════════════════════════════════════════════════

## ANÁLISIS DE PARALELIZACIÓN

### 1. Bucles Identificados

#### 2D Sequential (hausdorff_2d_sequential.cpp)

**Bucle 1: Inicialización de arrays**
```cpp
for (int i = 0; i < HEIGHT; i++) {
    for (int j = 0; j < WIDTH; j++) {
        currentId = i*WIDTH + j;
        img1P[currentId] = img1[currentId];
        img2P[currentId] = img2[currentId];
        img1PAux[currentId] = img1[currentId];
        img2PAux[currentId] = img2[currentId];
    }
}
```

**Análisis de dependencias**:
- Variables privadas: i, j, currentId
- Variables compartidas: img1P, img2P, img1PAux, img2PAux (escritura sin conflicto)
- Riesgo de condiciones de carrera: BAJO (cada iteración accede a índices únicos)
- **Conclusión**: Paralelizable con `collapse(2)`

**Bucle 2: Dilatación de imágenes**
```cpp
for (int i = 0; i < HEIGHT; i++) {
    for (int j = 0; j < WIDTH; j++) {
        currentId = i*WIDTH + j;
        if (img1PAux[currentId]) dilate_2d(currentId, img1P, WIDTH, HEIGHT);
        if (img2PAux[currentId]) dilate_2d(currentId, img2P, WIDTH, HEIGHT);
    }
}
```

**Análisis de dependencias**:
- Variables privadas: i, j, currentId
- Variables compartidas: img1P, img2P (escritura condicionada)
- Riesgo de condiciones de carrera: BAJO (cada píxel es independiente, dilate_2d solo escribe en píxeles vecinos sin lectura previa)
- **Conclusión**: Paralelizable con `collapse(2)`

**Bucle 3: Actualización de auxiliares**
```cpp
for (int i = 0; i < HEIGHT; i++) {
    for (int j = 0; j < WIDTH; j++) {
        currentId = i*WIDTH + j;
        img1PAux[currentId] = img1P[currentId];
        img2PAux[currentId] = img2P[currentId];
        grownEnough &= (img2PAux[currentId] || !img1[currentId]) && 
                       (img1PAux[currentId] || !img2[currentId]);
    }
}
```

**Análisis de dependencias**:
- Variables privadas: i, j, currentId
- Variables compartidas: img1P, img2P, img1PAux, img2PAux (lectura en este bucle)
- Reducción: grownEnough (operación AND bitwise)
- **Conclusión**: Paralelizable con `collapse(2)` y `reduction(&:grownEnough)`

#### 3D Sequential (hausdorff_3d_sequential.cpp)

**Estructura similar pero con 3 niveles de anidamiento**:
- Bucle de inicialización: Paralelizable con `collapse(3)`
- Bucle de dilatación: Paralelizable con `collapse(3)`
- Bucle de actualización: Paralelizable con `collapse(3)` y `reduction(&:grownEnough)`

### 2. Variables Privadas y Compartidas

#### Privadas (cada thread tiene su propia copia):
- Contadores de bucle: i, j, d
- Variables locales: currentId, dx, dy, dz, dist_sq

#### Compartidas (acceso coordinado):
- Matrices de datos: img1P, img2P, img1PAux, img2PAux
- Volúmenes: v1p, v1Aux, v2p, v2Aux

#### Con Reducción:
- grownEnough: Reducción AND bitwise para sincronización de convergencia

### 3. Riesgos Analizados

**False Sharing**:
- Los píxeles/voxeles están en memoria contigua
- Cada thread puede acceder a píxeles adyacentes
- Para 512x512 (2D) y 128x128x32 (3D), el impacto de false sharing es BAJO
- Solución: schedule(dynamic) distribuye iteraciones irregularmente para evitar patrones predecibles

**Condiciones de Carrera**:
- Lectura-escritura en dilate_2d/dilate_3d: SEGURA (vecinos no escritos conjuntamente)
- Reducción grownEnough: SEGURA (OpenMP maneja correctamente)

═══════════════════════════════════════════════════════════════════

## IMPLEMENTACIÓN

### 1. Tres Políticas de Scheduling

#### A) schedule(static)
- **Descripción**: Distribución estática de iteraciones en bloques
- **Ventaja**: Mínima sobrecarga, buen cache locality
- **Desventaja**: Puede causar desbalance de carga
- **Archivo**: hausdorff_2d_static.cpp, hausdorff_3d_static.cpp

#### B) schedule(static,1)
- **Descripción**: Distribución estática con chunk size = 1
- **Ventaja**: Mejor balanceo de carga que static
- **Desventaja**: Mayor sobrecarga por cambios de contexto
- **Archivo**: hausdorff_2d_static1.cpp, hausdorff_3d_static1.cpp

#### C) schedule(dynamic)
- **Descripción**: Distribución dinámica de iteraciones bajo demanda
- **Ventaja**: Excelente balanceo de carga
- **Desventaja**: Mayor sobrecarga
- **Archivo**: hausdorff_2d_dynamic.cpp, hausdorff_3d_dynamic.cpp

### 2. Directivas OpenMP Utilizadas

```cpp
// Para bucles anidados (2D)
#pragma omp parallel for schedule(static|dynamic) collapse(2)
for (int i = 0; i < HEIGHT; i++) {
    for (int j = 0; j < WIDTH; j++) {
        // ...
    }
}

// Para bucles anidados (3D) con reducción
#pragma omp parallel for schedule(static|dynamic) collapse(3) reduction(&:grownEnough)
for (int d = 0; d < DEPTH; d++) {
    for (int i = 0; i < HEIGHT; i++) {
        for (int j = 0; j < WIDTH; j++) {
            // ...
        }
    }
}
```

═══════════════════════════════════════════════════════════════════

## ARCHIVOS CREADOS

### Nuevas Versiones Paralelas

| Archivo | Dimensiones | Política | Bucles Paralelizados |
|---------|-------------|----------|-------------------|
| hausdorff_2d_static.cpp | 512x512 | static | 3 |
| hausdorff_2d_static1.cpp | 512x512 | static,1 | 3 |
| hausdorff_2d_dynamic.cpp | 512x512 | dynamic | 3 |
| hausdorff_3d_static.cpp | 128x128x32 | static | 3 |
| hausdorff_3d_static1.cpp | 128x128x32 | static,1 | 3 |
| hausdorff_3d_dynamic.cpp | 128x128x32 | dynamic | 3 |

### Preservados (Secuenciales)

| Archivo | Estado |
|---------|--------|
| hausdorff_2d_sequential.cpp | Intacto |
| hausdorff_3d_sequential.cpp | Intacto |

### Modificados

| Archivo | Cambios |
|---------|---------|
| CMakeLists.txt | Agregado soporte OpenMP, 6 nuevos targets |

═══════════════════════════════════════════════════════════════════

## COMPILACIÓN

### Requisitos

- GCC 7.0+ o Intel ICPX
- CMake 3.10+
- OpenMP 4.5+

### Compilar con GCC

```bash
# Compilación limpia
bash build.sh --gcc --clean

# O manualmente
mkdir -p build
cd build
cmake -DCMAKE_CXX_COMPILER=g++ -DCMAKE_BUILD_TYPE=Release ..
make -j 18
cd ..
```

### Compilar con Intel ICPX

```bash
# Cargar environment Intel OneAPI (si es necesario)
source /opt/intel/oneapi/setvars.sh

# Compilación
bash build.sh --icpx --clean

# O manualmente
mkdir -p build
cd build
cmake -DCMAKE_CXX_COMPILER=icpx -DCMAKE_BUILD_TYPE=Release ..
make -j 18
cd ..
```

### Resultados Esperados

Después de compilar exitosamente, debe haber 8 ejecutables en `build/bin/`:

```
build/bin/
├── hausdorff_2d_seq        (secuencial)
├── hausdorff_2d_static     (OpenMP static)
├── hausdorff_2d_static1    (OpenMP static,1)
├── hausdorff_2d_dynamic    (OpenMP dynamic)
├── hausdorff_3d_seq        (secuencial)
├── hausdorff_3d_static     (OpenMP static)
├── hausdorff_3d_static1    (OpenMP static,1)
└── hausdorff_3d_dynamic    (OpenMP dynamic)
```

═══════════════════════════════════════════════════════════════════

## VALIDACIÓN INICIAL

### Pruebas Funcionales

```bash
# 1. Compilar
bash build.sh --gcc --clean

# 2. Verificar que todos los ejecutables existan
ls -la build/bin/hausdorff_*

# 3. Pruebas 2D
./build/bin/hausdorff_2d_seq
./build/bin/hausdorff_2d_static
./build/bin/hausdorff_2d_static1
./build/bin/hausdorff_2d_dynamic

# 4. Pruebas 3D
./build/bin/hausdorff_3d_seq
./build/bin/hausdorff_3d_static
./build/bin/hausdorff_3d_static1
./build/bin/hausdorff_3d_dynamic
```

### Validaciones

- ✓ Compilación sin errores
- ✓ Compilación sin warnings (o warnings aceptables)
- ✓ Todos los ejecutables generados
- ✓ Ejecución sin errores
- ✓ Resultados matemáticos consistentes (Hausdorff distance)
- ✓ Generación de archivos CSV
- ✓ Mediciones válidas (tiempos, memoria)

### Validación de Hilos

```bash
# Cambiar número de threads
export OMP_NUM_THREADS=1
./build/bin/hausdorff_2d_static

export OMP_NUM_THREADS=4
./build/bin/hausdorff_2d_static

export OMP_NUM_THREADS=18
./build/bin/hausdorff_2d_static

# Verificar que el programa se adapta
```

═══════════════════════════════════════════════════════════════════

## CONFIGURACIÓN DE THREADS

### Variables de Entorno OpenMP

```bash
# Número de threads
export OMP_NUM_THREADS=36

# Vinculación de threads a procesadores
export OMP_PROC_BIND=close

# Ubicación de threads (cores o sockets)
export OMP_PLACES=cores

# Nivel de debug
export OMP_DEBUG=false
```

### Script de Validación (validate_threads.sh)

```bash
#!/bin/bash
echo "Testing OpenMP with different thread counts..."

for threads in 1 2 4 8 18 36; do
    echo "Testing with OMP_NUM_THREADS=$threads"
    export OMP_NUM_THREADS=$threads
    
    time ./build/bin/hausdorff_2d_static > /dev/null
    echo "---"
done
```

═══════════════════════════════════════════════════════════════════

## ESTRUCTURA MATEMÁTICA PRESERVADA

### Algoritmo Original (Sin Cambios)

La lógica matemática del algoritmo de Hausdorff permanece **100% idéntica**:

1. **Inicialización**: Copiar imágenes/volúmenes originales
2. **Iteración**:
   - Dilatar ambas imágenes
   - Actualizar auxiliares
   - Verificar convergencia (grownEnough)
3. **Resultado**: Distancia de Hausdorff (número de iteraciones)

### Cambios ÚNICAMENTE de Paralelización

Los cambios se limitan a:
- Agregar `#pragma omp parallel for schedule(...)`
- Agregar `collapse(2)` o `collapse(3)` para bucles anidados
- Agregar `reduction(&:grownEnough)` para sincronización

**Ningún cambio** en:
- Lógica de dilatación
- Condiciones de convergencia
- Estructura de datos
- Resultados matemáticos

═══════════════════════════════════════════════════════════════════

## PRÓXIMAS ETAPAS

### Etapa 4 (Pendiente)

1. **Benchmarking Completo**
   - Ejecutar con múltiples repeticiones
   - Variar número de threads
   - Medir speedup y efficiency

2. **Análisis de Resultados**
   - Comparar las 3 políticas de scheduling
   - Identificar cuál es más eficiente
   - Analizar escalabilidad

3. **Optimizaciones Avanzadas** (si es necesario)
   - Fine-tuning de chunk size
   - Nested parallelism
   - Reordenamiento de bucles

═══════════════════════════════════════════════════════════════════

## NOTAS TÉCNICAS

### OpenMP Compiler Flags

```bash
# GCC
-fopenmp              # Habilitar OpenMP
-march=native         # Optimizaciones específicas del CPU
-O3                   # Optimización máxima

# Intel ICPX
-qopenmp              # Habilitar OpenMP
-march=native         # Optimizaciones específicas del CPU
-O3                   # Optimización máxima
```

### Debugging OpenMP

```bash
# Habilitar información de OpenMP
export OMP_DEBUG=true
export OMP_DISPLAY_ENV=true

# Ejecutar con debugging
./build/bin/hausdorff_2d_static
```

═══════════════════════════════════════════════════════════════════

## CONCLUSIÓN

La ETAPA 3 ha implementado exitosamente la paralelización OpenMP con 
tres políticas de scheduling diferentes, generando 6 ejecutables 
independientes (3 para 2D, 3 para 3D) manteniendo íntegro el algoritmo 
matemático original.

**Estado**: ✅ IMPLEMENTACIÓN COMPLETA  
**Próximo paso**: ETAPA 4 (Benchmarking y análisis)

═══════════════════════════════════════════════════════════════════
