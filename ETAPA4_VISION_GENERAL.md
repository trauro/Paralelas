# ETAPA 4: Validación de Correctitud - Visión General

**Estado**: EN PROGRESO  
**Fecha Inicio**: 2026-12-10  
**Objetivo**: Verificar que las 6 implementaciones OpenMP calculan correctamente la distancia de Hausdorff

---

## 🎯 Objetivo de ETAPA 4

Validar que todas las 6 implementaciones paralelas (3 políticas × 2 dimensiones) producen 
resultados matemáticamente idénticos a las versiones secuenciales, confirmando:

1. ✓ Correctitud matemática del algoritmo
2. ✓ Ausencia de race conditions
3. ✓ Ausencia de errores de memoria
4. ✓ Determinismo en los resultados
5. ✓ Tolerancia numérica aceptable para operaciones de punto flotante

---

## 📋 Versiones Validadas

### 2D (512×512 pixels)

```
Secuencial:         hausdorff_2d_sequential
Paralelo static:    hausdorff_2d_static
Paralelo static,1:  hausdorff_2d_static1
Paralelo dynamic:   hausdorff_2d_dynamic
```

### 3D (128×128×32 voxels)

```
Secuencial:         hausdorff_3d_sequential
Paralelo static:    hausdorff_3d_static
Paralelo static,1:  hausdorff_3d_static1
Paralelo dynamic:   hausdorff_3d_dynamic
```

**Total**: 8 ejecutables

---

## 🔧 Herramientas de Validación

### 1. Script Python (Recomendado en Windows)

**Ruta**: `scripts/validate_implementations.py`

**Características**:
- Localiza ejecutables en `build-gcc/bin/` por defecto o `build-icpx/bin/` al usar `BUILD_DIR=build-icpx`
- Verifica presencia de todos los 8 ejecutables
- Ejecuta con manejo automático de OMP_NUM_THREADS
- Extrae resultados con múltiples patrones regex
- Calcula errores absolutos y relativos
- Genera CSV estructurado
- Imprime resumen de validación

**Requisitos**:
- Python 3.6+
- Módulos: pathlib, subprocess, csv, re (todos estándar)

**Uso**:
```bash
python3 scripts/validate_implementations.py
```

### 2. Script Bash (Recomendado en Linux)

**Ruta**: `scripts/validate_implementations.sh`

**Características**:
- Compatible con bash de Unix/Linux
- No requiere dependencias externas (solo bc para cálculo de punto flotante)
- Mismo flujo que versión Python
- Genera CSV idéntico
- Resumen al final

**Requisitos**:
- bash 4.0+
- bc (para cálculos)

**Uso**:
```bash
bash scripts/validate_implementations.sh
```

---

## 📊 Matriz de Pruebas

### Configuraciones Testeadas

```
Dimensión: 2D, 3D
Política:  static, static,1, dynamic
Threads:   1, 2, 4, 8, 18, 36

Total: 2 × 3 × 6 = 36 pruebas paralelas
       2 × 1       = 2  pruebas secuenciales
       ─────────────────────
       Total:      38 ejecuciones
```

### Comparaciones

```
Para cada configuración paralela:
  hausdorff_2d_static (t=1)   vs hausdorff_2d_sequential
  hausdorff_2d_static (t=2)   vs hausdorff_2d_sequential
  ... (18 comparaciones para 2D)
  
  hausdorff_3d_static (t=1)   vs hausdorff_3d_sequential
  hausdorff_3d_static (t=2)   vs hausdorff_3d_sequential
  ... (18 comparaciones para 3D)
```

---

## 🔢 Criterios de Validación

### Tolerancias Numéricas

```python
ABSOLUTE_TOLERANCE = 1e-10
RELATIVE_TOLERANCE = 1e-9

# PASS si se cumple CUALQUIERA de estas condiciones:
if abs_error <= 1e-10:        # Tolerancia absoluta
    return PASS
if rel_error <= 1e-9:         # Tolerancia relativa
    return PASS
return FAIL
```

**Justificación**:
- Tolerancia absoluta (1e-10): Captura diferencias numéricas en aritmética de punto flotante
- Tolerancia relativa (1e-9): Captura imprecisiones relativas en operaciones acumulativas
- AND lógico entre tolerancias: Requiere que se cumpla al menos una para pasar

### Criterios Adicionales

1. **Código de retorno**: Debe ser 0
2. **Timeout**: No debe exceder 60 segundos por ejecución
3. **Extracción de resultado**: Debe encontrar un número positivo válido
4. **Determinismo**: Mismo resultado en múltiples ejecuciones (si se prueba)
5. **Memory safety**: Sin segmentation faults, buffer overflows, etc.

---

## 📁 Archivos de Salida

### CSV de Resultados

**Archivo**: `build/results/validation_<fecha>_<pid>.csv`

**Columnas**:
```
experiment_id       Identificador único (ej: "2D_static_t18")
compiler            "gcc" o "icpx"
dimension           2 o 3
dataset             "default" (para datos estándar)
schedule            "static", "static,1", "dynamic"
threads             1, 2, 4, 8, 18, 36
sequential_result   Resultado de versión secuencial (ej: 45.123456)
parallel_result     Resultado de versión paralela (ej: 45.123456)
absolute_error      |parallel - sequential|
relative_error      |parallel - sequential| / sequential
validation_status   "PASS" o "FAIL"
error_message       Detalles si falló (vacío si pasó)
```

**Ejemplo de fila**:
```
2D_static_t18,gcc,2,default,static,18,45.123456,45.123456,0.0e+00,0.0e+00,PASS,
3D_dynamic_t36,gcc,3,default,dynamic,36,78.456789,78.456789,1.2e-11,1.5e-13,PASS,
2D_static1_t8,gcc,2,default,static,1,45.123456,45.123450,6.0e-06,1.3e-07,FAIL,Diferencia excede tolerancia
```

---

## 🚀 Procedimiento de Ejecución

### Paso 1: Verificar Compilación

```bash
ls -la build-gcc/bin/hausdorff_*
# Debe mostrar 8 archivos
```

### Paso 2: Ejecutar Validación (Python)

```bash
cd /ruta/al/proyecto
python3 scripts/validate_implementations.py
```

O (Bash):

```bash
bash scripts/validate_implementations.sh
```

### Paso 3: Revisar Resultados

```bash
# Ver CSV
ls -t build/results/validation_*.csv | head -n 1

# Contar passed/failed
grep "PASS" build/results/validation_*.csv | wc -l
grep "FAIL" build/results/validation_*.csv | wc -l
```

### Paso 4: Generar Informe

Basándose en los resultados del CSV, generar:

```
ETAPA4_INFORME_VALIDACION.md
```

Con secciones:
- Resumen ejecutivo
- Resultados por dimensión
- Resultados por política
- Resultados por thread count
- Análisis de problemas
- Recomendaciones

---

## ✅ Escenarios de Éxito

### Validación COMPLETA
```
✅ PASS: 36/36 (100%)

Significado:
  Todas las versiones paralelas son matemáticamente correctas
  Todos los scheduling funcionan correctamente
  No hay race conditions
  Próximo paso: ETAPA 5 (Benchmarking)
```

### Validación PARCIAL (algunos fallos)
```
⚠️  PASS: 32/36 (89%)
    FAIL: 4/36  (11%)

Significado:
  Algunas configuraciones fallan
  Puede haber problema con:
    - Política específica (ej: solo dynamic falla)
    - Thread count específico (ej: solo 36 threads)
    - Dimensión específica (ej: solo 3D)
  Acción: Investigar causas antes de ETAPA 5
```

### Validación FALLIDA
```
❌ PASS: 0/36 (0%)
   FAIL: 36/36 (100%)

Significado:
  Compilación incompleta o incorrecta
  Ejecutables no funcionales
  Acción: Revisar CMakeLists.txt y recompilar
```

---

## 🔍 Interpretación de Resultados

### Error Absoluto ≈ 0
```
0.0e+00 → Resultados idénticos (excelente)
1.2e-11 → Diferencia en precisión de máquina (normal)
```

### Error Relativo ≈ 0
```
0.0e+00 → Resultados idénticos
1.5e-13 → Diferencia negligible (normal)
```

### Diferencias VÁLIDAS (PASS)
```
Causas aceptables:
  • Acumulación de errores de punto flotante
  • Reorden de operaciones en paralelo
  • Redondeo diferente entre threads
```

### Diferencias INVÁLIDAS (FAIL)
```
Causas de preocupación:
  • abs_error > 1e-10 Y rel_error > 1e-9
  • Diferencia correlacionada con thread count
  • Diferencia solo en política específica
  • Resultado inconsistente en múltiples ejecuciones
```

---

## 📌 Notas Importantes

### ✓ PERMITIDO

- Pequeñas diferencias numéricas (< 1e-10 absoluto)
- Variación en tiempo de ejecución
- Cambios en orden de operaciones
- Diferentes distribuciones de trabajo entre threads

### ✗ NO PERMITIDO

- Resultado completamente diferente
- Resultado no determinista
- Codigo de retorno != 0
- Segmentation fault o crash
- Timeout

---

## 🎯 Próximos Pasos

### Si TODAS las pruebas PASAN
```
✅ Proceder a ETAPA 5 (Benchmarking)
   - Medir tiempos de ejecución
   - Comparar overhead de scheduling
   - Generar gráficas de scalability
```

### Si ALGUNAS pruebas FALLAN
```
⚠️  Investigar causas
    1. ¿Qué configuración falla?
       - ¿Política específica?
       - ¿Thread count específico?
       - ¿Dimensión específica?
    
    2. ¿Qué indica el error?
       - Revisión de código paralelo
       - Verificación de reducciones
       - Búsqueda de race conditions
    
    3. Corregir y revalidar
```

---

## 📊 Resumen del Flujo de ETAPA 4

```
START
  ↓
Verificar compilación (8 ejecutables)
  ├─ ✅ OK → Continuar
  └─ ❌ No → Recompilar
  ↓
Ejecutar validaciones (38 ejecuciones)
  ├─ 2 secuenciales (1x2D + 1x3D)
  └─ 36 paralelas (3 políticas × 6 threads × 2 dimensiones)
  ↓
Comparar resultados contra secuencial
  ├─ Calcular error absoluto
  ├─ Calcular error relativo
  └─ Determinar PASS/FAIL
  ↓
Generar CSV con resultados
  ↓
Generar informe de validación
  ↓
DECISIÓN:
  ├─ ✅ 36/36 PASS → ETAPA 5
  ├─ ⚠️  Algunos FAIL → Investigar
  └─ ❌ Muchos FAIL → Revisar código
  ↓
END
```

---

## 📞 Soporte

Si encuentra problemas:

1. **Verificar compilación**:
   ```bash
   file build-gcc/bin/hausdorff_*
   ldd build-gcc/bin/hausdorff_2d_sequential  # En Linux
   ```

2. **Ejecutar manual**:
   ```bash
   ./build-gcc/bin/hausdorff_2d_sequential
   export OMP_NUM_THREADS=4
   ./build-gcc/bin/hausdorff_2d_static
   ```

3. **Revisar logs**:
   ```bash
   ./build-gcc/bin/hausdorff_2d_static 2>&1 | tee debug.log
   ```

4. **Debuggear con gdb** (si falla):
   ```bash
   gdb ./build-gcc/bin/hausdorff_2d_static
   ```

---

**Versión**: 1.0  
**Fecha**: 2026-12-10  
**Estado**: LISTO PARA EJECUCIÓN
