#!/usr/bin/env python3
"""Unit tests for scripts/storyboard.py (stdlib unittest)."""

import copy
import csv
import importlib.util
import json
import shutil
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



class AssetLayerTests(unittest.TestCase):
    """v1.2/v1.3 self-use asset layer: manifest, refs, @tokens, sha256 staleness, sheets, canvas plan."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        shutil.copytree(ROOT / "assets", self.dir / "assets")
        (self.dir / "examples").mkdir()
        shutil.copy2(EXAMPLE, self.dir / "examples" / "zhulin-yeyu.json")
        self.storyboard = self.dir / "examples" / "zhulin-yeyu.json"
        self.doc = sb.load(self.storyboard)
        self.base = self.storyboard.parent
        self.manifest_file = self.dir / "assets" / "zhulin-yeyu" / "assets.json"

    def manifest(self):
        return json.loads(self.manifest_file.read_text(encoding="utf-8"))

    def write_manifest(self, data):
        with open(self.manifest_file, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(data, ensure_ascii=False, indent=2))

    def test_example_is_v12_and_has_assets(self):
        self.assertEqual(self.doc["version"], "1.3")
        self.assertEqual(self.doc["assets_manifest"], "../assets/zhulin-yeyu/assets.json")
        self.assertEqual(len(self.doc["shots"][0]["refs"]), 4)
        self.assertEqual(self.doc["characters"][0]["asset"], "A-CH1-FRONT")

    def test_report_ok_and_mapping_order(self):
        report = sb.asset_report(self.doc, self.base)
        self.assertTrue(report["ok"], report["errors"])
        self.assertEqual(report["errors"], [])
        self.assertEqual(
            report["mapping"],
            {"A-L1-WIDE": 1, "A-CH1-FRONT": 2, "A-CH2-FRONT": 3, "A-P1-LAMP": 4, "A-CH1-FACE": 5, "A-CH2-FACE": 6},
        )
        self.assertTrue(all(a["sha_ok"] is True for a in report["assets"] if a["status"] == "ready"))
        self.assertEqual(report["used_by"]["A-CH1-FACE"], ["S04"])
        self.assertEqual(report["used_by"]["A-CH2-FACE"], ["S04"])
        self.assertEqual(report["warnings"], [])
        self.assertEqual(report["unused"], [])

    def test_validate_cli_checks_assets(self):
        res = subprocess.run([sys.executable, str(SCRIPT), "validate", str(self.storyboard)], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("assets: 6 in manifest, 6 linked, sha256 fresh", res.stdout)
        res2 = subprocess.run([sys.executable, str(SCRIPT), "validate", str(self.storyboard), "--no-assets"], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(res2.returncode, 0)
        self.assertNotIn("assets:", res2.stdout)

    def test_stale_asset_is_detected_then_pin_fixes(self):
        png = self.dir / "assets" / "zhulin-yeyu" / "CH1-front.png"
        png.write_bytes(png.read_bytes() + b"\0")
        report = sb.asset_report(self.doc, self.base)
        self.assertFalse(report["ok"])
        self.assertTrue(any("STALE" in e and "A-CH1-FRONT" in e for e in report["errors"]), report["errors"])
        fails = [m for lvl, m in sb.gates(self.doc, self.base) if lvl == "fail"]
        self.assertTrue(any("asset layer" in m for m in fails), fails)
        res = subprocess.run([sys.executable, str(SCRIPT), "validate", str(self.storyboard)], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(res.returncode, 1)
        self.assertIn("STALE", res.stdout)
        pinned = sb.pin_assets(self.doc, self.base)
        self.assertEqual(pinned, 6)
        report2 = sb.asset_report(self.doc, self.base)
        self.assertTrue(report2["ok"], report2["errors"])
        self.assertEqual(self.manifest()["assets"][1]["status"], "ready")

    def test_unknown_ref_and_unlisted_token(self):
        doc = copy.deepcopy(self.doc)
        doc["shots"][0]["refs"].append("A-NOPE")
        doc["shots"][1]["refs"] = ["A-CH1-FRONT"]  # drops A-P1-LAMP while prompt still mentions it
        errors = sb.validate_assets(doc, self.base)
        self.assertTrue(any("unknown asset A-NOPE" in e for e in errors), errors)
        self.assertTrue(any("prompt token @A-P1-LAMP is not listed in refs" in e for e in errors), errors)

    def test_refs_must_be_strings(self):
        doc = copy.deepcopy(self.doc)
        doc["shots"][0]["refs"] = [1]
        self.assertTrue(any("refs must be an array" in e for e in sb.validate(doc)))

    def test_planned_asset_referenced_fails(self):
        doc = copy.deepcopy(self.doc)
        doc["shots"][0]["refs"].append("A-PLANNED")
        manifest = self.manifest()
        manifest["assets"].append({"id": "A-PLANNED", "type": "prop", "name": "还没出的图", "status": "planned"})
        self.write_manifest(manifest)
        doc["shots"][0]["frame_prompt"] += " @A-PLANNED"
        errors = sb.asset_report(doc, self.base)["errors"]
        self.assertTrue(any("status is planned" in e for e in errors), errors)

    def test_missing_file_and_bad_parent_and_lock_phrase(self):
        manifest = self.manifest()
        manifest["assets"][0]["file"] = "nope.png"
        manifest["assets"][2]["parent"] = "A-GHOST"
        manifest["assets"][1]["lock_phrase"] = "a totally different outfit"
        self.write_manifest(manifest)
        errors = sb.asset_report(self.doc, self.base)["errors"]
        self.assertTrue(any("file not found: nope.png" in e for e in errors), errors)
        self.assertTrue(any("parent 'A-GHOST' is not an asset id" in e for e in errors), errors)
        self.assertTrue(any("lock_phrase differs from CH1.lock_phrase" in e for e in errors), errors)

    def test_parent_loop_detected(self):
        manifest = self.manifest()
        manifest["assets"][1]["parent"] = "A-CH1-FACE"  # FACE -> FRONT -> FACE
        self.write_manifest(manifest)
        errors = sb.asset_report(self.doc, self.base)["errors"]
        self.assertTrue(any("parent chain loops" in e for e in errors), errors)

    def test_gates_has_nine_checks_with_assets(self):
        results = sb.gates(self.doc, self.base)
        self.assertEqual(len(results), 9)
        self.assertTrue(any("asset layer" in m and lvl == "pass" for lvl, m in results))

    def test_render_asset_sheet_and_token_substitution(self):
        md = sb.render_markdown(self.doc, self.base)
        self.assertIn("## 素材上传清单", md)
        self.assertIn("| @图片1 | A-L1-WIDE | location |", md)
        self.assertIn("| @图片5 | A-CH1-FACE | character |", md)
        self.assertIn("| @图片6 | A-CH2-FACE | character |", md)
        self.assertIn("白衣剑客·白袍 / outfit:white-robe", md)
        self.assertNotIn("@A-", md)
        self.assertIn("@图片2", md)
        self.assertIn("### 素材 prompt（重新生成 / 补图时用）", md)
        self.assertIn("- **素材**：@图片1 = A-L1-WIDE", md)

    def test_libtv_nodes_include_asset_sheet(self):
        nodes = sb.libtv_nodes(self.doc, "a" * 32, include_doc=True, base_dir=self.base)
        self.assertEqual(len(nodes), 7)  # asset sheet + doc + 5 shots
        self.assertIn("素材上传清单", nodes[0]["name"])
        self.assertEqual((nodes[0]["x"], nodes[0]["y"]), (0, -560))
        self.assertTrue(nodes[0]["idempotencyKey"].startswith("assets-"))
        self.assertIn("@图片1 = A-L1-WIDE", nodes[2]["data"]["content"])
        self.assertIn("@图片1", nodes[2]["data"]["content"])
        self.assertNotIn("@A-", nodes[2]["data"]["content"])

    def test_assets_cli_json_and_pin(self):
        res = subprocess.run([sys.executable, str(SCRIPT), "assets", str(self.storyboard), "--json"], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        payload = json.loads(res.stdout)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["mapping"]["A-CH1-FRONT"], 2)
        png = self.dir / "assets" / "zhulin-yeyu" / "P1-lantern.png"
        png.write_bytes(png.read_bytes() + b"\0")
        bad = subprocess.run([sys.executable, str(SCRIPT), "assets", str(self.storyboard)], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(bad.returncode, 1)
        self.assertIn("STALE", bad.stdout)
        pin = subprocess.run([sys.executable, str(SCRIPT), "assets", str(self.storyboard), "--pin"], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(pin.returncode, 0, pin.stdout + pin.stderr)
        self.assertIn("pinned 6 asset hash(es)", pin.stdout)
        self.assertIn("PASS", pin.stdout)

    def test_prompt_cli_substitutes_tokens(self):
        res = subprocess.run([sys.executable, str(SCRIPT), "prompt", str(self.storyboard), "S04", "--kind", "video"], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("@图片2 as the white-robed swordsman", res.stdout)
        self.assertIn("@图片5 for his facial likeness", res.stdout)
        self.assertIn("@图片6 for his shadowed lower face", res.stdout)
        self.assertNotIn("@A-", res.stdout)


    def _minimal(self):
        """Tiny two-shot board + manifest inside self.dir for edge cases."""
        board = {
            "title": "t", "logline": "l", "style": {"visual": "v"},
            "assets_manifest": "m.json",
            "characters": [{"id": "CH1", "name": "C"}],
            "shots": [
                {"id": "S01", "refs": ["A-1"], "action": "a", "image_prompt": "@A-1 x", "video_prompt": "v", "frame_prompt": "@A-1 y"},
                {"id": "S02", "refs": ["A-1"], "action": "b", "image_prompt": "@A-1 x", "video_prompt": "v", "frame_prompt": "@A-1 y"},
            ],
        }
        manifest = {"schema": sb.ASSET_SCHEMA, "assets": [
            {"id": "A-1", "type": "character", "name": "C front", "file": "a.png", "owner": "CH1", "view": "front_full", "label": "C·白袍"},
        ]}
        (self.dir / "a.png").write_bytes(b"placeholder")
        (self.dir / "m.json").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
        doc_path = self.dir / "board.json"
        doc_path.write_text(json.dumps(board, ensure_ascii=False), encoding="utf-8")
        return sb.load(doc_path), self.dir

    def test_coverage_warns_when_face_or_anchor_missing(self):
        doc, base = self._minimal()
        report = sb.asset_report(doc, base)
        self.assertTrue(report["ok"], report["errors"])
        self.assertTrue(any("no face/portrait asset" in w for w in report["warnings"]), report["warnings"])
        manifest = json.loads((base / "m.json").read_text(encoding="utf-8"))
        manifest["assets"][0]["view"] = "face"          # drop the full-body anchor, add a face
        (base / "m.json").write_text(json.dumps(manifest), encoding="utf-8")
        report = sb.asset_report(doc, base)
        self.assertTrue(any("no full-body anchor asset" in w for w in report["warnings"]), report["warnings"])
        # adding a sheet_views entry satisfies the anchor while keeping one file
        manifest["assets"].append({"id": "A-2", "type": "character", "name": "C sheet", "file": "a.png",
                                   "owner": "CH1", "view": "three_view", "sheet_views": ["front", "side", "back"]})
        (base / "m.json").write_text(json.dumps(manifest), encoding="utf-8")
        doc["shots"][0]["refs"].append("A-2")
        doc["shots"][0]["image_prompt"] += " @A-2"
        doc["shots"][1]["refs"].append("A-2")
        doc["shots"][1]["image_prompt"] += " @A-2"
        report = sb.asset_report(doc, base)
        self.assertEqual([w for w in report["warnings"] if w.startswith("coverage:")], [])

    def test_v13_manifest_fields_validated(self):
        manifest = self.manifest()
        manifest["assets"][0]["view"] = "bird_eye"
        manifest["assets"][1]["sheet_views"] = ["front", "isometric"]
        manifest["assets"][2]["label"] = "   "
        manifest["assets"][3]["variant"] = 7
        self.write_manifest(manifest)
        errors = sb.asset_report(self.doc, self.base)["errors"]
        self.assertTrue(any("view must be one of" in e for e in errors), errors)
        self.assertTrue(any("sheet_views has unknown view(s): isometric" in e for e in errors), errors)
        self.assertTrue(any("label must be a non-empty string" in e for e in errors), errors)
        self.assertTrue(any("variant must be a non-empty string" in e for e in errors), errors)

    def test_sheet_views_render_meta(self):
        manifest = self.manifest()
        manifest["assets"][1]["sheet_views"] = ["front", "side", "back"]
        self.write_manifest(manifest)
        report = sb.asset_report(self.doc, self.base)
        self.assertTrue(report["ok"], report["errors"])
        md = sb.asset_markdown(self.doc, report)
        self.assertIn("sheet: front+side+back", md)

    def test_registry_asset_must_exist(self):
        doc = copy.deepcopy(self.doc)
        doc["characters"][0]["asset"] = "A-GHOST"
        errors = sb.asset_report(doc, self.base)["errors"]
        self.assertTrue(any("characters CH1: asset A-GHOST is not in the manifest" in e for e in errors), errors)

    def test_canvas_plan_layout_and_wiring(self):
        plan = sb.canvas_plan(self.doc, "b" * 32, self.base)
        self.assertEqual(plan["schema"], "storyboard-canvas-plan/1.0")
        self.assertEqual([z["id"] for z in plan["zones"]], ["refs", "boards", "shots"])
        self.assertEqual(len(plan["referenceCards"]), 6)
        first = plan["referenceCards"][0]
        self.assertEqual(first["card"], "@图片1")
        self.assertEqual(first["assetId"], "A-L1-WIDE")
        self.assertEqual(first["views"], ["scene_wide"])
        self.assertEqual(first["wiredTo"], ["S01", "S03", "S05"])
        self.assertEqual(len(plan["nodes"]), 7)          # sheet + doc + 5 shots
        self.assertEqual((plan["nodes"][0]["x"], plan["nodes"][0]["y"]), (0, -1120))
        self.assertEqual((plan["nodes"][1]["x"], plan["nodes"][1]["y"]), (420, -1120))
        self.assertEqual((plan["nodes"][2]["x"], plan["nodes"][2]["y"]), (0, 0))
        self.assertTrue(all(n["projectId"] == "b" * 32 for n in plan["nodes"]))
        self.assertEqual(len(plan["edges"]), sum(len(s["refs"]) for s in self.doc["shots"]))
        self.assertIn({"from": "A-CH2-FACE", "to": "S04", "via": "@图片6"}, plan["edges"])
        labels = [a["label"] for a in plan["actions"]]
        for wanted in ("打组", "保存到资产", "创建副本", "创建为Skill", "重试"):
            self.assertIn(wanted, labels)
        self.assertIn("クレジット", plan["retry"]["observedError"])
        self.assertEqual(len(plan["groups"]), 2)
        self.assertIn("参考素材 · 竹林夜雨", plan["groups"][0]["name"])

    def test_canvas_plan_without_manifest(self):
        doc = copy.deepcopy(self.doc)
        doc.pop("assets_manifest")
        for shot in doc["shots"]:
            shot.pop("refs", None)
        plan = sb.canvas_plan(doc, "b" * 32, self.base)
        self.assertEqual(plan["referenceCards"], [])
        self.assertEqual(plan["edges"], [])
        self.assertEqual(len(plan["nodes"]), 6)         # doc + 5 shots, no asset sheet

    def test_canvas_plan_cli(self):
        out = self.dir / "plan.json"
        res = subprocess.run([sys.executable, str(SCRIPT), "canvas-plan", str(self.storyboard),
                              "--project-id", "c" * 32, "-o", str(out)], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        plan = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(plan["projectId"], "c" * 32)
        self.assertEqual(len(plan["nodes"]), 7)

    def test_manifest_missing_is_an_error(self):
        self.manifest_file.unlink()
        report = sb.asset_report(self.doc, self.base)
        self.assertFalse(report["ok"])
        self.assertTrue(any("assets manifest not found" in e for e in report["errors"]))
        res = subprocess.run([sys.executable, str(SCRIPT), "validate", str(self.storyboard)], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(res.returncode, 1)


if __name__ == "__main__":
    unittest.main()
