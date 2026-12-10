import unittest

from scripts.theoretical_performance import THREAD_COUNTS, make_rows


def record(schedule, threads, execution_time, processing_time, **extra):
    row = {
        "compiler": "gcc",
        "dimension": "2D",
        "dataset": "64",
        "schedule": schedule,
        "threads": str(threads),
        "execution_time": str(execution_time),
        "processing_time": str(processing_time),
        "run_kind": "measurement",
        "run_status": "ok",
    }
    row.update(extra)
    return row


class TheoreticalPerformanceTests(unittest.TestCase):
    def test_amdahl_rows_use_baseline_fraction_and_actual_cases_only(self):
        rows = make_rows([
            record("sequential", 1, 10, 2),
            record("static", 1, 9, 1),
            record("static", 2, 6, 1),
            record("static1", 1, 8, 1),
            record("dynamic", 1, 7, 1, run_kind="warmup"),
        ])
        self.assertEqual(len(rows), len(THREAD_COUNTS) * 3)
        static_two = next(row for row in rows
                          if row["schedule"] == "static" and row["threads"] == "2")
        self.assertEqual(static_two["parallel_fraction"], "0.200000000")
        self.assertEqual(static_two["theoretical_speedup"], "1.111111111")
        self.assertEqual(static_two["experimental_speedup"], "1.666666667")
        self.assertEqual(static_two["experimental_efficiency"], "0.833333333")
        missing_case = next(row for row in rows
                            if row["schedule"] == "dynamic" and row["threads"] == "1")
        self.assertEqual(missing_case["experimental_speedup"], "")


if __name__ == "__main__":
    unittest.main()
