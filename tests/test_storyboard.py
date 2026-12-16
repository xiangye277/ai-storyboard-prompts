#!/usr/bin/env python3
"""Unit tests for scripts/storyboard.py (stdlib unittest)."""

import copy
import csv
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "storyboard.py"
EXAMPLE = ROOT / "examples" / "zhulin-yeyu.json"


def load_module():
    spec = importlib.util.spec_from_file_location("storyboard", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


sb = load_module()


class StoryboardTests(unittest.TestCase):
    def setUp(self):
        self.doc = sb.load(EXAMPLE)

    def test_example_is_valid(self):
        self.assertEqual(sb.validate(self.doc), [])
        self.assertEqual(len(self.doc["shots"]), 5)
        self.assertEqual(sb.total_duration(self.doc), 25)

    def test_missing_top_field(self):
        doc = copy.deepcopy(self.doc)
        del doc["logline"]
        self.assertTrue(any("logline" in e for e in sb.validate(doc)))

    def test_duplicate_and_bad_shot(self):
        doc = copy.deepcopy(self.doc)
        doc["shots"][1]["id"] = "S01"
        doc["shots"][2]["shot_size"] = "超远景"
        doc["shots"][3]["duration_sec"] = 30
        doc["shots"][4]["image_prompt"] = " "
        errors = sb.validate(doc)
        self.assertTrue(any("duplicate id" in e for e in errors))
        self.assertTrue(any("shot_size" in e for e in errors))
        self.assertTrue(any("duration_sec" in e for e in errors))
        self.assertTrue(any("image_prompt" in e for e in errors))

    def test_render_markdown(self):
        md = sb.render_markdown(self.doc)
        self.assertIn("# 竹林夜雨", md)
        self.assertIn("总时长**：25 秒", md)
        self.assertEqual(md.count("## S0"), 5)
        self.assertIn("**生视频 prompt**", md)

    def test_export_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "board.csv"
            count = sb.export_csv(self.doc, out)
            self.assertEqual(count, 5)
            with open(out, "r", encoding="utf-8-sig", newline="") as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(len(rows), 5)
            self.assertEqual(rows[0]["id"], "S01")
            self.assertIn("白衣剑客", rows[0]["characters"])

    def test_libtv_args(self):
        args = sb.libtv_args(self.doc, "a" * 32)
        self.assertEqual(args["nodeType"], "text")
        self.assertEqual(args["projectId"], "a" * 32)
        self.assertTrue(args["idempotencyKey"].startswith("storyboard-"))
        self.assertIn("竹林夜雨", args["name"])
        self.assertIn("S05", args["data"]["content"])

    def test_cli_validate(self):
        ok = subprocess.run([sys.executable, str(SCRIPT), "validate", str(EXAMPLE)], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertIn("OK: 5 shots, 25s total", ok.stdout)
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.json"
            bad.write_text(json.dumps({"title": "x"}), encoding="utf-8")
            res = subprocess.run([sys.executable, str(SCRIPT), "validate", str(bad)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(res.returncode, 1)
            self.assertIn("ERROR", res.stdout)

    def test_cli_prompt(self):
        res = subprocess.run([sys.executable, str(SCRIPT), "prompt", str(EXAMPLE), "S04", "--kind", "video"], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(res.returncode, 0)
        self.assertIn("Slow motion", res.stdout)


if __name__ == "__main__":
    unittest.main()
