"""Checks for the heroine pipeline that run without Blender, Godot or AI models."""
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("make_heroine", ROOT / "tools/characters/make_heroine.py")
mh = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mh)
DATA = json.loads((ROOT / "tools/characters/heroines.json").read_text())
D = {**DATA["defaults"], "common_prompt": DATA["common_prompt"]}


class HeroineSpecTests(unittest.TestCase):
    def test_three_heroines_with_unique_ids_and_seeds(self):
        ids = [h["id"] for h in DATA["heroines"]]
        self.assertEqual(sorted(ids), ["aiko", "mei", "rin"])
        self.assertEqual(len({h["seed"] for h in DATA["heroines"]}), 3)

    def test_prompt_asks_for_rig_friendly_pose(self):
        p = DATA["common_prompt"].lower()
        for phrase in ("a-pose", "not touching", "plain white background", "adult"):
            self.assertIn(phrase, p)

    def test_full_plan_runs_all_seven_stages_in_order(self):
        steps = mh.plan(DATA["heroines"][0], D, 101, Path("/tmp/w"), None)
        self.assertEqual([s[0] for s in steps], ["image", "shape", "paint", "rig", "animate", "validate", "engine"])
        image_argv = list(map(str, steps[0][1]))
        self.assertIn("Mei", image_argv[image_argv.index("--prompt") + 1])

    def test_from_mesh_skips_ai_stages_and_rigs_that_mesh(self):
        steps = mh.plan(DATA["heroines"][0], D, 101, Path("/tmp/w"), "/tmp/x.glb")
        self.assertEqual(steps[0][0], "rig")
        self.assertIn(str(Path("/tmp/x.glb").resolve()), list(map(str, steps[0][1])))  # /private/tmp on macOS

    def test_deadline_and_budget_are_bounded(self):
        # Owner decision 2026-12-15: no cap on heroine builds, only a bounded stall guard.
        self.assertIsNone(D["max_seconds"])
        self.assertLessEqual(D["stall_guard_seconds"], 7200)
        self.assertEqual(D["target_seconds"], 600)
        self.assertLessEqual(D["triangle_budget"], 60000)  # validator's character maximum


if __name__ == "__main__":
    unittest.main()
