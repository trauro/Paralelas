#!/usr/bin/env python3
"""
ETAPA 4: Validación de Implementaciones OpenMP
Verifica que las 6 implementaciones paralelas calculan correctamente
la distancia de Hausdorff comparándolas con las versiones secuenciales.
"""

import os
import sys
import subprocess
import csv
from pathlib import Path
from dataclasses import dataclass
from typing import List, Tuple, Optional
import re
from datetime import datetime

# Configuration
PROJECT_ROOT = Path(__file__).parent.parent
RESULTS_DIR = PROJECT_ROOT / "build" / "results"
BUILD_DIR = Path(os.environ.get("BUILD_DIR", "build-gcc"))
if not BUILD_DIR.is_absolute():
    BUILD_DIR = PROJECT_ROOT / BUILD_DIR
BUILD_BIN_DIR = BUILD_DIR / "bin"
RUN_ID = f"{datetime.now():%Y%m%dT%H%M%S}_{os.getpid()}"
RUN_WORK_DIR = RESULTS_DIR / "validation_runs" / RUN_ID
OUTPUT_FILE = RESULTS_DIR / f"validation_{RUN_ID}.csv"
COMPILER = os.environ.get(
    "VALIDATION_COMPILER",
    "icpx" if "icpx" in BUILD_DIR.name.lower() else "gcc",
)

# Tolerance for floating point comparisons
ABSOLUTE_TOLERANCE = 1e-10
RELATIVE_TOLERANCE = 1e-9


@dataclass
class ExecutableInfo:
    """Information about an executable"""
    name: str
    dimension: int  # 2 or 3
    schedule: str  # "sequential", "static", "static,1", "dynamic"
    is_parallel: bool
    path: Optional[Path]

    @property
    def is_sequential(self) -> bool:
        return not self.is_parallel


@dataclass
class ValidationResult:
    """Result of a single validation test"""
    experiment_id: str
    compiler: str
    dimension: int
    dataset: str
    schedule: str
    threads: int
    sequential_result: Optional[float]
    parallel_result: Optional[float]
    absolute_error: Optional[float]
    relative_error: Optional[float]
    validation_status: str  # "PASS", "FAIL"
    error_message: Optional[str] = None


class ExecutableFinder:
    """Find and catalog compiled executables"""

    @staticmethod
    def find_executables() -> List[ExecutableInfo]:
        """Find all compiled executables"""
        if not BUILD_BIN_DIR.exists():
            print(f"⚠️  Build directory not found: {BUILD_BIN_DIR}")

        executables = []
        
        # Define expected executables
        expected = {
            "hausdorff_2d_sequential": ExecutableInfo(
                name="hausdorff_2d_sequential",
                dimension=2,
                schedule="sequential",
                is_parallel=False,
                path=None
            ),
            "hausdorff_2d_static": ExecutableInfo(
                name="hausdorff_2d_static",
                dimension=2,
                schedule="static",
                is_parallel=True,
                path=None
            ),
            "hausdorff_2d_static1": ExecutableInfo(
                name="hausdorff_2d_static1",
                dimension=2,
                schedule="static,1",
                is_parallel=True,
                path=None
            ),
            "hausdorff_2d_dynamic": ExecutableInfo(
                name="hausdorff_2d_dynamic",
                dimension=2,
                schedule="dynamic",
                is_parallel=True,
                path=None
            ),
            "hausdorff_3d_sequential": ExecutableInfo(
                name="hausdorff_3d_sequential",
                dimension=3,
                schedule="sequential",
                is_parallel=False,
                path=None
            ),
            "hausdorff_3d_static": ExecutableInfo(
                name="hausdorff_3d_static",
                dimension=3,
                schedule="static",
                is_parallel=True,
                path=None
            ),
            "hausdorff_3d_static1": ExecutableInfo(
                name="hausdorff_3d_static1",
                dimension=3,
                schedule="static,1",
                is_parallel=True,
                path=None
            ),
            "hausdorff_3d_dynamic": ExecutableInfo(
                name="hausdorff_3d_dynamic",
                dimension=3,
                schedule="dynamic",
                is_parallel=True,
                path=None
            ),
        }

        for name, info in expected.items():
            # Try with and without .exe extension
            exe_path = BUILD_BIN_DIR / name
            exe_path_exe = BUILD_BIN_DIR / f"{name}.exe"
            
            if exe_path.is_file():
                info.path = exe_path
            elif exe_path_exe.is_file():
                info.path = exe_path_exe
            executables.append(info)

        return executables

    @staticmethod
    def verify_all_found(executables: List[ExecutableInfo]) -> bool:
        """Verify that all expected executables were found"""
        expected_count = 8
        found_count = sum(info.path is not None for info in executables)
        
        if found_count < expected_count:
            print(f"⚠️  Warning: Found {found_count}/{expected_count} executables")
            return False
        
        return found_count == expected_count


class ExecutableRunner:
    """Run executables and extract results"""

    @staticmethod
    def extract_hausdorff_distance(output: str) -> Optional[float]:
        """Extract Hausdorff distance from executable output"""
        match = re.search(
            r"Hausdorff\s+Dist:\s*(-?\d+(?:\.\d+)?)",
            output,
            re.IGNORECASE,
        )
        return float(match.group(1)) if match else None

    @staticmethod
    def run_executable(exe_info: ExecutableInfo, 
                      num_threads: int = 1,
                      timeout: int = 60,
                      working_directory: Optional[Path] = None,
                      ) -> Tuple[bool, str, Optional[float]]:
        """
        Run an executable and extract the Hausdorff distance result
        
        Returns:
            (success, output, hausdorff_distance)
        """
        if exe_info.path is None or not exe_info.path.is_file():
            return False, f"Executable not found: {exe_info.path}", None

        try:
            env = os.environ.copy()
            
            # Set OMP_NUM_THREADS if parallel
            if exe_info.is_parallel:
                env["OMP_NUM_THREADS"] = str(num_threads)
            
            result = subprocess.run(
                [str(exe_info.path)],
                capture_output=True,
                text=True,
                timeout=timeout,
                env=env,
                cwd=working_directory,
            )

            output = result.stdout + result.stderr
            
            if result.returncode != 0:
                return False, f"Exit code {result.returncode}: {output}", None

            # Extract Hausdorff distance
            distance = ExecutableRunner.extract_hausdorff_distance(output)
            
            if distance is None:
                return False, f"Could not extract result from: {output}", None

            return True, output, distance

        except subprocess.TimeoutExpired:
            return False, f"Timeout after {timeout} seconds", None
        except OSError as e:
            return False, f"Could not execute program: {e}", None


class Validator:
    """Validate parallel implementations against sequential versions"""

    def __init__(self):
        self.results: List[ValidationResult] = []
        self.executables: List[ExecutableInfo] = []

    def initialize(self):
        """Initialize validator"""
        self.executables = ExecutableFinder.find_executables()
        return ExecutableFinder.verify_all_found(self.executables)

    def validate_all(self) -> bool:
        """Run all validations"""
        print("🧪 Iniciando validaciones...")
        print()

        # Group executables by dimension
        exe_2d = [e for e in self.executables if e.dimension == 2]
        exe_3d = [e for e in self.executables if e.dimension == 3]

        # Test configurations
        thread_counts = [1, 2, 4, 8, 18, 36]
        
        # Validate 2D
        self._validate_dimension(exe_2d, "2D", thread_counts)
        
        # Validate 3D  
        self._validate_dimension(exe_3d, "3D", thread_counts)

        return bool(self.results) and all(
            result.validation_status == "PASS" for result in self.results
        )

    def _validate_dimension(self, executables: List[ExecutableInfo], 
                           dim_name: str, thread_counts: List[int]):
        """Validate a specific dimension"""
        sequential_exe = next(
            (e for e in executables if e.is_sequential), None
        )
        
        if not sequential_exe:
            self._record_reference_failures(dim_name, thread_counts, "No sequential executable")
            return

        # Run sequential version once to get reference result
        success, output, seq_result = ExecutableRunner.run_executable(
            sequential_exe,
            working_directory=RUN_WORK_DIR,
        )
        
        if not success or seq_result is None:
            print(f"❌ Failed to run sequential {dim_name}: {output}")
            self._record_reference_failures(
                dim_name, thread_counts, f"Sequential reference failed: {output}"
            )
            return

        print(f"✅ Sequential {dim_name} result: {seq_result}")

        # Test each parallel version with different thread counts
        parallel_exes = [e for e in executables if e.is_parallel]
        
        for par_exe in parallel_exes:
            for threads in thread_counts:
                # Skip invalid thread count
                if threads > 36:
                    continue

                exp_id = f"{RUN_ID}_{dim_name}_{par_exe.schedule}_t{threads}"
                
                success, output, par_result = ExecutableRunner.run_executable(
                    par_exe,
                    threads,
                    working_directory=RUN_WORK_DIR,
                )
                
                if not success or par_result is None:
                    result = ValidationResult(
                        experiment_id=exp_id,
                        compiler=COMPILER,
                        dimension=par_exe.dimension,
                        dataset="default",
                        schedule=par_exe.schedule,
                        threads=threads,
                        sequential_result=seq_result,
                        parallel_result=None,
                        absolute_error=None,
                        relative_error=None,
                        validation_status="FAIL",
                        error_message=output
                    )
                    self.results.append(result)
                    print(f"  ❌ {exp_id}: {output[:100]}")
                    continue

                # Compare results
                abs_error = abs(par_result - seq_result)
                rel_error = abs_error / seq_result if seq_result != 0 else 0
                
                # Determine pass/fail
                passed = (abs_error <= ABSOLUTE_TOLERANCE or 
                         rel_error <= RELATIVE_TOLERANCE)
                
                result = ValidationResult(
                    experiment_id=exp_id,
                    compiler=COMPILER,
                    dimension=par_exe.dimension,
                    dataset="default",
                    schedule=par_exe.schedule,
                    threads=threads,
                    sequential_result=seq_result,
                    parallel_result=par_result,
                    absolute_error=abs_error,
                    relative_error=rel_error,
                    validation_status="PASS" if passed else "FAIL"
                )
                self.results.append(result)
                
                status = "✅ PASS" if passed else "❌ FAIL"
                print(f"  {status} {exp_id}: "
                      f"seq={seq_result:.6f} par={par_result:.6f} "
                      f"err={abs_error:.2e}")

    def save_results(self, output_file: Path):
        """Save validation results to CSV"""
        output_file.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_file, 'x', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=[
                'experiment_id',
                'compiler',
                'dimension',
                'dataset',
                'schedule',
                'threads',
                'sequential_result',
                'parallel_result',
                'absolute_error',
                'relative_error',
                'validation_status',
                'error_message'
            ])
            
            writer.writeheader()
            for result in self.results:
                writer.writerow({
                    'experiment_id': result.experiment_id,
                    'compiler': result.compiler,
                    'dimension': result.dimension,
                    'dataset': result.dataset,
                    'schedule': result.schedule,
                    'threads': result.threads,
                    'sequential_result': result.sequential_result,
                    'parallel_result': result.parallel_result,
                    'absolute_error': result.absolute_error,
                    'relative_error': result.relative_error,
                    'validation_status': result.validation_status,
                    'error_message': result.error_message or ""
                })
        
        print(f"\n✅ Resultados guardados en: {output_file}")

    def _record_reference_failures(
        self, dim_name: str, thread_counts: List[int], error_message: str
    ):
        dimension = 2 if dim_name == "2D" else 3
        for schedule in ("static", "static,1", "dynamic"):
            for threads in thread_counts:
                self.results.append(
                    ValidationResult(
                        experiment_id=f"{RUN_ID}_{dim_name}_{schedule}_t{threads}",
                        compiler=COMPILER,
                        dimension=dimension,
                        dataset="default",
                        schedule=schedule,
                        threads=threads,
                        sequential_result=None,
                        parallel_result=None,
                        absolute_error=None,
                        relative_error=None,
                        validation_status="FAIL",
                        error_message=error_message,
                    )
                )

    def print_summary(self):
        """Print validation summary"""
        total = len(self.results)
        passed = len([r for r in self.results if r.validation_status == "PASS"])
        failed = len([r for r in self.results if r.validation_status == "FAIL"])
        
        print(f"\n{'='*60}")
        print(f"📊 RESUMEN DE VALIDACIÓN")
        print(f"{'='*60}")
        print(f"Total de pruebas:    {total}")
        print(f"Pasadas:             {passed}")
        print(f"Fallidas:            {failed}")
        rate = 100.0 * passed / total if total else 0.0
        print(f"Tasa de éxito:       {rate:.1f}%")
        print(f"{'='*60}\n")


def main():
    """Main entry point"""
    print("╔" + "═"*58 + "╗")
    print("║" + " "*15 + "ETAPA 4: Validación OpenMP" + " "*17 + "║")
    print("╚" + "═"*58 + "╝")
    print()

    validator = Validator()
    
    # Initialize
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    RUN_WORK_DIR.mkdir(parents=True, exist_ok=False)
    (RUN_WORK_DIR / "results").mkdir()

    validator.initialize()

    found = sum(info.path is not None for info in validator.executables)
    print(f"✅ Encontrados {found}/8 ejecutables en {BUILD_BIN_DIR}")
    print()

    # Run validations
    success = validator.validate_all()
    
    # Save results
    validator.save_results(OUTPUT_FILE)
    
    # Print summary
    validator.print_summary()
    
    if not success:
        print("⚠️  Algunas validaciones fallaron")
        sys.exit(1)
    else:
        print("✅ Todas las validaciones pasaron")
        sys.exit(0)


if __name__ == "__main__":
    main()
