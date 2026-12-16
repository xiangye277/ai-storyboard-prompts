#!/usr/bin/env python3
"""Command-line helpers for the AI storyboard JSON format. Standard library only.

    python scripts/storyboard.py validate    <storyboard.json>
    python scripts/storyboard.py gates       <storyboard.json>
    python scripts/storyboard.py render      <storyboard.json> [-o storyboard.md]
    python scripts/storyboard.py export-csv  <storyboard.json> [-o storyboard.csv]
    python scripts/storyboard.py libtv-args  <storyboard.json> --project-id <uuid> [-o args.json]
    python scripts/storyboard.py libtv-nodes <storyboard.json> --project-id <uuid> [-o nodes.json] [--doc]
    python scripts/storyboard.py prompt      <storyboard.json> <SHOT_ID> --kind image|video|frame|negative|all
    python scripts/storyboard.py new         "<title>" [-o storyboard.json]

`validate` checks the structure (same rules as schema/storyboard.schema.json plus cross-references).
`gates` adds the editorial quality gates borrowed from upstream projects (beat coverage, lock
phrases present verbatim, shot-size rhythm, dialogue budget).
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
SHOT_SIZES = (
    "大远景", "远景", "全景", "中景", "中近景", "近景", "特写", "大特写",
    "extreme wide", "wide", "full", "medium", "medium close-up", "close-up", "extreme close-up",
)
SHOT_ID_RE = re.compile(r"^S[0-9]{2,3}$")
LOCK_ID_RE = re.compile(r"^LOCK-[A-Z0-9-]+$")
REQUIRED_TOP = ("title", "logline", "style", "shots")
REQUIRED_SHOT = ("id", "scene", "shot_size", "duration_sec", "action", "image_prompt", "video_prompt")
STR_OPTIONAL_SHOT = (
    "camera_angle", "camera_movement", "lens", "lighting", "composition", "location", "time_of_day",
    "purpose", "start_state", "end_state", "blocking", "dialogue", "dialogue_speaker", "sound",
    "beat", "frame_prompt", "negative_prompt", "transition", "notes",
)
LIST_OPTIONAL_SHOT = ("characters", "props", "continuity_locks")
VAGUE_WORDS = ("masterpiece", "hyperrealistic", "8k", "8K", "ultra detailed", "award-winning")
CSV_COLUMNS = (
    "id", "scene", "beat", "shot_size", "camera_angle", "camera_movement", "lens", "composition",
    "lighting", "duration_sec", "location", "time_of_day", "characters", "props", "purpose",
    "start_state", "end_state", "blocking", "action", "dialogue", "dialogue_speaker", "sound",
    "image_prompt", "video_prompt", "frame_prompt", "negative_prompt", "continuity_locks",
    "transition", "notes",
)


def load(path: Path) -> dict:
    with open(path, "r", encoding="utf-8-sig") as fh:
        doc = json.load(fh)
    if not isinstance(doc, dict):
        raise ValueError("storyboard root must be a JSON object")
    return doc


def _is_str_list(value) -> bool:
    return isinstance(value, list) and all(isinstance(x, str) for x in value)


def validate(doc: dict) -> list:
    """Structure checks. Returns a list of human-readable error strings."""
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

    # optional registries
    lock_ids = set()
    locks = doc.get("continuity_locks")
    if locks is not None:
        if not isinstance(locks, list):
            errors.append("continuity_locks must be an array")
            locks = []
        for i, lock in enumerate(locks):
            where = f"continuity_locks[{i}]"
            if not isinstance(lock, dict):
                errors.append(f"{where} must be an object")
                continue
            lid = lock.get("id")
            if not isinstance(lid, str) or not LOCK_ID_RE.match(lid):
                errors.append(f"{where}: id must match LOCK-[A-Z0-9-]+")
            elif lid in lock_ids:
                errors.append(f"{where}: duplicate lock id {lid}")
            else:
                lock_ids.add(lid)
            if not (isinstance(lock.get("label"), str) and lock["label"].strip()):
                errors.append(f"{where}: label must be a non-empty string")
            if not (isinstance(lock.get("phrase"), str) and lock["phrase"].strip()):
                errors.append(f"{where}: phrase must be a non-empty string")
            scope = lock.get("scope", "all")
            if scope not in ("all", "shots", "images"):
                errors.append(f"{where}: scope must be all|shots|images")
            if lock.get("shots") is not None and not _is_str_list(lock.get("shots")):
                errors.append(f"{where}: shots must be an array of shot ids")

    beats = doc.get("beats")
    beat_ids = set()
    if beats is not None:
        if not isinstance(beats, list):
            errors.append("beats must be an array")
            beats = []
        for i, beat in enumerate(beats):
            where = f"beats[{i}]"
            if not isinstance(beat, dict):
                errors.append(f"{where} must be an object")
                continue
            bid = beat.get("id")
            if not isinstance(bid, str) or not bid:
                errors.append(f"{where}: id must be a non-empty string")
            elif bid in beat_ids:
                errors.append(f"{where}: duplicate beat id {bid}")
            else:
                beat_ids.add(bid)
            sec = beat.get("seconds")
            if sec is not None and (not isinstance(sec, (int, float)) or isinstance(sec, bool) or sec <= 0):
                errors.append(f"{where}: seconds must be a positive number")

    for registry, fields in (("characters", ("id", "name")), ("props", ("id", "name")), ("locations", ("id", "name"))):
        items = doc.get(registry)
        if items is None:
            continue
        if not isinstance(items, list):
            errors.append(f"{registry} must be an array")
            continue
        for i, item in enumerate(items):
            if not isinstance(item, dict):
                errors.append(f"{registry}[{i}] must be an object")
                continue
            for field in fields:
                if not (isinstance(item.get(field), str) and item[field].strip()):
                    errors.append(f"{registry}[{i}]: {field} must be a non-empty string")

    shots = doc.get("shots")
    if not isinstance(shots, list) or not shots:
        errors.append("shots must be a non-empty array")
        return errors

    shot_ids = set()
    for index, shot in enumerate(shots):
        where = f"shots[{index}]"
        if not isinstance(shot, dict):
            errors.append(f"{where} must be an object")
            continue
        sid = shot.get("id")
        where = f"shots[{index}]({sid})" if isinstance(sid, str) and sid else where
        if sid:
            if not isinstance(sid, str) or not SHOT_ID_RE.match(sid):
                errors.append(f"{where}: id must match S01..S999")
            elif sid in shot_ids:
                errors.append(f"{where}: duplicate id")
            else:
                shot_ids.add(sid)
        for key in REQUIRED_SHOT:
            if key not in shot:
                errors.append(f"{where}: missing field {key}")
        for key in ("scene", "action", "image_prompt", "video_prompt"):
            if key in shot and not (isinstance(shot[key], str) and shot[key].strip()):
                errors.append(f"{where}: {key} must be a non-empty string")
        if shot.get("shot_size") not in SHOT_SIZES:
            errors.append(f"{where}: shot_size must be one of {'/'.join(SHOT_SIZES[:8])} or an English equivalent")
        duration = shot.get("duration_sec")
        if not isinstance(duration, (int, float)) or isinstance(duration, bool) or not (1 <= duration <= 15):
            errors.append(f"{where}: duration_sec must be a number between 1 and 15")
        for key in STR_OPTIONAL_SHOT:
            if key in shot and shot[key] is not None and not isinstance(shot[key], str):
                errors.append(f"{where}: {key} must be a string")
        for key in LIST_OPTIONAL_SHOT:
            if key in shot and shot[key] is not None and not _is_str_list(shot[key]):
                errors.append(f"{where}: {key} must be an array of strings")
        for lid in (shot.get("continuity_locks") or []):
            if lid not in lock_ids:
                errors.append(f"{where}: continuity_locks references unknown lock {lid}")
        if beats is not None and shot.get("beat") and shot["beat"] not in beat_ids:
            errors.append(f"{where}: beat references unknown beat {shot['beat']}")
    for lock in (locks or []):
        for sid in (lock.get("shots") or []):
            if sid not in shot_ids:
                errors.append(f"{lock.get('id')}: shots references unknown shot {sid}")
    return errors


def gates(doc: dict) -> list:
    """Editorial quality gates. Returns [(level, message)] with level pass|warn|fail."""
    out = []
    shots = doc.get("shots") or []
    beats = doc.get("beats")
    locks = doc.get("continuity_locks") or []

    # G1 ids in order and contiguous (S01, S02, ...)
    ids = [s.get("id", "") for s in shots]
    expected = [f"S{i:02d}" for i in range(1, len(shots) + 1)]
    if ids != expected:
        out.append(("fail", f"shot ids should be sequential {expected[:3]}...{expected[-1:]} but got {ids[:4]}..."))
    else:
        out.append(("pass", f"shot ids sequential: {len(shots)} shots"))

    # G2 total duration
    total = total_duration(doc)
    if beats:
        beat_total = sum(b.get("seconds", 0) or 0 for b in beats if isinstance(b, dict))
        if abs(beat_total - total) > 0.01 and beat_total:
            out.append(("warn", f"total duration {total:g}s != sum(beats.seconds) {beat_total:g}s"))
        else:
            out.append(("pass", f"total duration {total:g}s matches beat sheet"))
    else:
        out.append(("pass", f"total duration {total:g}s"))

    # G3 beat coverage — drama-skills / novel-storyboard rule: every beat claimed exactly once, in order
    if beats:
        order = {b.get("id"): i for i, b in enumerate(beats) if isinstance(b, dict)}
        claims = [s.get("beat") for s in shots]
        missing = [bid for bid in order if bid not in claims]
        dup = sorted({bid for bid in claims if claims.count(bid) > 1})
        unknown = [bid for bid in claims if bid and bid not in order]
        seq = [order.get(bid) for bid in claims if bid in order]
        if missing or dup or unknown or seq != sorted(seq):
            detail = []
            if missing: detail.append(f"unclaimed={missing}")
            if dup: detail.append(f"claimed_twice={dup}")
            if unknown: detail.append(f"unknown={unknown}")
            if seq != sorted(seq): detail.append("claimed out of order")
            out.append(("fail", "beat coverage: " + ", ".join(detail)))
        else:
            out.append(("pass", f"beat coverage: {len(beats)} beats, each claimed once in order"))
    else:
        out.append(("warn", "no beats[] — beat coverage gate skipped"))

    # G4 continuity locks: every applicable lock phrase appears verbatim in image_prompt + video_prompt
    if locks:
        bad = []
        for lock in locks:
            lid, phrase = lock.get("id"), (lock.get("phrase") or "").strip()
            if not phrase:
                continue
            scope = lock.get("scope", "all")
            targets = []
            for shot in shots:
                if lid in (shot.get("continuity_locks") or []):
                    targets.append(shot)
                elif "shots" in lock and lock.get("shots"):
                    if shot.get("id") in lock["shots"]:
                        targets.append(shot)
                elif scope == "all":
                    targets.append(shot)
                elif scope == "images":
                    targets.append(shot)
            for shot in targets:
                for field in ("image_prompt", "video_prompt"):
                    text = (shot.get(field) or "").lower()
                    if phrase.lower() not in text:
                        bad.append(f"{shot.get('id')}.{field} lacks {lid}")
                if scope == "images" and shot.get("frame_prompt") and phrase.lower() not in shot["frame_prompt"].lower():
                    bad.append(f"{shot.get('id')}.frame_prompt lacks {lid}")
        if bad:
            out.append(("fail", "continuity lock phrases: " + "; ".join(bad[:8]) + (" …" if len(bad) > 8 else "")))
        else:
            out.append(("pass", f"continuity lock phrases: {len(locks)} locks present verbatim"))
    else:
        out.append(("warn", "no continuity_locks[] — lock gate skipped"))

    # G5 shot-size rhythm: no three identical sizes in a row
    run = 1
    rhythm_bad = []
    for i in range(1, len(shots)):
        if shots[i].get("shot_size") == shots[i - 1].get("shot_size"):
            run += 1
            if run >= 3:
                rhythm_bad.append(f"{shots[i].get('id')} ({shots[i].get('shot_size')})")
        else:
            run = 1
    if rhythm_bad:
        out.append(("warn", "shot-size rhythm: three identical sizes in a row at " + ", ".join(rhythm_bad)))
    else:
        out.append(("pass", "shot-size rhythm: no three identical sizes in a row"))

    # G6 dialogue budget — Chinese speech ~4-5 chars/sec; keep lines within duration_sec * 5 chars
    over = []
    for shot in shots:
        line = (shot.get("dialogue") or "").strip()
        if line and isinstance(shot.get("duration_sec"), (int, float)):
            budget = shot["duration_sec"] * 5
            if len(line) > budget:
                over.append(f"{shot.get('id')} line {len(line)} chars > {budget:g}s*5 budget")
    if over:
        out.append(("fail", "dialogue budget: " + "; ".join(over)))
    else:
        out.append(("pass", "dialogue budget: every line fits its shot"))

    # G7 vague words in prompts
    vague = []
    for shot in shots:
        for field in ("image_prompt", "video_prompt"):
            text = shot.get(field) or ""
            for word in VAGUE_WORDS:
                if word in text:
                    vague.append(f"{shot.get('id')}.{field}: '{word}'")
    if vague:
        out.append(("warn", "vague words in prompts: " + "; ".join(vague[:6])))
    else:
        out.append(("pass", "no vague words in prompts"))

    # G8 start/end state present
    missing_states = [s.get("id") for s in shots if not (s.get("start_state") and s.get("end_state"))]
    if missing_states:
        out.append(("warn", f"missing start_state/end_state: {missing_states}"))
    else:
        out.append(("pass", "every shot has start_state and end_state"))
    return out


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
        lines += [f"**类型**：{doc['genre']}  "]
    lines += [
        f"**视觉风格**：{style.get('visual', '')}  ",
        f"**画幅**：{style.get('aspect_ratio', '16:9')}  ",
    ]
    if style.get("lighting"):
        lines += [f"**光线基调**：{style['lighting']}  "]
    if style.get("camera"):
        lines += [f"**镜头基调**：{style['camera']}  "]
    if style.get("reference"):
        lines += [f"**参考**：{style['reference']}  "]
    if style.get("palette"):
        lines += [f"**色调**：{' / '.join(style['palette'])}  "]
    if audio.get("music") or audio.get("ambience"):
        lines += [f"**声音**：{audio.get('music', '')}；{audio.get('ambience', '')}  "]
    lines += ["", f"**镜头数**：{len(shots)}　**总时长**：{total_duration(doc):g} 秒", ""]
    if doc.get("characters"):
        lines += ["## 角色", "", "| id | 名称 | 连戏锁定词 | 说明 |", "|---|---|---|---|"]
        for c in doc["characters"]:
            lines.append(f"| {c.get('id','')} | {c.get('name','')} | {c.get('lock_phrase','')} | {c.get('description','')} |")
        lines.append("")
    if doc.get("continuity_locks"):
        lines += ["## 连戏锁", "", "| id | 对象 | 锁定词（原字进提示词） | 范围 |", "|---|---|---|---|"]
        for lock in doc["continuity_locks"]:
            lines.append(f"| {lock.get('id','')} | {lock.get('label','')} | {lock.get('phrase','')} | {lock.get('scope','all')} |")
        lines.append("")
    lines += ["## 镜头表", "", "| # | 拍 | 场景 | 景别 | 焦段 | 运镜 | 时长 | 目的 |", "|---|---|---|---|---|---|---|---|"]
    for shot in shots:
        purpose = str(shot.get("purpose", "")).replace("|", "\\|").replace("\n", " ")
        if len(purpose) > 30:
            purpose = purpose[:29] + "…"
        lines.append(
            f"| {shot.get('id','')} | {shot.get('beat','')} | {shot.get('scene','')} | {shot.get('shot_size','')} | "
            f"{shot.get('lens','')} | {shot.get('camera_movement','')} | {shot.get('duration_sec','')}s | {purpose} |"
        )
    lines.append("")
    for shot in shots:
        lines += [f"## {shot.get('id','')} · {shot.get('shot_size','')} · {shot.get('duration_sec','')}s", ""]
        lines += [f"- **场景**：{shot.get('scene','')}" + (f"　**拍**：{shot['beat']}" if shot.get("beat") else "")]
        if shot.get("location") or shot.get("time_of_day"):
            lines += [f"- **地点 / 时间**：{shot.get('location','')} / {shot.get('time_of_day','')}"]
        if shot.get("purpose"):
            lines += [f"- **目的**：{shot['purpose']}"]
        if shot.get("shot_size") or shot.get("lens") or shot.get("camera_angle"):
            lines += [f"- **景别/焦段/机位**：{shot.get('shot_size','')} / {shot.get('lens','')} / {shot.get('camera_angle','')}"]
        if shot.get("camera_movement"):
            lines += [f"- **运镜**：{shot['camera_movement']}"]
        if shot.get("composition"):
            lines += [f"- **构图**：{shot['composition']}"]
        if shot.get("lighting"):
            lines += [f"- **光线**：{shot['lighting']}"]
        if shot.get("characters"):
            lines += [f"- **角色**：{'、'.join(shot['characters'])}"]
        if shot.get("props"):
            lines += [f"- **道具**：{'、'.join(shot['props'])}"]
        if shot.get("start_state"):
            lines += [f"- **起点**：{shot['start_state']}"]
        lines += [f"- **动作**：{shot.get('action', '')}"]
        if shot.get("end_state"):
            lines += [f"- **终点**：{shot['end_state']}"]
        if shot.get("blocking"):
            lines += [f"- **调度**：{shot['blocking']}"]
        if shot.get("dialogue"):
            speaker = f"{shot['dialogue_speaker']}：" if shot.get("dialogue_speaker") else ""
            lines += [f"- **台词**：{speaker}{shot['dialogue']}"]
        if shot.get("sound"):
            lines += [f"- **声音**：{shot['sound']}"]
        if shot.get("continuity_locks"):
            lines += [f"- **连戏锁**：{'、'.join(shot['continuity_locks'])}"]
        lines += ["", "**生图 prompt**", "", "```text", str(shot.get("image_prompt", "")), "```", ""]
        lines += ["**生视频 prompt**", "", "```text", str(shot.get("video_prompt", "")), "```", ""]
        if shot.get("frame_prompt"):
            lines += ["**分镜图 prompt**", "", "```text", str(shot["frame_prompt"]), "```", ""]
        if shot.get("negative_prompt"):
            lines += ["**负面词**", "", "```text", str(shot["negative_prompt"]), "```", ""]
        if shot.get("transition"):
            lines += [f"**转场**：{shot['transition']}"]
        if shot.get("notes"):
            lines += [f"> 备注：{shot['notes']}"]
        lines.append("")
    if doc.get("beats"):
        lines += ["## 拍（节拍覆盖）", "", "| 拍 | 场景 | 秒 | 内容 |", "|---|---|---|---|"]
        for b in doc["beats"]:
            lines.append(f"| {b.get('id','')} | {b.get('scene','')} | {b.get('seconds','')} | {b.get('description','')} |")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def export_csv(doc: dict, out: Path) -> int:
    with open(out, "w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(CSV_COLUMNS), extrasaction="ignore")
        writer.writeheader()
        for shot in doc.get("shots", []):
            row = dict(shot)
            for key in ("characters", "props", "continuity_locks"):
                if isinstance(row.get(key), list):
                    row[key] = "、".join(row[key])
            writer.writerow(row)
    return len(doc.get("shots", []))


def _digest(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:12]


def libtv_args(doc: dict, project_id: str, key: str = "") -> dict:
    if not key:
        key = f"storyboard-{_digest(doc.get('title', ''), json.dumps(doc, sort_keys=True, ensure_ascii=False))}"
    return {
        "projectId": project_id,
        "nodeType": "text",
        "name": f"{doc.get('title', '分镜表')} · 分镜表",
        "idempotencyKey": key,
        "data": {"content": render_markdown(doc)},
        "x": 0,
        "y": 0,
    }


def libtv_nodes(doc: dict, project_id: str, include_doc: bool = False) -> list:
    """One text node per shot (plus an optional storyboard doc node), laid out in a grid."""
    out = []
    if include_doc:
        out.append(libtv_args(doc, project_id))
    cols = 3
    for i, shot in enumerate(doc.get("shots", [])):
        lines = [f"## {shot.get('id')} · {shot.get('shot_size')} · {shot.get('duration_sec')}s"]
        for label, key in (("场景", "scene"), ("目的", "purpose"), ("动作", "action"), ("台词", "dialogue")):
            if shot.get(key):
                lines.append(f"- {label}：{shot[key]}")
        if shot.get("frame_prompt"):
            lines += ["", "**分镜图 prompt**", shot["frame_prompt"]]
        lines += ["", "**生图 prompt**", str(shot.get("image_prompt", "")), "", "**生视频 prompt**", str(shot.get("video_prompt", ""))]
        content = "\n".join(lines)
        out.append({
            "projectId": project_id,
            "nodeType": "text",
            "name": f"{shot.get('id')} · {shot.get('shot_size')}",
            "idempotencyKey": f"shot-{shot.get('id')}-{_digest(content)[:8]}",
            "data": {"content": content},
            "x": (i % cols) * 420,
            "y": (i // cols) * 560,
        })
    return out


def find_shot(doc: dict, shot_id: str) -> dict:
    for shot in doc.get("shots", []):
        if shot.get("id") == shot_id:
            return shot
    raise SystemExit(f"shot not found: {shot_id}")


def write_out(text: str, out: str = "") -> None:
    if out:
        with open(out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stdout.buffer.write((text if text.endswith("\n") else text + "\n").encode("utf-8"))
        sys.stdout.buffer.flush()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    p_validate = sub.add_parser("validate", help="check a storyboard JSON")
    p_validate.add_argument("file")
    p_validate.add_argument("--json", action="store_true", help="print a JSON report")

    p_gates = sub.add_parser("gates", help="run editorial quality gates")
    p_gates.add_argument("file")
    p_gates.add_argument("--json", action="store_true")

    p_render = sub.add_parser("render", help="render Markdown (good for humans and LibTV text nodes)")
    p_render.add_argument("file")
    p_render.add_argument("-o", "--out")

    p_csv = sub.add_parser("export-csv", help="export the shot table as CSV")
    p_csv.add_argument("file")
    p_csv.add_argument("-o", "--out", default="storyboard.csv")

    p_libtv = sub.add_parser("libtv-args", help="print create_node arguments for one LibTV canvas node")
    p_libtv.add_argument("file")
    p_libtv.add_argument("--project-id", required=True)
    p_libtv.add_argument("--key", default="")
    p_libtv.add_argument("-o", "--out")

    p_nodes = sub.add_parser("libtv-nodes", help="print one create_node argument block per shot")
    p_nodes.add_argument("file")
    p_nodes.add_argument("--project-id", required=True)
    p_nodes.add_argument("--doc", action="store_true", help="also include the full storyboard doc node at (0,0)")
    p_nodes.add_argument("-o", "--out")

    p_prompt = sub.add_parser("prompt", help="print one prompt from a shot")
    p_prompt.add_argument("file")
    p_prompt.add_argument("shot")
    p_prompt.add_argument("--kind", choices=["image", "video", "frame", "negative", "all"], default="all")

    p_new = sub.add_parser("new", help="write an empty storyboard skeleton")
    p_new.add_argument("title")
    p_new.add_argument("-o", "--out", default="storyboard.json")

    args = parser.parse_args(argv)
    try:
        if args.command == "new":
            skeleton = json.loads(TEMPLATE.read_text(encoding="utf-8"))
            skeleton["title"] = args.title
            with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(json.dumps(skeleton, ensure_ascii=False, indent=2) + "\n")
            print(f"wrote {args.out}")
            return 0

        doc = load(Path(args.file))
        if args.command == "validate":
            errors = validate(doc)
            if args.json:
                payload = {"ok": not errors, "errors": errors, "shots": len(doc.get("shots", [])), "total_duration_sec": total_duration(doc)}
                write_out(json.dumps(payload, ensure_ascii=False, indent=2))
            elif errors:
                for error in errors:
                    print(f"ERROR: {error}")
            else:
                print(f"OK: {len(doc.get('shots', []))} shots, {total_duration(doc):g}s total")
            return 1 if errors else 0

        if args.command == "gates":
            results = gates(doc)
            fails = [m for lvl, m in results if lvl == "fail"]
            warns = [m for lvl, m in results if lvl == "warn"]
            if args.json:
                write_out(json.dumps({"ok": not fails, "gates": [{"level": l, "message": m} for l, m in results]}, ensure_ascii=False, indent=2))
            else:
                for level, message in results:
                    print(f"[{level.upper()}] {message}")
                print(f"\n{'PASS' if not fails else 'FAIL'}: {len(results) - len(fails) - len(warns)} pass, {len(warns)} warn, {len(fails)} fail")
            return 1 if fails else 0

        if args.command == "render":
            write_out(render_markdown(doc), args.out or "")
            return 0

        if args.command == "export-csv":
            count = export_csv(doc, Path(args.out))
            print(f"wrote {args.out} ({count} shots)")
            return 0

        if args.command == "libtv-args":
            payload = libtv_args(doc, args.project_id, args.key)
            write_out(json.dumps(payload, ensure_ascii=False, indent=2), args.out or "")
            return 0

        if args.command == "libtv-nodes":
            payload = libtv_nodes(doc, args.project_id, include_doc=args.doc)
            write_out(json.dumps(payload, ensure_ascii=False, indent=2), args.out or "")
            return 0

        if args.command == "prompt":
            shot = find_shot(doc, args.shot)
            kinds = ["image", "video", "frame", "negative"] if args.kind == "all" else [args.kind]
            for kind in kinds:
                write_out(str(shot.get(f"{kind}_prompt", "")))
            return 0
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
