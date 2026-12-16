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




class UpstreamFeatureTests(unittest.TestCase):
    """Registry (characters/props/locks), beats, gates, libtv-nodes — v1.1 features."""

    def setUp(self):
        # Gate tests need a clean board regardless of what the shipped example evolves to.
        self.doc = {
            "version": "1.1", "title": "T", "logline": "L",
            "style": {"visual": "cold teal night rain", "aspect_ratio": "16:9"},
            "continuity_locks": [{"id": "LOCK-LAMP", "label": "lamp", "phrase": "a single warm paper lantern", "scope": "all"}],
            "beats": [{"id": "B1", "seconds": 3}, {"id": "B2", "seconds": 3}],
            "shots": [
                {"id": "S01", "beat": "B1", "scene": "EXT. X", "shot_size": "远景", "duration_sec": 3,
                 "action": "a", "image_prompt": "wide, a single warm paper lantern", "video_prompt": "slow push, a single warm paper lantern",
                 "start_state": "x", "end_state": "y"},
                {"id": "S02", "beat": "B2", "scene": "EXT. X", "shot_size": "特写", "duration_sec": 3,
                 "action": "b", "image_prompt": "close, a single warm paper lantern", "video_prompt": "locked, a single warm paper lantern",
                 "start_state": "x", "end_state": "y"},
            ],
        }

    def test_valid_doc_has_no_structure_errors(self):
        self.assertEqual(sb.validate(self.doc), [])

    def test_unknown_lock_reference(self):
        doc = copy.deepcopy(self.doc)
        doc["shots"][0]["continuity_locks"] = ["LOCK-NOPE"]
        self.assertTrue(any("unknown lock" in e for e in sb.validate(doc)))

    def test_unknown_beat_reference(self):
        doc = copy.deepcopy(self.doc)
        doc["shots"][0]["beat"] = "B9"
        self.assertTrue(any("unknown beat" in e for e in sb.validate(doc)))

    def test_optional_field_type_errors(self):
        doc = copy.deepcopy(self.doc)
        doc["shots"][0]["lens"] = 35
        doc["shots"][0]["characters"] = "张三"
        errs = sb.validate(doc)
        self.assertTrue(any("lens must be a string" in e for e in errs))
        self.assertTrue(any("characters must be an array" in e for e in errs))

    def test_gates_pass_for_clean_board(self):
        results = dict((m, lvl) for lvl, m in [(l, m) for l, m in sb.gates(self.doc)])
        self.assertTrue(all(lvl != "fail" for lvl, _ in sb.gates(self.doc)))

    def test_gate_missing_lock_phrase(self):
        doc = copy.deepcopy(self.doc)
        doc["shots"][1]["video_prompt"] = "locked, no lamp here"
        fails = [m for lvl, m in sb.gates(doc) if lvl == "fail"]
        self.assertTrue(any("lacks LOCK-LAMP" in m for m in fails), fails)

    def test_gate_beat_gap(self):
        doc = copy.deepcopy(self.doc)
        doc["shots"][1]["beat"] = "B1"
        fails = [m for lvl, m in sb.gates(doc) if lvl == "fail"]
        self.assertTrue(any("beat coverage" in m for m in fails), fails)

    def test_gate_three_same_sizes_warns(self):
        doc = copy.deepcopy(self.doc)
        doc["beats"].append({"id": "B3", "seconds": 3})
        s3 = copy.deepcopy(doc["shots"][1]); s3["id"] = "S03"; s3["beat"] = "B3"
        doc["shots"][0]["shot_size"] = "特写"
        doc["shots"].append(s3)
        self.assertEqual([s["shot_size"] for s in doc["shots"]], ["特写", "特写", "特写"])
        levels = [lvl for lvl, m in sb.gates(doc) if "shot-size rhythm" in m]
        self.assertEqual(levels, ["warn"])

    def test_gate_dialogue_budget(self):
        doc = copy.deepcopy(self.doc)
        doc["shots"][0]["dialogue"] = "这是一句远远超过十五个字符预算的台词"
        fails = [m for lvl, m in sb.gates(doc) if lvl == "fail"]
        self.assertTrue(any("dialogue budget" in m for m in fails), fails)

    def test_gates_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "b.json"
            p.write_text(json.dumps(self.doc, ensure_ascii=False), encoding="utf-8")
            res = subprocess.run([sys.executable, str(SCRIPT), "gates", str(p), "--json"], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertTrue(json.loads(res.stdout)["ok"])

    def test_libtv_nodes(self):
        nodes = sb.libtv_nodes(self.doc, "a" * 32, include_doc=True)
        self.assertEqual(len(nodes), 3)
        self.assertEqual(nodes[0]["nodeType"], "text")
        self.assertEqual(nodes[1]["name"].split(" ")[0], "S01")
        self.assertEqual(nodes[2]["idempotencyKey"].split("-")[1], "S02")
        self.assertTrue(all(n["projectId"] == "a" * 32 for n in nodes))

    def test_render_includes_new_sections(self):
        doc = sb.load(EXAMPLE)
        md = sb.render_markdown(doc)
        self.assertIn("## 连戏锁", md)
        self.assertIn("## 拍（节拍覆盖）", md)
        self.assertIn("**分镜图 prompt**", md)
        self.assertIn("LOCK-WHITEROBE", md)

if __name__ == "__main__":
    unittest.main()
