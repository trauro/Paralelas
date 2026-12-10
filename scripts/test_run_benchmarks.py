import csv
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


SCRIPT = Path(__file__).with_name("run_benchmarks.py")
SPEC = importlib.util.spec_from_file_location("run_benchmarks", SCRIPT)
benchmark = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(benchmark)


class BenchmarkRunnerTests(unittest.TestCase):
    def test_env_parser_handles_crlf_comments_and_does_not_execute_values(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / ".env"
            path.write_bytes(
                b"BENCHMARK_REPETITIONS=10 # comment\r"
                b"REMOTE_PROJECT_PATH='path with spaces'\r"
                b"RUN=$(this-is-data-not-a-command)\r"
            )
            values = benchmark.read_env(path)
        self.assertEqual(values["BENCHMARK_REPETITIONS"], "10")
        self.assertEqual(values["REMOTE_PROJECT_PATH"], "path with spaces")
        self.assertEqual(values["RUN"], "$(this-is-data-not-a-command)")

    def test_parser_recognizes_program_metrics_and_rejects_missing_line(self):
        output = (
            "Hausdorff Dist: 12\n"
            "BENCHMARK_METRICS load_time=0.1 preparation_time=0.2 "
            "processing_time=0.3 execution_time=0.6 hausdorff_distance=12 "
            "process_cpu_time=0.4 peak_ram_mb=10 width=64 height=64 depth=1\n"
        )
        metrics = benchmark.parse_metrics(output)
        self.assertEqual(metrics["hausdorff_distance"], "12")
        self.assertEqual(metrics["processing_time"], "0.3")
        self.assertEqual(benchmark.parse_metrics("Hausdorff Dist: 12\n"), {})
        dataset = {"width": 64, "height": 64, "depth": 1}
        self.assertTrue(benchmark.valid_metrics(metrics, dataset))
        self.assertFalse(benchmark.valid_metrics(
            {**metrics, "processing_time": "not-a-number"}, dataset
        ))
        self.assertFalse(benchmark.valid_metrics(
            metrics, {"width": 32, "height": 32, "depth": 1}
        ))

    def test_cpu_percent_uses_real_counter_delta(self):
        self.assertEqual(benchmark.cpu_percent((100, 50), (200, 100)), 50.0)
        self.assertIsNone(benchmark.cpu_percent((10, 5), (10, 5)))

    def test_affinity_is_only_verified_against_observed_core_masks(self):
        with patch.object(benchmark, "core_sibling_sets", return_value={(0, 1)}):
            self.assertEqual(
                benchmark.affinity_result({10: (0, 1)}, "close", "cores")[0],
                "true",
            )
            self.assertEqual(
                benchmark.affinity_result({10: (0, 1), 11: (0, 2)},
                                          "close", "cores")[0],
                "false",
            )
        self.assertEqual(
            benchmark.affinity_result({}, "close", "cores")[0],
            "not_observed",
        )

    def test_selected_dataset_count_and_matrix_size(self):
        datasets = benchmark.discover_datasets()
        self.assertEqual(len(datasets), 28)
        self.assertEqual(sum(row["dimension"] == "2D" for row in datasets), 25)
        self.assertEqual(sum(row["dimension"] == "3D" for row in datasets), 3)
        self.assertEqual(benchmark.count_full_executions(28, 10, 2), 11_424)

    def test_csv_appends_without_replacing_prior_rows(self):
        columns = ("experiment_id", "run_status")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "experiments.csv"
            benchmark.append_csv(path, columns, {
                "experiment_id": "first", "run_status": "ok",
            })
            original = path.read_bytes()
            benchmark.append_csv(path, columns, {
                "experiment_id": "second", "run_status": "ok",
            })
            with path.open(newline="", encoding="utf-8") as file:
                rows = list(csv.DictReader(file))
            self.assertEqual([row["experiment_id"] for row in rows], ["first", "second"])
            self.assertTrue(path.read_bytes().startswith(original))
            with self.assertRaises(RuntimeError):
                benchmark.append_csv(path, ("incompatible",), {})
            with path.open(newline="", encoding="utf-8") as file:
                self.assertEqual(len(list(csv.DictReader(file))), 2)

    def test_csv_schema_extension_preserves_existing_experiment_rows(self):
        columns = benchmark.EXPERIMENT_COLUMNS
        legacy_columns = columns[:-5]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "experiments.csv"
            benchmark.append_csv(path, legacy_columns, {
                "experiment_id": "legacy", "case_id": "old-case",
                "run_status": "ok",
            })
            benchmark.append_csv(path, columns, {
                "experiment_id": "new", "case_id": "new-case",
                "run_status": "ok", "cpu_turbo_enabled": "false",
                "cpu_max_freq_khz": "2300000",
            })
            with path.open(newline="", encoding="utf-8") as file:
                rows = list(csv.DictReader(file))
            self.assertEqual([row["experiment_id"] for row in rows], ["legacy", "new"])
            self.assertEqual(rows[0]["case_id"], "old-case")
            self.assertEqual(rows[0]["cpu_turbo_enabled"], "")
            self.assertEqual(rows[1]["cpu_turbo_enabled"], "false")

    def test_resume_retries_failed_cases_and_skips_successes(self):
        columns = benchmark.EXPERIMENT_COLUMNS
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "experiments.csv"
            for case_id, status in (("bad", "failed"), ("good", "ok")):
                benchmark.append_csv(path, columns, {
                    "experiment_id": "run", "case_id": case_id, "run_status": status,
                })
            self.assertEqual(benchmark.existing_cases(path, "run"), {"good"})


if __name__ == "__main__":
    unittest.main()
