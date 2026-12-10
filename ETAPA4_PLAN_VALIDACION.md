# ETAPA 4: Plan de Validación de Implementaciones OpenMP

**Fecha Inicio**: 2026-12-10  
**Estado**: EN PROGRESO  
**Objetivo**: Validar que las 6 implementaciones paralelas calculan correctamente la distancia de Hausdorff

---

## 🎯 Objetivo Principal

Verificar que todas las 6 implementaciones OpenMP (3 políticas × 2 dimensiones)
producen resultados matemáticamente idénticos a las versiones secuenciales.

---

## 📋 Versiones a Validar

### Versiones 2D (512×512 pixels)

| Versión | Política | Archivo |
|---------|----------|---------|
| Secuencial | N/A | hausdorff_2d_sequential |
| Paralela 1 | schedule(static) | hausdorff_2d_static |
| Paralela 2 | schedule(static,1) | hausdorff_2d_static1 |
| Paralela 3 | schedule(dynamic) | hausdorff_2d_dynamic |

### Versiones 3D (128×128×32 voxels)

| Versión | Política | Archivo |
|---------|----------|---------|
| Secuencial | N/A | hausdorff_3d_sequential |
| Paralela 1 | schedule(static) | hausdorff_3d_static |
| Paralela 2 | schedule(static,1) | hausdorff_3d_static1 |
| Paralela 3 | schedule(dynamic) | hausdorff_3d_dynamic |

---

## 🧪 Estrategia de Validación

### 1. Compilación (Completada)
- [x] Compilar con GCC
- [x] Verificar que todos los 8 ejecutables se generan
- [x] Verificar que están en build-gcc/bin/ o build-icpx/bin/

### 2. Ejecución Secuencial
- [ ] Ejecutar hausdorff_2d_sequential
- [ ] Capturar resultado de distancia Hausdorff
- [ ] Ejecutar hausdorff_3d_sequential
- [ ] Capturar resultado de distancia Hausdorff

### 3. Ejecución Paralela
Para cada versión paralela (6 total):
- [ ] Ejecutar con OMP_NUM_THREADS=1
- [ ] Ejecutar con OMP_NUM_THREADS=2
- [ ] Ejecutar con OMP_NUM_THREADS=4
- [ ] Ejecutar con OMP_NUM_THREADS=8
- [ ] Ejecutar con OMP_NUM_THREADS=18
- [ ] Ejecutar con OMP_NUM_THREADS=36

Total de pruebas: 6 × 6 = 36 ejecuciones paralelas

### 4. Comparación de Resultados
Para cada ejecución paralela:
- [ ] Extraer resultado de distancia Hausdorff
- [ ] Comparar con resultado secuencial usando tolerancia numérica
- [ ] Calcular error absoluto
- [ ] Calcular error relativo
- [ ] Determinar PASS/FAIL

---

## 🔢 Criterios de Validación

### Tolerancias Numéricas

```
Tolerancia Absoluta: 1e-10
Tolerancia Relativa: 1e-9
```

**Criterio de Éxito**:
```
PASS si: (abs_error ≤ 1e-10) O (rel_error ≤ 1e-9)
FAIL si: (abs_error > 1e-10) Y (rel_error > 1e-9)
```

### Verificaciones Adicionales

1. ✓ **No errores de runtime**: Código de retorno = 0
2. ✓ **No race conditions**: Resultados deterministas (misma versión, mismos threads → mismo resultado)
3. ✓ **No errores de memoria**: Sin segmentation faults
4. ✓ **Resultados válidos**: Distancia > 0

---

## 📊 Matriz de Pruebas

```
        static  static,1  dynamic
1 T       ✓        ✓        ✓
2 T       ✓        ✓        ✓
4 T       ✓        ✓        ✓
8 T       ✓        ✓        ✓
18 T      ✓        ✓        ✓
36 T      ✓        ✓        ✓

Total por dimensión: 18 pruebas
Total: 2D + 3D = 36 pruebas paralelas
```

---

## 📁 Archivos de Salida

### CSV de Validación
**Archivo**: `build/results/validation_<fecha>_<pid>.csv`

**Columnas**:
```
experiment_id       - ID único de la prueba
compiler            - GCC
dimension           - 2 o 3
dataset             - "default"
schedule            - static, static,1, dynamic
threads             - 1, 2, 4, 8, 18, 36
sequential_result   - Resultado de versión secuencial
parallel_result     - Resultado de versión paralela
absolute_error      - |parallel - sequential|
relative_error      - |parallel - sequential| / sequential
validation_status   - PASS o FAIL
error_message       - Detalles de error (si aplica)
```

### Informe de Validación
**Archivo**: `ETAPA4_INFORME_VALIDACION.md`

**Contenido**:
- Resumen de pruebas
- Configuraciones correctas
- Configuraciones incorrectas
- Diferencias encontradas
- Posibles causas
- Correcciones realizadas
- Recomendaciones

---

## 🛠️ Herramientas de Validación

### Script Python: validate_implementations.py

**Ubicación**: `scripts/validate_implementations.py`

**Funcionalidad**:
1. Busca ejecutables compilados en build-gcc/bin/ por defecto (`BUILD_DIR=build-icpx` para ICPX)
2. Verifica que están presentes los 8 ejecutables
3. Ejecuta cada versión secuencial una vez
4. Ejecuta cada versión paralela con diferentes thread counts
5. Extrae resultados de salida
6. Compara contra versión secuencial
7. Genera CSV con resultados
8. Imprime resumen de validación

**Uso**:
```bash
python3 scripts/validate_implementations.py
# BUILD_DIR=build-icpx python3 scripts/validate_implementations.py
```

---

## ⏱️ Timeline Esperado

| Fase | Duración |
|------|----------|
| Compilación | ~5-10 minutos |
| Ejecución de pruebas | ~2-3 minutos |
| Análisis de resultados | ~5 minutos |
| Generación de informe | ~10 minutos |
| **TOTAL** | **~22-28 minutos** |

---

## ✅ Checklist de Validación

### Fase 1: Compilación
- [ ] build.sh ejecutado exitosamente
- [ ] build-gcc/bin/ o build-icpx/bin/ contiene 8 ejecutables
- [ ] Todos los ejecutables son funcionales

### Fase 2: Ejecución Secuencial
- [ ] hausdorff_2d_sequential ejecutado
- [ ] hausdorff_3d_sequential ejecutado
- [ ] Ambos retornan código 0

### Fase 3: Ejecución Paralela
- [ ] Todas las 36 pruebas ejecutadas
- [ ] Ningún timeout
- [ ] Ningún error de memoria

### Fase 4: Validación de Resultados
- [ ] CSV generado correctamente
- [ ] Todos los resultados comparados
- [ ] Errores calculados correctamente

### Fase 5: Análisis
- [ ] Informe generado
- [ ] Configuraciones correctas identificadas
- [ ] Problemas documentados

---

## 🚨 Criterios de Fallo

La validación **FALLA** si:

1. ❌ Algún ejecutable no compila
2. ❌ Algún ejecutable retorna código de error
3. ❌ Algún ejecutable genera segmentation fault
4. ❌ Un resultado paralelo difiere del secuencial más de lo tolerado
5. ❌ Se detectan condiciones de carrera (resultados no deterministas)
6. ❌ No se pueden extraer resultados de la salida

---

## 🔄 Acciones Post-Validación

### Si TODAS las pruebas PASAN:
✅ Proceder a ETAPA 5 (Benchmarking)

### Si ALGUNAS pruebas FALLAN:
❌ Investigar causa del fallo
❌ Corregir implementación si es necesario
❌ Recompilar y validar nuevamente

### Si MUCHAS pruebas FALLAN:
❌ Revisar CMakeLists.txt (soporte OpenMP)
❌ Revisar código de implementación paralela
❌ Revisar configuración de compilador

---

## 📌 Notas Importantes

1. **No inventar resultados**: Todos los valores deben provenir de ejecuciones reales
2. **No modificar el algoritmo**: Si hay errores, investigar la causa, no ocultar
3. **Tolerancia justificada**: Las tolerancias numéricas se usan solo para operaciones de punto flotante
4. **Determinismo**: Los resultados deben ser idénticos en múltiples ejecuciones
5. **Sin ETAPA 5**: No proceder a benchmarking si hay errores de validación

---

## 📊 Resumen Esperado

```
╔════════════════════════════════════════════════════╗
║          RESUMEN DE VALIDACIÓN ETAPA 4           ║
╠════════════════════════════════════════════════════╣
║                                                    ║
║  Total de pruebas:        36                      ║
║  Pruebas exitosas (PASS): 36                      ║
║  Pruebas fallidas (FAIL):  0                      ║
║  Tasa de éxito:           100%                    ║
║                                                    ║
║  2D: 18/18 PASS ✅                                ║
║  3D: 18/18 PASS ✅                                ║
║                                                    ║
║  Status: VALIDACIÓN COMPLETADA ✅                ║
║                                                    ║
╚════════════════════════════════════════════════════╝
```

---

**Versión**: 1.0  
**Fecha**: 2026-12-10  
**Estado**: EN EJECUCIÓN
