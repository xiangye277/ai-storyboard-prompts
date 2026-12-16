#!/usr/bin/env python3
"""Command-line helpers for the AI storyboard JSON format. Standard library only.

    python scripts/storyboard.py validate   <storyboard.json>
    python scripts/storyboard.py render     <storyboard.json> [-o storyboard.md]
    python scripts/storyboard.py export-csv <storyboard.json> [-o storyboard.csv]
    python scripts/storyboard.py libtv-args <storyboard.json> --project-id <uuid> [-o args.json]
    python scripts/storyboard.py prompt     <storyboard.json> <SHOT_ID> --kind image|video|negative|all
    python scripts/storyboard.py new        "<title>" [-o storyboard.json]
"""

import argparse
import csv
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "templates" / "storyboard.template.json"
SHOT_SIZES = ("大远景", "远景", "全景", "中景", "中近景", "近景", "特写", "大特写")
SHOT_ID_RE = re.compile(r"^S[0-9]{2,3}$")
REQUIRED_TOP = ("title", "logline", "style", "shots")
REQUIRED_SHOT = ("id", "scene", "shot_size", "duration_sec", "action", "image_prompt", "video_prompt")
CSV_COLUMNS = (
    "id", "scene", "shot_size", "camera_movement", "duration_sec", "location", "time_of_day",
    "characters", "action", "dialogue", "sound", "image_prompt", "video_prompt",
    "negative_prompt", "notes",
)


def load(path: Path) -> dict:
    with open(path, "r", encoding="utf-8-sig") as fh:
        doc = json.load(fh)
    if not isinstance(doc, dict):
        raise ValueError("storyboard root must be a JSON object")
    return doc


def validate(doc: dict) -> list:
    errors = []
    for key in REQUIRED_TOP:
        if key not in doc:
            errors.append(f"missing top-level field: {key}")
    for key in ("title", "logline"):
        if key in doc and not (isinstance(doc[key], str) and doc[key].strip()):
            errors.append(f"{key} must be a non-empty string")

    style = doc.get("style")
    if not isinstance(style, dict) or not (isinstance(style.get("visual"), str) and style["visual"].strip()):
        errors.append("style.visual must be a non-empty string")

    shots = doc.get("shots")
    if not isinstance(shots, list) or not shots:
        errors.append("shots must be a non-empty array")
        return errors

    seen = set()
    for index, shot in enumerate(shots):
        where = f"shots[{index}]"
        if not isinstance(shot, dict):
            errors.append(f"{where} must be an object")
            continue
        sid = shot.get("id")
        where = f"shots[{index}]({sid})" if sid else where
        if sid:
            if not isinstance(sid, str) or not SHOT_ID_RE.match(sid):
                errors.append(f"{where}: id must match S01..S999")
            elif sid in seen:
                errors.append(f"{where}: duplicate id")
            seen.add(sid)
        for key in REQUIRED_SHOT:
            if key not in shot:
                errors.append(f"{where}: missing field {key}")
        for key in ("scene", "action", "image_prompt", "video_prompt"):
            if key in shot and not (isinstance(shot[key], str) and shot[key].strip()):
                errors.append(f"{where}: {key} must be a non-empty string")
        if shot.get("shot_size") not in SHOT_SIZES:
            errors.append(f"{where}: shot_size must be one of {'/'.join(SHOT_SIZES)}")
        duration = shot.get("duration_sec")
        if not isinstance(duration, (int, float)) or isinstance(duration, bool) or not (1 <= duration <= 15):
            errors.append(f"{where}: duration_sec must be a number between 1 and 15")
        chars = shot.get("characters")
        if chars is not None and (not isinstance(chars, list) or any(not isinstance(c, str) for c in chars)):
            errors.append(f"{where}: characters must be an array of strings")
        negatives = shot.get("negative_prompt")
        if negatives is not None and not isinstance(negatives, str):
            errors.append(f"{where}: negative_prompt must be a string")
    return errors


def total_duration(doc: dict) -> float:
    return sum(s.get("duration_sec", 0) for s in doc.get("shots", []) if isinstance(s.get("duration_sec"), (int, float)))


def render_markdown(doc: dict) -> str:
    style = doc.get("style") or {}
    audio = doc.get("audio") or {}
    shots = doc.get("shots") or []
    lines = [f"# {doc.get('title', '')}", ""]
    if doc.get("logline"):
        lines += [f"> {doc['logline']}", ""]
    if doc.get("genre"):
        lines += [f"**类型**：{doc['genre']}  ", ]
    lines += [
        f"**视觉风格**：{style.get('visual', '')}  ",
        f"**画幅**：{style.get('aspect_ratio', '16:9')}  ",
    ]
    if style.get("reference"):
        lines += [f"**参考**：{style['reference']}  "]
    if style.get("palette"):
        lines += [f"**色调**：{' / '.join(style['palette'])}  "]
    if audio.get("music") or audio.get("ambience"):
        lines += [f"**声音**：{audio.get('music', '')}；{audio.get('ambience', '')}  "]
    lines += ["", f"**镜头数**：{len(shots)}　**总时长**：{total_duration(doc):g} 秒", ""]
    lines += ["| # | 场景 | 景别 | 运镜 | 时长 | 动作 |", "|---|---|---|---|---|---|"]
    for shot in shots:
        action = str(shot.get("action", "")).replace("|", "\\|").replace("\n", " ")
        if len(action) > 36:
            action = action[:35] + "…"
        lines.append(
            f"| {shot.get('id', '')} | {shot.get('scene', '')} | {shot.get('shot_size', '')} | "
            f"{shot.get('camera_movement', '')} | {shot.get('duration_sec', '')}s | {action} |"
        )
    lines.append("")
    for shot in shots:
        lines += [f"## {shot.get('id', '')} · {shot.get('shot_size', '')} · {shot.get('duration_sec', '')}s", ""]
        lines += [f"- **场景**：{shot.get('scene', '')}"]
        if shot.get("location") or shot.get("time_of_day"):
            lines += [f"- **地点 / 时间**：{shot.get('location', '')} / {shot.get('time_of_day', '')}"]
        if shot.get("camera_movement"):
            lines += [f"- **运镜**：{shot['camera_movement']}"]
        if shot.get("characters"):
            lines += [f"- **角色**：{'、'.join(shot['characters'])}"]
        lines += [f"- **动作**：{shot.get('action', '')}"]
        if shot.get("dialogue"):
            lines += [f"- **台词**：{shot['dialogue']}"]
        if shot.get("sound"):
            lines += [f"- **声音**：{shot['sound']}"]
        lines += ["", "**生图 prompt**", "", "```text", str(shot.get("image_prompt", "")), "```", ""]
        lines += ["**生视频 prompt**", "", "```text", str(shot.get("video_prompt", "")), "```", ""]
        if shot.get("negative_prompt"):
            lines += ["**负面词**", "", "```text", str(shot["negative_prompt"]), "```", ""]
        if shot.get("notes"):
            lines += [f"> 备注：{shot['notes']}", ""]
    return "\n".join(lines).rstrip() + "\n"


def export_csv(doc: dict, out: Path) -> int:
    with open(out, "w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(CSV_COLUMNS), extrasaction="ignore")
        writer.writeheader()
        for shot in doc.get("shots", []):
            row = dict(shot)
            if isinstance(row.get("characters"), list):
                row["characters"] = "、".join(row["characters"])
            writer.writerow(row)
    return len(doc.get("shots", []))


def libtv_args(doc: dict, project_id: str, key: str = "") -> dict:
    if not key:
        digest = hashlib.sha256((doc.get("title", "") + json.dumps(doc, sort_keys=True, ensure_ascii=False)).encode("utf-8")).hexdigest()[:12]
        key = f"storyboard-{digest}"
    return {
        "projectId": project_id,
        "nodeType": "text",
        "name": f"{doc.get('title', '分镜表')} · 分镜表",
        "idempotencyKey": key,
        "data": {"content": render_markdown(doc)},
        "x": 0,
        "y": 0,
    }


def find_shot(doc: dict, shot_id: str) -> dict:
    for shot in doc.get("shots", []):
        if shot.get("id") == shot_id:
            return shot
    raise SystemExit(f"shot not found: {shot_id}")


def write_out(text: str, out: str = "") -> None:
    if out:
        Path(out).write_text(text, encoding="utf-8", newline="\n")
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        print(text)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    p_validate = sub.add_parser("validate", help="check a storyboard JSON")
    p_validate.add_argument("file")
    p_validate.add_argument("--json", action="store_true", help="print a JSON report")

    p_render = sub.add_parser("render", help="render Markdown (good for humans and LibTV text nodes)")
    p_render.add_argument("file")
    p_render.add_argument("-o", "--out")

    p_csv = sub.add_parser("export-csv", help="export the shot table as CSV")
    p_csv.add_argument("file")
    p_csv.add_argument("-o", "--out", default="storyboard.csv")

    p_libtv = sub.add_parser("libtv-args", help="print create_node arguments for a LibTV cloud MCP canvas")
    p_libtv.add_argument("file")
    p_libtv.add_argument("--project-id", required=True)
    p_libtv.add_argument("--key", default="")
    p_libtv.add_argument("-o", "--out")

    p_prompt = sub.add_parser("prompt", help="print one prompt from a shot")
    p_prompt.add_argument("file")
    p_prompt.add_argument("shot")
    p_prompt.add_argument("--kind", choices=["image", "video", "negative", "all"], default="all")

    p_new = sub.add_parser("new", help="write an empty storyboard skeleton")
    p_new.add_argument("title")
    p_new.add_argument("-o", "--out", default="storyboard.json")

    args = parser.parse_args(argv)
    try:
        if args.command == "new":
            skeleton = json.loads(TEMPLATE.read_text(encoding="utf-8"))
            skeleton["title"] = args.title
            Path(args.out).write_text(json.dumps(skeleton, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
            print(f"wrote {args.out}")
            return 0

        doc = load(Path(args.file))
        if args.command == "validate":
            errors = validate(doc)
            if args.json:
                print(json.dumps({"ok": not errors, "errors": errors, "shots": len(doc.get("shots", [])), "total_duration_sec": total_duration(doc)}, ensure_ascii=False, indent=2))
            elif errors:
                for error in errors:
                    print(f"ERROR: {error}")
            else:
                print(f"OK: {len(doc.get('shots', []))} shots, {total_duration(doc):g}s total")
            return 1 if errors else 0

        if args.command == "render":
            write_out(render_markdown(doc), args.out or "")
            return 0

        if args.command == "export-csv":
            count = export_csv(doc, Path(args.out))
            print(f"wrote {args.out} ({count} shots)")
            return 0

        if args.command == "libtv-args":
            payload = libtv_args(doc, args.project_id, args.key)
            write_out(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", args.out or "")
            return 0

        if args.command == "prompt":
            shot = find_shot(doc, args.shot)
            kinds = ["image", "video", "negative"] if args.kind == "all" else [args.kind]
            for kind in kinds:
                write_out(str(shot.get(f"{kind}_prompt", "")))
            return 0
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
