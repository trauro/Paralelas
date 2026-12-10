# ETAPA 2.1: GUÍA RÁPIDA DE INICIO

## 🚀 Inicio Rápido

### Paso 1: Configurar .env

```bash
cp .env.example .env
# Editar .env con credenciales SSH si es necesario
```

### Paso 2: Verificar Conexión SSH

```bash
bash remote.sh setup
bash remote.sh status
```

### Paso 3: Compilar

**Opción A: Compilación Local (Linux)**
```bash
bash build.sh --gcc                 # Compilar con GCC
bash build.sh --clean --test        # Limpiar y ejecutar pruebas
```

**Opción B: Compilación Remota (Servidor)**
```bash
bash remote.sh build                # Compilar en servidor
bash remote.sh pull-results         # Descargar resultados
```

═══════════════════════════════════════════════════════════════════

## 📋 Requisitos Previos

### En Máquina Local (Windows/Linux)
- Bash (Git Bash en Windows)
- SSH cliente
- rsync (para sincronización)
- Acceso SSH a 10.66.66.1

### En Servidor Linux
- GCC / G++ 7.0+
- CMake 3.10+
- Intel ICPX (opcional)
- Espacio disponible en /Datos_2TB/Proyecto/Paralelas final/Paralelas

═══════════════════════════════════════════════════════════════════

## 🔧 Configuración del Archivo .env

```bash
# SSH Connection
SSH_IP=10.66.66.1              # IP del servidor
SSH_USER=rodrigo               # Usuario SSH
SSH_PASSWORD=                  # Contraseña (preferir SSH keys)
REMOTE_PROJECT_PATH="/Datos_2TB/Proyecto/Paralelas final/Paralelas"

# C++ Compilers
CXX_GCC=g++                    # Compilador GCC
CXX_ICPX=icpx                  # Compilador Intel ICPX
CXX_DEFAULT=g++                # Compilador por defecto

# OpenMP (para futuro)
OMP_THREADS=36                 # Threads OpenMP
OMP_PROC_BIND=close            # Vinculación de procesador
OMP_PLACES=cores               # Ubicación de threads

# Benchmark
BENCHMARK_REPETITIONS=3        # Repeticiones
BENCHMARK_WARMUP=1             # Warmup runs

# Build
CMAKE_GENERATOR=Unix\ Makefiles
BUILD_TYPE=Release
PARALLEL_JOBS=18               # Ajustar según disponibilidad
```

═══════════════════════════════════════════════════════════════════

## 🏗️ Build.sh - Opciones Completas

```bash
bash build.sh [OPTIONS]

Opciones:
  -c, --clean      Limpiar directorio build/
  -t, --test       Ejecutar pruebas después de compilar
  -g, --gcc        Usar compilador GCC (default)
  -i, --icpx       Usar compilador Intel ICPX
  -v, --verbose    Salida detallada
  -j, --jobs N     Número de jobs paralelos
  -h, --help       Mostrar ayuda

Ejemplos:
  bash build.sh                     # Compilación simple
  bash build.sh --gcc --jobs 18     # GCC con 18 jobs
  bash build.sh --clean --test      # Limpiar y ejecutar tests
  bash build.sh --icpx --verbose    # Intel ICPX con detalles
```

═══════════════════════════════════════════════════════════════════

## 🌐 Remote.sh - Gestión SSH

```bash
bash remote.sh COMMAND [OPTIONS]

Comandos:
  setup              Inicializar .env desde .env.example
  status             Verificar conectividad SSH
  build [opts]       Compilar remotamente (pasa opciones a build.sh)
  test               Ejecutar pruebas en servidor
  pull-results       Descargar CSVs de resultados
  push-code          Sincronizar código local → remoto
  ssh                Abrir shell SSH interactivo
  info               Mostrar configuración actual

Ejemplos:
  bash remote.sh setup               # Crear .env
  bash remote.sh status              # Verificar conexión
  bash remote.sh build               # Compilar en servidor
  bash remote.sh build --icpx        # Compilar con Intel remoto
  bash remote.sh pull-results        # Descargar datos
  bash remote.sh ssh                 # Shell remoto
```

═══════════════════════════════════════════════════════════════════

## 📊 Validar Mediciones

Después de compilar y ejecutar:

```bash
# Ver resultados 2D
cat build/results/hausdorff_2d_sequential.csv

# Ver resultados 3D
cat build/results/hausdorff_3d_sequential.csv

# Formato esperado:
# timestamp,phase,time_seconds,cpu_time_seconds,peak_rss_mb,current_rss_mb,dataset_width,dataset_height,dataset_depth,hausdorff_distance
# 2026-12-10 15:52:00,complete_run,0.185432,0.182100,45.32,42.15,512,512,1,5
```

═══════════════════════════════════════════════════════════════════

## 🔒 Seguridad SSH

### Opción 1: SSH Keys (Recomendado)

```bash
# Generar claves (si no existen)
ssh-keygen -t rsa -b 4096 -f ~/.ssh/id_rsa

# Copiar clave pública al servidor
ssh-copy-id rodrigo@10.66.66.1

# Usar sin contraseña
bash remote.sh status
```

### Opción 2: SSH con Contraseña

```bash
# Editar .env con SSH_PASSWORD
SSH_PASSWORD="tu_contraseña"

# NOTA: No usar en producción
# NUNCA commitear .env con contraseña
```

═══════════════════════════════════════════════════════════════════

## 📁 Estructura de Directorios

```
Paralelas/
├── src/
│   ├── hausdorff_2d_sequential.cpp
│   ├── hausdorff_3d_sequential.cpp
│   ├── Profiler.h
│   └── BoolVolume.h
│
├── build/              (generado después de compilar)
│   ├── bin/
│   │   ├── hausdorff_2d_seq
│   │   └── hausdorff_3d_seq
│   └── results/
│       ├── hausdorff_2d_sequential.csv
│       └── hausdorff_3d_sequential.csv
│
├── datasets/           (datos de prueba)
├── CMakeLists.txt
├── build.sh            (compilador Linux - NUEVO)
├── remote.sh           (gestor SSH - NUEVO)
├── .env                (configuración local, .gitignored)
├── .env.example        (plantilla)
└── .gitignore
```

═══════════════════════════════════════════════════════════════════

## 🐛 Troubleshooting

### SSH Connection Failed

```bash
# Verificar configuración
bash remote.sh status

# Debug SSH
ssh -vvv rodrigo@10.66.66.1

# Verificar claves SSH
ls ~/.ssh/id_rsa
ssh-add ~/.ssh/id_rsa
```

### Compilador No Encontrado

```bash
# Verificar disponibilidad
which g++
which icpx

# En servidor Linux
ssh rodrigo@10.66.66.1
g++ --version
icpx --version
```

### CMake No Encontrado

```bash
# En servidor Linux
sudo apt-get update
sudo apt-get install cmake  # Debian/Ubuntu
# O
sudo yum install cmake      # RHEL/CentOS
```

### Permisos de Archivo

```bash
# Hacer scripts ejecutables
chmod +x build.sh
chmod +x remote.sh

# En servidor remoto
ssh rodrigo@10.66.66.1
chmod +x build.sh
```

═══════════════════════════════════════════════════════════════════

## 📈 Próximos Pasos

### Después de ETAPA 2.1

1. ✅ Validar compilación en servidor Linux
2. ✅ Confirmar mediciones de ETAPA 2 funcionan
3. ✅ Descargar CSV con resultados

### Preparación para ETAPA 3

1. ⏳ Implementar paralelización OpenMP
2. ⏳ Crear versiones paralelas 2D y 3D
3. ⏳ Comparar rendimiento secuencial vs paralelo

═══════════════════════════════════════════════════════════════════

## 📞 Soporte

Para preguntas o problemas:

1. Revisar ETAPA2_1_MIGRACION_LINUX.md (documentación técnica)
2. Revisar ETAPA2_1_ENTREGA_EJECUTIVA.md (guía completa)
3. Revisar ETAPA2_1_CHECKLIST.md (validación)

═══════════════════════════════════════════════════════════════════

**Estado**: ✅ ETAPA 2.1 Completada  
**Listo para**: ETAPA 3 - OpenMP

═══════════════════════════════════════════════════════════════════
