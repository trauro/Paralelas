import csv
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


SCRIPT = Path(__file__).with_name("cpu_frequency.py")
SPEC = importlib.util.spec_from_file_location("cpu_frequency", SCRIPT)
cpu_frequency = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cpu_frequency)


def make_sysfs(root: Path) -> Path:
    root.mkdir()
    (root / "online").write_text("0-1\n", encoding="ascii")
    (root / "intel_pstate").mkdir()
    (root / "intel_pstate" / "no_turbo").write_text("0\n", encoding="ascii")
    cpufreq = root / "cpufreq"
    cpufreq.mkdir()
    for policy_id, cpu_id in enumerate((0, 1)):
        policy = cpufreq / f"policy{policy_id}"
        policy.mkdir()
        attributes = {
            "affected_cpus": str(cpu_id),
            "related_cpus": str(cpu_id),
            "scaling_driver": "intel_cpufreq",
            "scaling_governor": "schedutil",
            "scaling_available_governors": "schedutil performance",
            "scaling_min_freq": "1200000",
            "scaling_max_freq": "2800000",
            "cpuinfo_max_freq": "2800000",
            "cpuinfo_cur_freq": "1800000",
        }
        for name, value in attributes.items():
            (policy / name).write_text(value + "\n", encoding="ascii")
        cpu_dir = root / f"cpu{cpu_id}"
        cpu_dir.mkdir()
        (cpu_dir / "cpufreq").symlink_to(Path("../cpufreq") / policy.name)
    return root


class CpuFrequencyTests(unittest.TestCase):
    def test_configure_logs_all_cpus_and_restore_recovers_original_state(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            sysfs = make_sysfs(base / "sys")
            state_file = base / "state.json"
            csv_file = base / "cpu_frequency.csv"

            cpu_frequency.configure("experiment-1", state_file, csv_file, sysfs, 2)

            self.assertEqual((sysfs / "intel_pstate" / "no_turbo").read_text().strip(), "1")
            for policy_id in range(2):
                policy = sysfs / "cpufreq" / f"policy{policy_id}"
                self.assertEqual((policy / "scaling_max_freq").read_text().strip(), "2300000")
                self.assertEqual((policy / "scaling_governor").read_text().strip(), "performance")

            real_write = cpu_frequency.write_sysfs

            def guard_original_max(path, value):
                if path.name == "scaling_max_freq" and int(value) > 2_300_000:
                    self.assertEqual(
                        (sysfs / "intel_pstate" / "no_turbo").read_text().strip(),
                        "0",
                    )
                real_write(path, value)

            with patch.object(cpu_frequency, "write_sysfs", side_effect=guard_original_max):
                cpu_frequency.restore_state(state_file, sysfs, csv_file, "experiment-1")

            self.assertEqual((sysfs / "intel_pstate" / "no_turbo").read_text().strip(), "0")
            for policy_id in range(2):
                policy = sysfs / "cpufreq" / f"policy{policy_id}"
                self.assertEqual((policy / "scaling_max_freq").read_text().strip(), "2800000")
                self.assertEqual((policy / "scaling_governor").read_text().strip(), "schedutil")

            state = json.loads(state_file.read_text(encoding="utf-8"))
            self.assertTrue(state["restored"])
            with csv_file.open(newline="", encoding="utf-8") as file:
                rows = list(csv.DictReader(file))
            self.assertEqual(len(rows), 6)
            self.assertEqual({row["logical_cpu_id"] for row in rows}, {"0", "1"})
            self.assertEqual(
                {row["event"] for row in rows},
                {"before", "configured", "restored"},
            )

    def test_check_rejects_wrong_topology_and_enabled_turbo(self):
        with tempfile.TemporaryDirectory() as directory:
            sysfs = make_sysfs(Path(directory) / "sys")
            _, ok = cpu_frequency.snapshot(sysfs, 2)
            self.assertFalse(ok)
            with self.assertRaisesRegex(RuntimeError, "Expected online logical CPUs"):
                cpu_frequency.snapshot(sysfs, 36)

    def test_partial_configuration_failure_rolls_back_original_values(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            sysfs = make_sysfs(base / "sys")
            state_file = base / "state.json"
            csv_file = base / "cpu_frequency.csv"
            write_sysfs = cpu_frequency.write_sysfs

            def fail_max_write(path, value):
                if path.name == "scaling_max_freq" and value == "2300000":
                    raise OSError("simulated sysfs write failure")
                write_sysfs(path, value)

            with patch.object(cpu_frequency, "write_sysfs", side_effect=fail_max_write):
                with self.assertRaisesRegex(RuntimeError, "original settings were restored"):
                    cpu_frequency.configure("failed-run", state_file, csv_file, sysfs, 2)

            self.assertEqual((sysfs / "intel_pstate" / "no_turbo").read_text().strip(), "0")
            for policy_id in range(2):
                policy = sysfs / "cpufreq" / f"policy{policy_id}"
                self.assertEqual((policy / "scaling_max_freq").read_text().strip(), "2800000")
                self.assertEqual((policy / "scaling_governor").read_text().strip(), "schedutil")

    def test_unavailable_performance_governor_is_recorded_without_failing(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            sysfs = make_sysfs(base / "sys")
            for policy_id in range(2):
                (sysfs / "cpufreq" / f"policy{policy_id}" /
                 "scaling_available_governors").write_text("schedutil\n", encoding="ascii")

            state_file = base / "state.json"
            csv_file = base / "cpu_frequency.csv"
            cpu_frequency.configure("experiment-no-performance", state_file, csv_file, sysfs, 2)

            self.assertEqual(
                (sysfs / "cpufreq" / "policy0" / "scaling_governor").read_text().strip(),
                "schedutil",
            )
            _, ok = cpu_frequency.snapshot(sysfs, 2)
            self.assertTrue(ok)
            cpu_frequency.restore_state(
                state_file, sysfs, csv_file, "experiment-no-performance",
            )

    def test_restore_never_writes_above_2300_mhz_while_turbo_is_disabled(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            sysfs = make_sysfs(base / "sys")
            (sysfs / "intel_pstate" / "no_turbo").write_text("1\n", encoding="ascii")
            state_file = base / "state.json"
            csv_file = base / "cpu_frequency.csv"
            real_write = cpu_frequency.write_sysfs

            def guard_maximum(path, value):
                if path.name == "scaling_max_freq" and int(value) > 2_300_000:
                    self.assertEqual(
                        (sysfs / "intel_pstate" / "no_turbo").read_text().strip(),
                        "0",
                    )
                real_write(path, value)

            cpu_frequency.configure("experiment-turbo-off", state_file, csv_file, sysfs, 2)
            with patch.object(cpu_frequency, "write_sysfs", side_effect=guard_maximum):
                cpu_frequency.restore_state(
                    state_file, sysfs, csv_file, "experiment-turbo-off",
                )

            for policy_id in range(2):
                policy = sysfs / "cpufreq" / f"policy{policy_id}"
                self.assertEqual((policy / "scaling_max_freq").read_text().strip(), "2300000")
            with csv_file.open(newline="", encoding="utf-8") as file:
                restored = [row for row in csv.DictReader(file) if row["event"] == "restored"]
            self.assertTrue(all("capped" in row["details"] for row in restored))

if __name__ == "__main__":
    unittest.main()
