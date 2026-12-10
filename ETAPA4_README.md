# ETAPA 4: Validación de Implementaciones OpenMP

**Estado**: LISTA PARA EJECUCIÓN  
**Fecha**: 2026-12-10  
**Objetivo**: Validar correctitud matemática de 6 implementaciones paralelas

---

## 🚀 Inicio Rápido

### Paso 1: Esperar Compilación

La compilación de los 8 ejecutables está en progreso:
```bash
# Verificar estado de la compilación GCC (o usar build-icpx/bin/)
ls -la build-gcc/bin/
# Debe mostrar 8 archivos cuando esté completa
```

### Paso 2: Ejecutar Validaciones

Una vez compilados los ejecutables:

**En Windows o cualquier sistema con Python 3.7+**:
```bash
python3 scripts/validate_implementations.py
```

**En Linux (alternativa con Bash)**:
```bash
bash scripts/validate_implementations.sh
```

### Paso 3: Revisar Resultados

```bash
# Localizar el CSV único de esta ejecución
ls -t build/results/validation_*.csv | head -n 1

# Ver resumen al final de la ejecución
# (se imprime automáticamente)
```

---

## 📚 Documentación

### Lectura Obligatoria
1. **ETAPA4_VISION_GENERAL.md** - Leer primero para entender el flujo
2. **ETAPA4_PLAN_VALIDACION.md** - Plan detallado de qué se va a probar

### Lectura Opcional (Referencia)
3. **ETAPA4_FRAMEWORK_VALIDACION.md** - Detalles técnicos del framework

---

## 🎯 Qué se Valida

### Versiones 2D (512×512 pixels)
- hausdorff_2d_static (schedule=static)
- hausdorff_2d_static1 (schedule=static,1)
- hausdorff_2d_dynamic (schedule=dynamic)

**Contra**: hausdorff_2d_sequential (versión secuencial de referencia)

### Versiones 3D (128×128×32 voxels)
- hausdorff_3d_static (schedule=static)
- hausdorff_3d_static1 (schedule=static,1)
- hausdorff_3d_dynamic (schedule=dynamic)

**Contra**: hausdorff_3d_sequential (versión secuencial de referencia)

### Configuraciones de Threads
Cada versión paralela se prueba con:
- OMP_NUM_THREADS=1
- OMP_NUM_THREADS=2
- OMP_NUM_THREADS=4
- OMP_NUM_THREADS=8
- OMP_NUM_THREADS=18
- OMP_NUM_THREADS=36

**Total**: 6 versiones × 6 thread counts × 2 dimensiones = **36 pruebas**

---

## ✅ Criterios de Éxito

### Tolerancias Numéricas

```
Una prueba PASA si:
  (error_absoluto <= 1e-10)  O  (error_relativo <= 1e-9)

Una prueba FALLA si:
  (error_absoluto > 1e-10)  Y  (error_relativo > 1e-9)
```

### Criterios Adicionales
- Código de retorno debe ser 0
- No debe timeout (> 60 segundos)
- Debe encontrar un resultado válido (número positivo)
- No race conditions (resultado determinista)
- Sin errores de memoria

---

## 📊 Resultado Esperado

### Mejor Caso ✅
```
✅ VALIDACIÓN EXITOSA

Total de pruebas:    36
Pruebas exitosas:    36 (100%)
Pruebas fallidas:    0

Status: TODAS LAS VALIDACIONES PASARON
Próximo paso: ETAPA 5 (Benchmarking)
```

### Caso Normal ⚠️
```
⚠️  VALIDACIÓN PARCIAL

Total de pruebas:    36
Pruebas exitosas:    32-35
Pruebas fallidas:    1-4

Acción: Investigar causas de fallos antes de ETAPA 5
```

### Caso Crítico ❌
```
❌ VALIDACIÓN FALLIDA

Total de pruebas:    36
Pruebas exitosas:    < 32
Pruebas fallidas:    > 4

Acción: Revisar CMakeLists.txt o código paralelo
        Recompilar y validar nuevamente
```

---

## 📁 Archivos Generados

### CSV de Validación
**Ruta**: `build/results/validation_<fecha>_<pid>.csv`
Los CSV generados por los ejecutables se aíslan en `build/results/validation_runs/<id>/results/`.

**Contenido**:
- experiment_id: Identificador único (ej: "2D_static_t18")
- compiler: "gcc" o "icpx"
- dimension: 2 o 3
- dataset: "default"
- schedule: "static", "static,1", o "dynamic"
- threads: 1, 2, 4, 8, 18, 36
- sequential_result: Resultado de versión secuencial
- parallel_result: Resultado de versión paralela
- absolute_error: |parallel - sequential|
- relative_error: |parallel - sequential| / sequential
- validation_status: "PASS" o "FAIL"
- error_message: Detalles si falló

### Informe de Validación
**Ruta**: `ETAPA4_INFORME_VALIDACION.md`

**Contenido** (por generar después de validación):
- Resumen ejecutivo
- Resultados por dimensión
- Resultados por política de scheduling
- Resultados por thread count
- Análisis de problemas encontrados
- Recomendaciones para ETAPA 5

---

## 🔧 Troubleshooting

### Problema: "Executable not found"
```
Causa:     Los ejecutables no fueron compilados
Solución:  Verificar build-gcc/bin/ o build-icpx/bin y recompilar si es necesario
           bash build.sh --gcc
```

### Problema: "Could not extract result"
```
Causa:     La salida del ejecutable no contiene el resultado
Solución:  Ejecutar manualmente:
           ./build-gcc/bin/hausdorff_2d_sequential
           Verificar que imprime el resultado esperado
```

### Problema: "Timeout after 60 seconds"
```
Causa:     El ejecutable tarda más de 60 segundos
Posibles:  
  • Deadlock en sincronización OpenMP
  • Bucle infinito
  • Máquina lenta
Solución:  Ejecutar manualmente con strace para diagnosticar
```

### Problema: "Segmentation fault"
```
Causa:     Error de memoria en el código paralelo
Solución:  Compilar con -g -O0 y debuggear con gdb
           gdb ./build-gcc/bin/hausdorff_2d_static
```

---

## 🔄 Comparación de Scripts

### Python vs Bash

| Aspecto | Python | Bash |
|---------|--------|------|
| Requisitos | Python 3.7+ | bash 4.0+, bc |
| Plataforma | Windows, Linux, Mac | Principalmente Linux/Mac |
| Mantenibilidad | Más fácil | Más complejo |
| Velocidad | Comparable | Comparable |
| Recomendado | Windows | Linux |

### Ambos generan idéntico:
- Mismo CSV
- Mismo formato de salida
- Mismo criterio de validación

---

## 📋 Checklist de Ejecución

```
Pre-validación:
  ☐ Compilación completada (8 ejecutables)
  ☐ build-gcc/bin/ o build-icpx/bin/ contiene todos los archivos
  ☐ Python 3.7+ disponible (o Bash 4.0+)

Ejecución:
  ☐ Ejecutar script de validación
  ☐ Esperar a que complete (~2-3 minutos)
  ☐ Revisar salida en consola

Post-validación:
  ☐ CSV único generado en build/results/validation_<fecha>_<pid>.csv
  ☐ Revisar resultados (PASS/FAIL)
  ☐ Generar informe ETAPA4_INFORME_VALIDACION.md
  ☐ Decisión sobre ETAPA 5
```

---

## 🎓 Interpretación de Resultados

### Error absoluto 0.0e+00
```
Significado: Resultados idénticos
Frecuencia: Común
Validez: EXCELENTE
```

### Error absoluto 1.2e-11
```
Significado: Diferencia mínima (< precisión de máquina)
Frecuencia: Normal
Validez: NORMAL (Pasa PASS)
```

### Error absoluto 1.5e-07
```
Significado: Diferencia pequeña pero notable
Validez: Depende del error relativo
  Si rel_err < 1e-9 → PASS
  Si rel_err >= 1e-9 → FAIL
```

### Error absoluto 1e-05
```
Significado: Diferencia significativa
Validez: FALLA (excepto si rel_err < 1e-9)
Acción: Investigar causa
```

---

## 🚀 Próximos Pasos

### Si TODAS las pruebas PASAN (36/36 ✅)
```
1. Revisar CSV
2. Generar informe
3. Proceder a ETAPA 5 (Benchmarking)
```

### Si ALGUNAS pruebas FALLAN
```
1. Identificar patrón:
   ¿Fallan solo con cierta política?
   ¿Fallan solo con cierto thread count?
   ¿Fallan solo en cierta dimensión?

2. Investigar causa en código paralelo

3. Corregir y revalidar

4. Si siguen fallando: Revisar CMakeLists.txt
```

---

## 📞 Información de Referencia

**Versión de CMake**: 3.10+  
**Compilador**: GCC 7.0+ con OpenMP 4.5+  
**OpenMP version**: 4.5+ requerido  
**Sistema**: Windows, Linux, macOS

---

## 📌 Recordatorio Importante

> No avances a ETAPA 5 si existen fallos en validación.
> No modificadores el algoritmo para ocultar errores.
> Los cambios en ETAPA 3 se limitaron únicamente a #pragma omp.
> Todas las pruebas deben ejecutarse contra ejecutables compilados reales.

---

**Versión**: 1.0  
**Fecha**: 2026-12-10  
**Estado**: LISTA PARA EJECUCIÓN

Cuando esté listo para comenzar, ejecute:
```bash
python3 scripts/validate_implementations.py
```
