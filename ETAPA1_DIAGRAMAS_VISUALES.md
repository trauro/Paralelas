# DIAGRAMA DE FLUJO - ALGORITMO HAUSDORFF MORPHOLOGY

```
┌─────────────────────────────────────────┐
│   INICIO: Cargar imagen 1 y imagen 2   │
└──────────────────┬──────────────────────┘
                   │
         ┌─────────▼─────────┐
         │  INICIALIZACIÓN   │  ◄─── BUCLE 1 (100% paralelizable)
         │  Copiar imágenes  │        2 iteraciones anidadas
         │  en buffers       │        Sin dependencias
         └─────────┬─────────┘        
                   │                   
        ┌──────────▼───────────┐       
        │  While (!grownEnough)│       
        │  ┌──────────────────┐│       
        │  │  DILATACIÓN      ││  ◄─── BUCLE 2 (⚠️ RACE CONDITION)
        │  │  Para cada pixel:││        2-3 iteraciones anidadas
        │  │  - Marcar vecino ││        PROBLEMA: Escrituras conflictivas
        │  │    arriba        ││        SOLUCIÓN: Buffer temporal
        │  │  - Marcar vecino ││
        │  │    abajo         ││
        │  │  - Marcar vecino ││
        │  │    izq/der       ││
        │  │  - Marcar diag   ││
        │  └──────────────────┘│       
        │  ┌──────────────────┐│       
        │  │  ACTUALIZACIÓN   ││  ◄─── BUCLE 3 (100% paralelizable)
        │  │  Para cada pixel:││        2-3 iteraciones anidadas
        │  │  - Copiar estado ││        reduction(&:grownEnough)
        │  │  - Verificar si  ││
        │  │    convergió     ││
        │  └──────────────────┘│       
        │  - Incrementar       │       
        │    distancia = dist +1│       
        └──────────┬───────────┘       
                   │                   
        ┌──────────▼─────────┐        
        │  Liberar memoria   │        
        └──────────┬─────────┘        
                   │                   
        ┌──────────▼──────────────────┐
        │ RESULTADO: distancia Hausdorff
        └───────────────────────────────┘
```

## DETALLE: PROBLEMA DE RACE CONDITION

```
Escenario con 2 threads paralelos:

Thread A: procesa píxel (5,5)         Thread B: procesa píxel (5,6)
│                                     │
├─ dilate(currentId=(5*WIDTH+5))     ├─ dilate(currentId=(5*WIDTH+6))
│                                     │
├─ ESCRIBE imgP[id+1] = true ◄───────┼─ ESCRIBE imgP[id-1] = true
│  (posición (5,6))                  │  (posición (5,5))
│                                     │
├─ ESCRIBE imgP[id-1] = true ◄───────┼─ ESCRIBE imgP[id+1] = true
│  (posición (5,4))                  │  (posición (5,7))
│                                     │
└─ ESCRIBE imgP[id+WIDTH] = true ◄──┼─ ESCRIBE imgP[id+WIDTH] = true
   (posición (6,5))                   │  (posición (6,6))
                                      │
              COLISIÓN EN (5,5) Y (5,6)!
              Ambos threads escriben simultáneamente.
```

## SOLUCIÓN: BUFFER TEMPORAL

```
Iteración k del while loop:

ANTES (con race condition):
  for (cada píxel)
    dilate(píxel, imgP_actual)   ◄─── Escribe directamente

DESPUÉS (con buffer temporal):
  
  1. Copiar: imgP_tmp = imgP_aux (lectura segura)
  
  2. #pragma omp parallel for
     for (cada píxel)
       dilate(píxel, imgP_tmp)    ◄─── Escribe en temporal
  
  3. #pragma omp barrier             (Sincronización)
  
  4. Copiar: imgP = imgP_tmp         (Lectura completa)

Ventaja: Máximo paralelismo sin conflictos
Costo: Memoria 2x (aceptable: ~130-134 MB)
```

## COMPARACIÓN DE POLÍTICAS DE SCHEDULING

```
schedule(static)              schedule(static,1)         schedule(dynamic)
├─ Bloque: N/P elementos      ├─ Bloque: 1 elemento      ├─ Bloque: dinámico
├─ Asignación: Pre-time       ├─ Asignación: Pre-time    ├─ Asignación: Runtime
├─ Overhead: Bajo             ├─ Overhead: Medio-Alto    ├─ Overhead: Alto
├─ Balance: Bueno (uniforme)  ├─ Balance: Perfecto       ├─ Balance: Óptimo (variable)
└─ Mejor si: Carga uniforme   └─ Mejor si: Desconocida   └─ Mejor si: Carga dinámica

   Esperado en nuestro caso:
   - static: 95% (carga uniforme)
   - dynamic: 90% (menos overhead que esperado)
   - static,1: 85% (overhead de granularidad fina)
```

---

## ARQUITECTURA DE SOLUCIÓN

```
VERSIÓN SECUENCIAL (Baseline)
├─ hausdorff_2d_sequential
└─ hausdorff_3d_sequential

VERSIONES PARALELAS 2D
├─ hausdorff_2d_static
├─ hausdorff_2d_static1
└─ hausdorff_2d_dynamic

VERSIONES PARALELAS 3D
├─ hausdorff_3d_static
├─ hausdorff_3d_static1
└─ hausdorff_3d_dynamic

CONFIGURACIÓN OPENMP (variables de entorno)
├─ OMP_NUM_THREADS = 1, 2, 4, 6, 8, 12, 16, 18, 24, 32, 36
├─ OMP_PROC_BIND = true (afinidad)
└─ OMP_PLACES = cores (máximo paralelismo)

ANÁLISIS DE RESULTADOS
├─ CSV: experiments.csv (todos los resultados)
├─ Gráficos: speedup, eficiencia, escalabilidad
├─ Trazas: Extrae/Paraver (distribución de trabajo)
└─ Reporte: Comparación de políticas
```

