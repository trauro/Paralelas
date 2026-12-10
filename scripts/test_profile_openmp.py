import importlib.util
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).with_name("profile_openmp.py")
SPEC = importlib.util.spec_from_file_location("profile_openmp", SCRIPT)
profile_openmp = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(profile_openmp)


class OpenMPProfileTests(unittest.TestCase):
    def test_xml_template_renders_paths_and_preserves_no_counters(self):
        template = SCRIPT.with_name("extrae_openmp.xml.in")
        with tempfile.TemporaryDirectory() as directory:
            rendered = profile_openmp.extrae_xml(
                template, Path("/opt/extrae 5"), Path(directory) / "trace & output",
            )
        import xml.etree.ElementTree as ET
        root = ET.fromstring(rendered)
        self.assertEqual(root.attrib["type"], "paraver")
        self.assertEqual(root.find("openmp").attrib["enabled"], "yes")
        self.assertEqual(root.find("openmp/counters").attrib["enabled"], "no")
        self.assertEqual(root.find("storage/final-directory").text,
                         str(Path(directory) / "trace & output"))

    def test_schedule_mapping_uses_real_executable_names(self):
        self.assertEqual(
            profile_openmp.SCHEDULES, ("static", "static1", "dynamic")
        )
        for dataset in ("64", "1024dd"):
            inputs = profile_openmp.dataset_inputs("2D", dataset)
            self.assertTrue(all(path.is_file() for path in inputs))

    def test_3d_dataset_whitelist(self):
        inputs = profile_openmp.dataset_inputs("3D", "A0-A1")
        self.assertTrue(all(path.is_dir() for path in inputs))
        with self.assertRaises(RuntimeError):
            profile_openmp.dataset_inputs("3D", "unselected")

    def test_output_path_contains_all_comparison_dimensions(self):
        path = profile_openmp.make_trace_path(
            "gcc", "3D", "A0-A1", "dynamic", 18, "exp-1",
        )
        parts = path.parts
        self.assertIn("gcc", parts)
        self.assertIn("3d", parts)
        self.assertIn("A0-A1", parts)
        self.assertIn("dynamic", parts)
        self.assertIn("18threads", parts)
        self.assertIn("exp-1", parts)


if __name__ == "__main__":
    unittest.main()
