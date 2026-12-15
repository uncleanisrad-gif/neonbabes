import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/assets"))
import run_pipeline as pipeline
from topology import measure, damage_errors

VERTICES = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)]
FACES = [(0, 2, 1), (0, 1, 3), (1, 2, 3), (2, 0, 3)]


class PipelineTests(unittest.TestCase):
    def test_default_requests_are_local_and_valid(self):
        for req in json.loads((ROOT / "tools/assets/requests.json").read_text()):
            pipeline.validate_request(req)
            if req["source"].startswith("local:"):
                self.assertTrue(pipeline.within_root(req["source"].split(":", 1)[1]).is_file())

    def test_path_escape_rejected(self):
        with self.assertRaises(ValueError):
            pipeline.within_root("../../outside.glb")

    def test_unknown_generator_and_cloud_source_rejected(self):
        for source in ["procedural:../build_mei", "polyhaven:fire_hydrant", "local:../../outside.glb"]:
            with self.assertRaises(ValueError):
                pipeline.validate_request({"name": "asset", "category": "prop", "source": source})

    def test_total_deadline_is_bounded(self):
        with self.assertRaises(ValueError):
            pipeline.validate_request({"name": "asset", "category": "prop", "source": "procedural:vending_machine", "max_seconds": 601})
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(TimeoutError):
                pipeline.run(["does-not-exist"], time.monotonic() - 1, Path(tmp) / "log")

    def test_process_failure_is_not_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(RuntimeError):
                pipeline.run([sys.executable, "-c", "raise SystemExit(3)"], time.monotonic() + 5, Path(tmp) / "log")

    def test_timeout_terminates_process(self):
        with tempfile.TemporaryDirectory() as tmp:
            before = time.monotonic()
            with self.assertRaises(TimeoutError):
                pipeline.run([sys.executable, "-c", "import time; time.sleep(20)"], before + .2, Path(tmp) / "log")
            self.assertLess(time.monotonic() - before, 5)

    def test_blender_command_uses_background_bridge(self):
        with patch.dict(os.environ, {}, clear=True):
            args = pipeline.blender_command(ROOT / "tools/blender/generators/vending_machine.py", "out.glb", 4)
            self.assertIn("--background", args)
            self.assertIn("--python-exit-code", args)
            self.assertEqual(args[-2:], ["out.glb", "4"])

    def test_engine_failure_cannot_be_reported_as_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            asset = folder / "input.glb"
            asset.write_bytes(b"example")
            req = {"name": "example", "category": "prop", "source": "local:assets/props/vending_machine.glb"}
            with patch.object(pipeline, "produce", return_value=asset), patch.object(pipeline, "run", side_effect=RuntimeError("engine failed")):
                result = pipeline.process_job(req, folder)
            self.assertFalse(result["ok"])
            self.assertEqual(result["status"], "failed")


class TopologyTests(unittest.TestCase):
    def test_closed_mesh(self):
        result = measure(VERTICES, FACES)
        self.assertEqual(result["boundary_edges"], 0)
        self.assertEqual(result["component_count"], 1)

    def test_uv_seams_are_not_holes(self):
        vertices, faces = [], []
        for f in FACES:
            start = len(vertices)
            vertices.extend(VERTICES[i] for i in f)
            faces.append((start, start + 1, start + 2))
        self.assertEqual(measure(vertices, faces)["boundary_edges"], 0)

    def test_removed_face_triggers_damage_check(self):
        self.assertTrue(damage_errors(measure(VERTICES, FACES), measure(VERTICES, FACES[:-1])))

    def test_repeated_dominant_objects(self):
        vertices = VERTICES + [(x + 3, y, z) for x, y, z in VERTICES]
        faces = FACES + [tuple(i + 4 for i in face) for face in FACES]
        self.assertTrue(measure(vertices, faces)["repeated_dominant_components"])

    def test_nonfinite_coordinate_rejected(self):
        with self.assertRaises(ValueError):
            measure([(float("nan"), 0, 0), *VERTICES], FACES)


if __name__ == "__main__":
    unittest.main()
