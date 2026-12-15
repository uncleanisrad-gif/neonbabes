import copy
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
module = importlib.util.spec_from_file_location("runner", ROOT / "scripts/run_asset.py")
runner = importlib.util.module_from_spec(module)
module.loader.exec_module(runner)


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.spec = json.loads((ROOT / "specs/crate.json").read_text())

    def test_sample_specs(self):
        for file in (ROOT / "specs").glob("*.json"):
            runner.validate_spec(json.loads(file.read_text()))

    def test_no_path_as_asset_id(self):
        self.spec["id"] = "../outside"
        with self.assertRaises(ValueError):
            runner.validate_spec(self.spec)

    def test_nonfinite_and_oversized_budget(self):
        for key, value in [("size_m", float("nan")), ("max_seconds", 601), ("triangle_budget", -1)]:
            changed = copy.deepcopy(self.spec)
            changed[key] = value
            with self.assertRaises(ValueError):
                runner.validate_spec(changed)

    def test_requires_real_prompt(self):
        self.spec.update(route="image3d", backend="hunyuan", prompt=" ")
        with self.assertRaises(ValueError):
            runner.validate_spec(self.spec)

    def test_failed_process_recorded(self):
        with tempfile.TemporaryDirectory() as tmp:
            stages = []
            with self.assertRaises(RuntimeError):
                runner.run_stage("failure", [sys.executable, "-c", "raise SystemExit(7)"],
                                 ROOT, time.monotonic() + 5, Path(tmp), stages)
            self.assertEqual(stages[0]["returncode"], 7)
            self.assertEqual(json.loads((Path(tmp) / "stages.json").read_text())[0]["status"], "failed")

    def test_process_timeout(self):
        with tempfile.TemporaryDirectory() as tmp:
            stages = []
            before = time.monotonic()
            with self.assertRaises(TimeoutError):
                runner.run_stage("timeout", [sys.executable, "-c", "import time; time.sleep(20)"],
                                 ROOT, before + .2, Path(tmp), stages)
            self.assertLess(time.monotonic() - before, 5)
            self.assertEqual(stages[0]["status"], "failed")

    def test_prompt_stays_one_argument(self):
        with tempfile.TemporaryDirectory() as tmp:
            text = 'owl; echo not-a-command $(also-not-a-command)'
            runner.run_stage("literal", [sys.executable, "-c", "import sys; print(sys.argv[1])", text],
                             ROOT, time.monotonic() + 5, Path(tmp), [])
            self.assertEqual((Path(tmp) / "01_literal.log").read_text().strip(), text)

    def test_deadline_prevents_launch(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(TimeoutError):
                runner.run_stage("late", ["nonexistent-command"], ROOT,
                                 time.monotonic() - 1, Path(tmp), [])


if __name__ == "__main__":
    unittest.main()
