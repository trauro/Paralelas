import math
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from scripts.plot_stage8 import confidence_interval, read_inputs, statistics_table, validate_frames


class Stage8AnalysisTests(unittest.TestCase):
    def test_confidence_interval_is_omitted_for_single_observation(self):
        low, high = confidence_interval(np.array([2.0]))
        self.assertTrue(math.isnan(low))
        self.assertTrue(math.isnan(high))

    def test_statistics_use_sample_standard_deviation_and_t_interval(self):
        table = statistics_table(
            pd.DataFrame({
                "compiler": ["gcc", "gcc"],
                "threads": [1, 1],
                "execution_time": [2.0, 4.0],
            }),
            ["compiler", "threads"],
            ["execution_time"],
        )
        self.assertEqual(table.loc[0, "n"], 2)
        self.assertEqual(table.loc[0, "mean"], 3.0)
        self.assertEqual(table.loc[0, "median"], 3.0)
        self.assertAlmostEqual(table.loc[0, "std_sample"], math.sqrt(2))
        self.assertLess(table.loc[0, "ci95_low"], 3.0)
        self.assertGreater(table.loc[0, "ci95_high"], 3.0)

    def test_real_csv_audit_preserves_missing_thread_metrics(self):
        frames = read_inputs(Path(__file__).resolve().parents[1] / "results")
        _, checks, _, incomplete = validate_frames(frames)
        self.assertEqual(len(frames["experiments"]), 14)
        self.assertEqual(len(frames["cpu_usage"]), 504)
        self.assertTrue(frames["thread_analysis"].empty)
        statuses = {row["validacion"]: row["estado"] for row in checks}
        self.assertEqual(statuses["analisis_hilos_disponible"], "WARNING")
        self.assertEqual(statuses["matriz_openmp_completa"], "WARNING")
        self.assertEqual(int(incomplete["configuraciones_faltantes"].sum()), 54)


if __name__ == "__main__":
    unittest.main()
