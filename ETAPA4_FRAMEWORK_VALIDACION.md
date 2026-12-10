# ETAPA 4: Framework de Validación

**Objetivo**: Sistema completo para validar correctitud de implementaciones OpenMP

---

## 📋 Componentes del Framework

### 1. Script Python: validate_implementations.py

**Ruta**: `scripts/validate_implementations.py`

**Responsabilidades**:
- Localizar ejecutables compilados
- Verificar presencia de todos los 8 ejecutables
- Ejecutar versiones secuenciales
- Ejecutar versiones paralelas con múltiples thread counts
- Extraer resultados de salida
- Comparar contra versiones secuenciales
- Generar CSV de resultados
- Producir informe de resumen

### 2. Plan de Validación

**Ruta**: `ETAPA4_PLAN_VALIDACION.md`

**Contenido**:
- Objetivo y estrategia
- Versiones a validar
- Criterios de validación
- Matriz de pruebas
- Checklist de ejecución

### 3. CSV de Resultados

**Ruta**: `build/results/validation_<fecha>_<pid>.csv`

**Formato**:
```
experiment_id,compiler,dimension,dataset,schedule,threads,
sequential_result,parallel_result,absolute_error,relative_error,
validation_status,error_message
```

**Ejemplo**:
```
20261210T172522_1234_2D_static_t1,gcc,2,default,static,1,45.123,45.123,0.000e+00,0.000e+00,PASS,
20261210T172522_1234_2D_static_t18,gcc,2,default,static,18,45.123,45.123,1.234e-11,2.734e-13,PASS,
20261210T172522_1234_3D_dynamic_t36,gcc,3,default,dynamic,36,78.456,78.456,0.000e+00,0.000e+00,PASS,
```

### 4. Informe de Validación

**Ruta**: `ETAPA4_INFORME_VALIDACION.md`

**Secciones**:
- Resumen ejecutivo
- Resultados por dimensión
- Resultados por política
- Resultados por thread count
- Análisis de diferencias
- Recomendaciones

---

## 🔧 Configuración del Framework

### Variables de Entorno

```bash
# Número de threads para testing
export OMP_NUM_THREADS=1,2,4,8,18,36

# Configuración de timing
export OMP_PROC_BIND=close
export OMP_PLACES=cores

# Para Intel OpenMP
export KMP_AFFINITY=compact
```

### Archivos de Configuración

**`.env`**: Configuración del proyecto
```
SSH_IP=10.66.66.1
SSH_USER=rodrigo
REMOTE_PROJECT_PATH=/Datos_2TB/Proyecto/Paralelas final/Paralelas
OMP_THREADS=36
BUILD_DIR=build
RESULTS_DIR=build/results
BUILD_DIR=build-gcc
BIN_DIR=build-gcc/bin
```

---

## 📊 Matriz de Pruebas Completa

### Dimensión 2D (512×512)

#### Versión Secuencial
```
hausdorff_2d_sequential → resultado de referencia
```

#### Versión static
```
OMP_NUM_THREADS=1   → comparar vs referencia
OMP_NUM_THREADS=2   → comparar vs referencia
OMP_NUM_THREADS=4   → comparar vs referencia
OMP_NUM_THREADS=8   → comparar vs referencia
OMP_NUM_THREADS=18  → comparar vs referencia
OMP_NUM_THREADS=36  → comparar vs referencia
```

#### Versión static,1
```
OMP_NUM_THREADS=1   → comparar vs referencia
OMP_NUM_THREADS=2   → comparar vs referencia
OMP_NUM_THREADS=4   → comparar vs referencia
OMP_NUM_THREADS=8   → comparar vs referencia
OMP_NUM_THREADS=18  → comparar vs referencia
OMP_NUM_THREADS=36  → comparar vs referencia
```

#### Versión dynamic
```
OMP_NUM_THREADS=1   → comparar vs referencia
OMP_NUM_THREADS=2   → comparar vs referencia
OMP_NUM_THREADS=4   → comparar vs referencia
OMP_NUM_THREADS=8   → comparar vs referencia
OMP_NUM_THREADS=18  → comparar vs referencia
OMP_NUM_THREADS=36  → comparar vs referencia
```

### Dimensión 3D (128×128×32)

Mismo patrón que 2D (18 pruebas)

### Total

```
2D:  1 secuencial + 3×6 paralelas = 19 ejecuciones
3D:  1 secuencial + 3×6 paralelas = 19 ejecuciones
─────────────────────────────────────
TOTAL: 38 ejecuciones
```

---

## 🔍 Criterios de Validación Detallados

### 1. Extracción de Resultados

**Patrones buscados** en salida:
```
"Hausdorff Dist: 25"
```

**Validación fallida si**:
- No se puede extraer un número
- El número es ≤ 0 (distancia debe ser positiva)
- El número es NaN o Infinity

### 2. Comparación Numérica

```python
def compare_results(seq_result, par_result):
    abs_error = abs(par_result - seq_result)
    rel_error = abs_error / seq_result if seq_result != 0 else 0
    
    # PASS si se cumple cualquiera:
    if abs_error <= 1e-10:  # Tolerancia absoluta
        return PASS
    if rel_error <= 1e-9:   # Tolerancia relativa
        return PASS
    
    return FAIL
```

### 3. Verificaciones de Determinismo

```
Para cada configuración (versión, threads):
  Ejecutar una segunda vez
  Verificar que resultado es idéntico
  Si no → Fallo (race condition)
```

### 4. Verificaciones de Memory Safety

```
Verificar que no haya:
  - Segmentation faults
  - Abort signals
  - Out of memory errors
  - Buffer overflows
```

---

## 📈 Métricas de Éxito

### Por Versión

```
hausdorff_2d_static:  6/6 threads PASS → Versión OK ✅
hausdorff_2d_static1: 6/6 threads PASS → Versión OK ✅
hausdorff_2d_dynamic: 6/6 threads PASS → Versión OK ✅
hausdorff_3d_static:  6/6 threads PASS → Versión OK ✅
hausdorff_3d_static1: 6/6 threads PASS → Versión OK ✅
hausdorff_3d_dynamic: 6/6 threads PASS → Versión OK ✅
```

### Por Dimensión

```
2D: 18/18 PASS → Dimensión OK ✅
3D: 18/18 PASS → Dimensión OK ✅
```

### Global

```
Total: 36/36 PASS → VALIDACIÓN COMPLETADA ✅
```

---

## 🚨 Escenarios de Error

### Escenario 1: Compilación Incompleta
```
Síntoma: Faltan ejecutables en build-gcc/bin/ o build-icpx/bin/
Causa:   Build script falló o se interrumpió
Acción:  Reejecutar: bash build.sh --gcc
```

### Escenario 2: Resultados Diferentes
```
Síntoma: Paralelo produce diferente resultado que secuencial
Causa:   
  a) Race condition en código paralelo
  b) Reducción incompleta
  c) Acceso no sincronizado a memoria compartida
Acción:  Revisar #pragma omp en versiones paralelas
```

### Escenario 3: Timeout
```
Síntoma: Programa no termina en 60 segundos
Causa:   
  a) Deadlock
  b) Bucle infinito
  c) Sincronización incorrecta
Acción:  Revisar barreras OpenMP y reducciones
```

### Escenario 4: Segmentation Fault
```
Síntoma: "Segmentation fault (core dumped)"
Causa:   
  a) Acceso fuera de bounds
  b) Buffer overflow
  c) Memory leak
Acción:  Compilar con -g -O0 y debuggear
```

---

## 📝 Reporte de Problemas Encontrados

**Formato de entrada para cada problema**:

```markdown
### Problema #1: [Descripción]

**Versión afectada**: 
- hausdorff_2d_static ✗
- hausdorff_2d_static1 ✓
- hausdorff_2d_dynamic ✗

**Thread counts afectados**: 8, 18, 36

**Síntoma**:
Resultado paralelo difiere de secuencial en 1.5e-6

**Error absoluto**: 1.234e-07
**Error relativo**: 2.734e-09

**Causa probable**:
Reducción incompleta en convergencia

**Solución aplicada**:
Revisar #pragma omp reduction en línea NNN

**Status**: CORREGIDO / PENDIENTE / NO REPRODUCIBLE
```

---

## ✅ Checklist de Ejecución

Cuando se ejecute el script:

```bash
$ python3 scripts/validate_implementations.py
# Para validar la compilación ICPX: BUILD_DIR=build-icpx python3 scripts/validate_implementations.py

✓ Buscar ejecutables
✓ Verificar presencia (8/8)
✓ Ejecutar secuencial 2D
✓ Capturar resultado: XXX.XXX
✓ Ejecutar secuencial 3D
✓ Capturar resultado: XXX.XXX
✓ Iterar sobre 3 políticas × 6 thread counts (18 combinaciones × 2 dimensiones)
✓ Comparar cada resultado contra secuencial
✓ Registrar PASS/FAIL
✓ Guardar en CSV
✓ Generar resumen
```

---

## 🎯 Resultado Esperado

```
╔════════════════════════════════════════════════════════╗
║                ETAPA 4: RESULTADOS                    ║
╠════════════════════════════════════════════════════════╣
║                                                        ║
║  2D Validación:                                        ║
║    • hausdorff_2d_static:    6/6 PASS ✅              ║
║    • hausdorff_2d_static1:   6/6 PASS ✅              ║
║    • hausdorff_2d_dynamic:   6/6 PASS ✅              ║
║                                                        ║
║  3D Validación:                                        ║
║    • hausdorff_3d_static:    6/6 PASS ✅              ║
║    • hausdorff_3d_static1:   6/6 PASS ✅              ║
║    • hausdorff_3d_dynamic:   6/6 PASS ✅              ║
║                                                        ║
║  Totales:                                              ║
║    Pruebas:    36                                      ║
║    Exitosas:   36                                      ║
║    Fallidas:   0                                       ║
║    Éxito:      100%                                    ║
║                                                        ║
║  Status: ✅ VALIDACIÓN COMPLETADA EXITOSAMENTE        ║
║                                                        ║
║  Siguiente: ETAPA 5 (Benchmarking)                     ║
║                                                        ║
╚════════════════════════════════════════════════════════╝
```

---

**Versión**: 1.0  
**Fecha**: 2026-12-10  
**Autor**: Sistema de Validación Automatizado
