#!/usr/bin/env python3
"""Command-line helpers for the AI storyboard JSON format. Standard library only.

    python scripts/storyboard.py validate    <storyboard.json> [--no-assets]
    python scripts/storyboard.py assets      <storyboard.json> [--manifest PATH] [--pin]
    python scripts/storyboard.py canvas-plan <storyboard.json> --project-id <uuid> [-o plan.json]
    python scripts/storyboard.py gates       <storyboard.json>
    python scripts/storyboard.py render      <storyboard.json> [-o storyboard.md]
    python scripts/storyboard.py export-csv  <storyboard.json> [-o storyboard.csv]
    python scripts/storyboard.py libtv-args  <storyboard.json> --project-id <uuid> [-o args.json]
    python scripts/storyboard.py libtv-nodes <storyboard.json> --project-id <uuid> [-o nodes.json] [--doc]
    python scripts/storyboard.py prompt      <storyboard.json> <SHOT_ID> --kind image|video|frame|negative|all
    python scripts/storyboard.py new         "<title>" [-o storyboard.json]

`validate` checks the structure (same rules as schema/storyboard.schema.json plus cross-references)
and, when `assets_manifest` is set, the local asset layer: files exist, sha256 matches the pinned
hash, shot refs and `@ASSET-ID` tokens line up.
`assets` prints the resolved asset table (mapping to `@图片N`, staleness); `--pin` writes current
sha256 hashes back into the manifest.
`canvas-plan` lays the storyboard out the way reference-first canvases do: a left reference zone
(one card per asset, wired to the shots that cite it), boards on top, one generation node per shot
in a 3-column grid, plus groups / canvas actions / retry rule.
`gates` adds the editorial quality gates borrowed from upstream projects (beat coverage, lock
phrases present verbatim, shot-size rhythm, dialogue budget, asset freshness).
"""

import argparse
import csv
import hashlib
import json
import re
import sys
from datetime import date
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
LIST_OPTIONAL_SHOT = ("characters", "props", "continuity_locks", "refs")
VAGUE_WORDS = ("masterpiece", "hyperrealistic", "8k", "8K", "ultra detailed", "award-winning")
CSV_COLUMNS = (
    "id", "scene", "beat", "shot_size", "camera_angle", "camera_movement", "lens", "composition",
    "lighting", "duration_sec", "location", "time_of_day", "characters", "props", "refs", "purpose",
    "start_state", "end_state", "blocking", "action", "dialogue", "dialogue_speaker", "sound",
    "image_prompt", "video_prompt", "frame_prompt", "negative_prompt", "continuity_locks",
    "transition", "notes",
)
ASSET_SCHEMA = "storyboard-assets/1.0"
ASSET_TYPES = ("character", "prop", "location", "style", "voice", "other")
ASSET_STATUSES = ("ready", "planned", "stale", "rejected")
ASSET_VIEWS = (
    "front_full", "front", "side_90", "side", "back", "face", "portrait", "full_body",
    "three_view", "outfit", "prop", "scene_wide", "scene", "detail", "style", "voice", "other",
)
ASSET_ID_RE = re.compile(r"^[A-Z][A-Z0-9_-]*$")
REF_TOKEN_RE = re.compile(r"@([A-Z][A-Z0-9_-]*)")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
PROMPT_FIELDS = ("image_prompt", "video_prompt", "frame_prompt")


def load(path: Path) -> dict:
    with open(path, "r", encoding="utf-8-sig") as fh:
        doc = json.load(fh)
    if not isinstance(doc, dict):
        raise ValueError("storyboard root must be a JSON object")
    return doc


def _is_str_list(value) -> bool:
    return isinstance(value, list) and all(isinstance(x, str) for x in value)


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def manifest_path(doc: dict, base_dir="", override: str = ""):
    """Resolve the assets manifest: --manifest wins, else doc.assets_manifest relative to base_dir."""
    if override:
        return Path(override)
    rel = doc.get("assets_manifest")
    if not (isinstance(rel, str) and rel.strip()):
        return None
    path = Path(rel)
    if path.is_absolute():
        return path
    return ((Path(base_dir) if base_dir else Path(".")) / path).resolve()


def load_manifest(path: Path) -> dict:
    with open(path, "r", encoding="utf-8-sig") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError("assets manifest root must be a JSON object")
    return data


def ref_mapping(doc: dict) -> dict:
    """Assign 图片 numbers in first-use order across shots: {asset_id: 1..N}."""
    mapping = {}
    for shot in doc.get("shots", []) or []:
        for rid in (shot.get("refs") or []):
            if isinstance(rid, str) and rid not in mapping:
                mapping[rid] = len(mapping) + 1
    return mapping


def substitute_refs(text: str, mapping: dict) -> str:
    """Turn @ASSET-ID tokens into @图片N (canvas / Seedance upload numbering)."""
    if not text:
        return text
    return REF_TOKEN_RE.sub(
        lambda m: f"@图片{mapping[m.group(1)]}" if m.group(1) in mapping else m.group(0), text
    )


def asset_report(doc: dict, base_dir="", manifest_override: str = "") -> dict:
    """Resolve the self-use asset layer against the storyboard.

    Checks: manifest shape, ids, files on disk, pinned sha256 (staleness), shot refs, @tokens in
    prompts and lock_phrase agreement with the storyboard registries.
    """
    report = {
        "ok": True, "manifest": None, "assets": [], "errors": [], "warnings": [],
        "mapping": ref_mapping(doc), "used_by": {}, "unused": [],
    }
    errors, warnings = report["errors"], report["warnings"]
    mpath = manifest_path(doc, base_dir, manifest_override)
    if mpath is None:
        return report
    report["manifest"] = str(mpath)
    if not mpath.is_file():
        errors.append(f"assets manifest not found: {mpath}")
        report["ok"] = False
        return report
    try:
        manifest = load_manifest(mpath)
    except (OSError, ValueError) as exc:
        errors.append(f"assets manifest unreadable: {exc}")
        report["ok"] = False
        return report
    if manifest.get("schema") != ASSET_SCHEMA:
        errors.append(f'assets manifest: schema must be "{ASSET_SCHEMA}"')
    raw_assets = manifest.get("assets")
    if not isinstance(raw_assets, list):
        errors.append("assets manifest: assets must be an array")
        raw_assets = []

    owners = {}
    owner_kind = {}
    for registry in ("characters", "props", "locations"):
        for item in (doc.get(registry) or []):
            if isinstance(item, dict) and isinstance(item.get("id"), str):
                owners[item["id"]] = item
                owner_kind[item["id"]] = registry

    mdir = mpath.parent
    by_id = {}
    entries = []
    for i, item in enumerate(raw_assets):
        where = f"assets[{i}]"
        if not isinstance(item, dict):
            errors.append(f"{where} must be an object")
            continue
        aid = item.get("id")
        if not isinstance(aid, str) or not ASSET_ID_RE.match(aid):
            errors.append(f"{where}: id must match [A-Z][A-Z0-9_-]*")
            continue
        where = f"asset {aid}"
        if aid in by_id:
            errors.append(f"{where}: duplicate asset id")
            continue
        by_id[aid] = item
        status = item.get("status", "ready")
        entry = {
            "id": aid, "type": item.get("type"), "name": item.get("name"), "status": status,
            "file": item.get("file"), "sha256": item.get("sha256"), "exists": None, "sha_ok": None,
            "owner": item.get("owner"), "tier": item.get("tier"), "view": item.get("view"),
            "prompt": item.get("prompt"), "parent": item.get("parent"),
            "label": item.get("label"), "variant": item.get("variant"),
            "sheet_views": item.get("sheet_views"),
        }
        entries.append(entry)
        if item.get("type") not in ASSET_TYPES:
            errors.append(f"{where}: type must be one of {'|'.join(ASSET_TYPES)}")
        if not (isinstance(item.get("name"), str) and item["name"].strip()):
            errors.append(f"{where}: name must be a non-empty string")
        if status not in ASSET_STATUSES:
            errors.append(f"{where}: status must be one of {'|'.join(ASSET_STATUSES)}")
        tier = item.get("tier")
        if tier is not None and (not isinstance(tier, int) or isinstance(tier, bool) or not 1 <= tier <= 4):
            errors.append(f"{where}: tier must be an integer 1-4")
        for key in ("label", "variant"):
            if item.get(key) is not None and not (isinstance(item.get(key), str) and item[key].strip()):
                errors.append(f"{where}: {key} must be a non-empty string")
        view = item.get("view")
        if view is not None and view not in ASSET_VIEWS:
            errors.append(f"{where}: view must be one of {'|'.join(ASSET_VIEWS)}")
        sheet_views = item.get("sheet_views")
        if sheet_views is not None:
            if not _is_str_list(sheet_views) or not sheet_views:
                errors.append(f"{where}: sheet_views must be a non-empty array of view names")
            else:
                bad_views = [v for v in sheet_views if v not in ASSET_VIEWS]
                if bad_views:
                    errors.append(f"{where}: sheet_views has unknown view(s): {', '.join(bad_views)}")
        owner = item.get("owner")
        if owner is not None:
            if not isinstance(owner, str) or owner not in owners:
                errors.append(f"{where}: owner {owner!r} is not a characters/props/locations id in the storyboard")
            else:
                want = owners[owner].get("lock_phrase")
                got = item.get("lock_phrase")
                if isinstance(want, str) and want.strip() and isinstance(got, str) and got.strip() and want.strip() != got.strip():
                    errors.append(f"{where}: lock_phrase differs from {owner}.lock_phrase")
        fpath = None
        frel = item.get("file")
        if frel is not None and not (isinstance(frel, str) and frel.strip()):
            errors.append(f"{where}: file must be a non-empty string")
        elif isinstance(frel, str):
            fpath = Path(frel)
            if not fpath.is_absolute():
                fpath = mdir / fpath
        if status in ("ready", "stale"):
            if fpath is None:
                errors.append(f"{where}: file is required when status is {status}")
            else:
                entry["exists"] = fpath.is_file()
                if not entry["exists"]:
                    errors.append(f"{where}: file not found: {frel}")
                else:
                    actual = file_sha256(fpath)
                    entry["actual_sha256"] = actual
                    pinned = item.get("sha256")
                    if isinstance(pinned, str) and SHA256_RE.match(pinned):
                        entry["sha_ok"] = actual == pinned
                        if actual != pinned:
                            errors.append(
                                f"{where}: STALE - {frel} changed since it was pinned "
                                "(review, regenerate affected prompts, then `storyboard.py assets --pin`)"
                            )
                    elif pinned is not None:
                        errors.append(f"{where}: sha256 must be 64 lowercase hex characters")
                    else:
                        warnings.append(f"{where}: no sha256 pinned — staleness cannot be detected")
        elif status == "planned" and fpath is not None and fpath.is_file():
            entry["exists"] = True
            entry["actual_sha256"] = file_sha256(fpath)
    report["assets"] = entries

    # parent chains (derived views hang off an anchor)
    for entry in entries:
        parent = entry.get("parent")
        if parent is None:
            continue
        if not isinstance(parent, str) or parent not in by_id:
            errors.append(f"asset {entry['id']}: parent {parent!r} is not an asset id")
            continue
        seen, cur = {entry["id"]}, parent
        while cur is not None and cur in by_id and cur not in seen:
            seen.add(cur)
            cur = by_id[cur].get("parent")
        if cur in seen:
            errors.append(f"asset {entry['id']}: parent chain loops")

    # shot refs + prompt tokens
    used_by = {}
    for shot in doc.get("shots", []) or []:
        if not isinstance(shot, dict):
            continue
        sid = shot.get("id", "?")
        refs = shot.get("refs") or []
        if not _is_str_list(refs):
            errors.append(f"{sid}: refs must be an array of asset ids")
            refs = []
        for rid in refs:
            if rid not in by_id:
                errors.append(f"{sid}: refs unknown asset {rid}")
                continue
            used_by.setdefault(rid, []).append(sid)
            status = by_id[rid].get("status", "ready")
            if status in ("planned", "rejected"):
                errors.append(f"{sid}: references asset {rid} whose status is {status}")
        texts = " ".join(str(shot.get(field) or "") for field in PROMPT_FIELDS)
        tokens = set(REF_TOKEN_RE.findall(texts))
        for token in sorted(tokens - set(refs)):
            errors.append(f"{sid}: prompt token @{token} is not listed in refs")
        for rid in refs:
            if rid in by_id and rid not in tokens:
                warnings.append(f"{sid}: ref {rid} is never mentioned as @{rid} in its prompts")
    for registry in ("characters", "props", "locations"):
        for item in (doc.get(registry) or []):
            if not isinstance(item, dict):
                continue
            aid = item.get("asset")
            if isinstance(aid, str) and aid and aid not in by_id:
                errors.append(f"{registry} {item.get('id')}: asset {aid} is not in the manifest")
    report["used_by"] = used_by
    report["unused"] = [aid for aid in by_id if aid not in used_by]
    for aid in report["unused"]:
        warnings.append(f"asset {aid}: in manifest but never referenced by a shot")

    # coverage (warnings): characters / scenes that recur across shots need the sheet set the
    # canvases rely on (face + full body; scene anchor), otherwise close-ups drift or layouts flip.
    def _views_of(entry):
        views = set()
        if isinstance(entry.get("view"), str):
            views.add(entry["view"])
        for v in (entry.get("sheet_views") or []):
            if isinstance(v, str):
                views.add(v)
        return views

    owner_entries = {}
    for entry in entries:
        owner = entry.get("owner")
        if isinstance(owner, str) and owner:
            owner_entries.setdefault(owner, []).append(entry)
    owner_shots = {}
    for aid, shots in used_by.items():
        owner = by_id.get(aid, {}).get("owner")
        if isinstance(owner, str) and owner:
            owner_shots.setdefault(owner, set()).update(shots)
    for owner, kind in owner_kind.items():
        shots = owner_shots.get(owner, set())
        if len(shots) < 2:
            continue
        views = set()
        for entry in owner_entries.get(owner, []):
            if entry.get("status") not in ("planned", "rejected"):
                views |= _views_of(entry)
        if kind == "characters":
            if not views & {"front_full", "front", "full_body", "three_view"}:
                warnings.append(f"coverage: character {owner} is used by {len(shots)} shots but has no full-body anchor asset")
            if not views & {"face", "portrait"}:
                warnings.append(
                    f"coverage: character {owner} is used by {len(shots)} shots but has no face/portrait asset - close-ups will drift"
                )
        elif kind == "locations" and not views & {"scene_wide", "scene"}:
            warnings.append(f"coverage: location {owner} is used by {len(shots)} shots but has no scene anchor asset")
    report["ok"] = not errors
    return report


def validate_assets(doc: dict, base_dir="", manifest_override: str = "") -> list:
    if manifest_path(doc, base_dir, manifest_override) is None:
        return []
    return asset_report(doc, base_dir, manifest_override)["errors"]


def pin_assets(doc: dict, base_dir="", manifest_override: str = "") -> int:
    """Write current sha256 (+updated_at) for every manifest asset whose file exists."""
    mpath = manifest_path(doc, base_dir, manifest_override)
    if mpath is None or not mpath.is_file():
        raise ValueError("assets manifest not found")
    manifest = load_manifest(mpath)
    mdir = mpath.parent
    today = date.today().isoformat()
    count = 0
    for item in manifest.get("assets") or []:
        if not isinstance(item, dict):
            continue
        frel = item.get("file")
        if not (isinstance(frel, str) and frel.strip()):
            continue
        fpath = Path(frel)
        if not fpath.is_absolute():
            fpath = mdir / fpath
        if not fpath.is_file():
            continue
        item["sha256"] = file_sha256(fpath)
        item["updated_at"] = today
        if item.get("status") in ("planned", "stale") or item.get("status") not in ASSET_STATUSES:
            item["status"] = "ready"
        count += 1
    with open(mpath, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    return count


def _asset_by_id(report: dict) -> dict:
    return {a["id"]: a for a in report.get("assets", [])}


def asset_markdown(doc: dict, report: dict) -> str:
    """The 素材上传清单 section: image number -> asset -> file, plus per-asset prompts."""
    mapping = report.get("mapping") or {}
    if not mapping:
        return ""
    by_id = _asset_by_id(report)
    used_by = report.get("used_by") or {}
    lines = [
        "## 素材上传清单", "",
        "> 先按编号把本地素材上传到画布 / 模型，再跑提示词；提示词里的 `@图片N` 就是下表第 N 项"
        "（按首次引用顺序编号，增删素材会自动重排）。文件与 sha256 由 `storyboard.py assets` 校验。", "",
        "| 编号 | 素材 id | 类型 | 名称 | 标签·造型 | 文件 | 用于镜头 |", "|---|---|---|---|---|---|---|",
    ]
    ordered = sorted(mapping.items(), key=lambda kv: kv[1])
    for aid, n in ordered:
        a = by_id.get(aid, {})
        shots = "、".join(used_by.get(aid, []))
        extra = " / ".join(str(x) for x in (a.get("label"), a.get("variant")) if x) or "—"
        lines.append(
            f"| @图片{n} | {aid} | {a.get('type','')} | {a.get('name','')} | {extra} | {a.get('file') or '—'} | {shots} |"
        )
    prompts = [(n, aid, by_id.get(aid, {})) for aid, n in ordered if by_id.get(aid, {}).get("prompt")]
    if prompts:
        lines += ["", "### 素材 prompt（重新生成 / 补图时用）", ""]
        for n, aid, a in prompts:
            sheet = a.get("sheet_views")
            meta = "，".join(str(x) for x in (
                a.get("type"), f"tier {a['tier']}" if a.get("tier") else None, a.get("view"),
                a.get("variant"), ("sheet: " + "+".join(sheet)) if sheet else None,
            ) if x)
            lines += [f"- **@图片{n} · {aid}**（{meta}）", "", "```text", str(a["prompt"]), "```", ""]
    lines.append("")
    return "\n".join(lines)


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
    if doc.get("assets_manifest") not in (None, "") and not (
        isinstance(doc["assets_manifest"], str) and doc["assets_manifest"].strip()
    ):
        errors.append("assets_manifest must be a non-empty path string")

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
            if item.get("asset") is not None and not (isinstance(item.get("asset"), str) and item["asset"].strip()):
                errors.append(f"{registry}[{i}]: asset must be an asset id string")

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


def gates(doc: dict, base_dir="") -> list:
    """Editorial quality gates. Returns [(level, message)] with level pass|warn|fail.

    When the doc declares `assets_manifest` (and base_dir lets us resolve it) a ninth gate checks
    the self-use asset layer: files exist, sha256 fresh, refs and @tokens agree.
    """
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

    # G9 asset layer (only when declared)
    if manifest_path(doc, base_dir) is not None:
        report = asset_report(doc, base_dir)
        if report["ok"]:
            linked = sum(1 for s in shots if isinstance(s, dict) and s.get("refs"))
            out.append((
                "pass",
                f"asset layer: {len(report['assets'])} assets in manifest, {len(report['mapping'])} linked, "
                f"{linked} shots with refs, sha256 fresh",
            ))
        else:
            detail = "; ".join(report["errors"][:3]) + (" …" if len(report["errors"]) > 3 else "")
            out.append(("fail", f"asset layer: {detail}"))
    return out


def total_duration(doc: dict) -> float:
    return sum(s.get("duration_sec", 0) for s in doc.get("shots", []) if isinstance(s.get("duration_sec"), (int, float)))


def render_markdown(doc: dict, base_dir="", manifest_override: str = "") -> str:
    style = doc.get("style") or {}
    audio = doc.get("audio") or {}
    shots = doc.get("shots") or []
    report = asset_report(doc, base_dir, manifest_override) if manifest_path(doc, base_dir, manifest_override) else None
    mapping = (report or {}).get("mapping") or {}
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
    if report and report.get("mapping"):
        lines.append(asset_markdown(doc, report))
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
        if shot.get("refs"):
            by_id = _asset_by_id(report or {})
            refs_txt = "；".join(
                f"@图片{mapping.get(rid, '?')} = {rid}" + (f"（{by_id[rid]['name']}）" if by_id.get(rid, {}).get("name") else "")
                for rid in shot["refs"]
            )
            lines += [f"- **素材**：{refs_txt}"]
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
        lines += ["", "**生图 prompt**", "", "```text", substitute_refs(str(shot.get("image_prompt", "")), mapping), "```", ""]
        lines += ["**生视频 prompt**", "", "```text", substitute_refs(str(shot.get("video_prompt", "")), mapping), "```", ""]
        if shot.get("frame_prompt"):
            lines += ["**分镜图 prompt**", "", "```text", substitute_refs(str(shot["frame_prompt"]), mapping), "```", ""]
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
            for key in ("characters", "props", "continuity_locks", "refs"):
                if isinstance(row.get(key), list):
                    row[key] = "、".join(row[key])
            writer.writerow(row)
    return len(doc.get("shots", []))


def _digest(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:12]


def libtv_args(doc: dict, project_id: str, key: str = "", base_dir="", manifest_override: str = "") -> dict:
    if not key:
        key = f"storyboard-{_digest(doc.get('title', ''), json.dumps(doc, sort_keys=True, ensure_ascii=False))}"
    return {
        "projectId": project_id,
        "nodeType": "text",
        "name": f"{doc.get('title', '分镜表')} · 分镜表",
        "idempotencyKey": key,
        "data": {"content": render_markdown(doc, base_dir, manifest_override)},
        "x": 0,
        "y": 0,
    }


def libtv_nodes(doc: dict, project_id: str, include_doc: bool = False, base_dir="", manifest_override: str = "") -> list:
    """Canvas nodes: optional asset sheet, optional storyboard doc, then one text node per shot.

    Nodes are laid out in a 3-column grid; the asset sheet sits one row above. With an assets
    manifest every shot node lists its @图片N mapping so uploads can be checked off on the canvas.
    """
    out = []
    report = asset_report(doc, base_dir, manifest_override) if manifest_path(doc, base_dir, manifest_override) else None
    mapping = (report or {}).get("mapping") or {}
    by_id = _asset_by_id(report or {})
    if report and mapping:
        content = asset_markdown(doc, report)
        out.append({
            "projectId": project_id,
            "nodeType": "text",
            "name": f"{doc.get('title', '项目')} · 素材上传清单",
            "idempotencyKey": f"assets-{_digest(content)[:8]}",
            "data": {"content": content},
            "x": 0,
            "y": -560,
        })
    if include_doc:
        args = libtv_args(doc, project_id, base_dir=base_dir, manifest_override=manifest_override)
        args["x"], args["y"] = 420, -560
        out.append(args)
    cols = 3
    for i, shot in enumerate(doc.get("shots", [])):
        lines = [f"## {shot.get('id')} · {shot.get('shot_size')} · {shot.get('duration_sec')}s"]
        for label, key in (("场景", "scene"), ("目的", "purpose"), ("动作", "action"), ("台词", "dialogue")):
            if shot.get(key):
                lines.append(f"- {label}：{shot[key]}")
        if shot.get("refs"):
            refs_txt = "；".join(
                f"@图片{mapping.get(rid, '?')} = {rid}" + (f" {by_id[rid]['name']}" if by_id.get(rid, {}).get("name") else "")
                for rid in shot["refs"]
            )
            lines.append(f"- 素材：{refs_txt}")
        if shot.get("frame_prompt"):
            lines += ["", "**分镜图 prompt**", substitute_refs(shot["frame_prompt"], mapping)]
        lines += [
            "", "**生图 prompt**", substitute_refs(str(shot.get("image_prompt", "")), mapping),
            "", "**生视频 prompt**", substitute_refs(str(shot.get("video_prompt", "")), mapping),
        ]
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


def canvas_plan(doc: dict, project_id: str, base_dir="", manifest_override: str = "") -> dict:
    """Canvas layout plan: reference zone -> per-shot generation columns, with wiring.

    Mirrors the reference-first canvases people actually build: references stacked in a grouped
    zone on the left (face / turnaround sheets / props / scenes), boards on top, one generation
    node per shot in a 3-column grid on the right, and one wire per (asset, shot) reference so
    the fan-out is readable at a glance.
    """
    report = asset_report(doc, base_dir, manifest_override) if manifest_path(doc, base_dir, manifest_override) else None
    mapping = (report or {}).get("mapping") or {}
    by_id = _asset_by_id(report or {})
    used_by = (report or {}).get("used_by") or {}
    nodes = libtv_nodes(doc, project_id, include_doc=True, base_dir=base_dir, manifest_override=manifest_override)
    for node in nodes:
        key = node.get("idempotencyKey", "")
        if key.startswith("assets-"):
            node["x"], node["y"] = 0, -1120
        elif key.startswith("storyboard-"):
            node["x"], node["y"] = 420, -1120
    reference_cards = []
    for i, (aid, n) in enumerate(sorted(mapping.items(), key=lambda kv: kv[1])):
        a = by_id.get(aid, {})
        views = [v for v in ([a.get("view")] if a.get("view") else []) + list(a.get("sheet_views") or []) if v]
        reference_cards.append({
            "card": f"@图片{n}",
            "assetId": aid,
            "label": a.get("label") or a.get("name"),
            "type": a.get("type"),
            "file": a.get("file"),
            "tier": a.get("tier"),
            "variant": a.get("variant"),
            "views": views,
            "x": -1260 + (i % 2) * 420,
            "y": (i // 2) * 560,
            "wiredTo": used_by.get(aid, []),
        })
    edges = []
    for shot in doc.get("shots", []) or []:
        if not isinstance(shot, dict):
            continue
        for rid in (shot.get("refs") or []):
            edges.append({"from": rid, "to": shot.get("id"), "via": f"@图片{mapping.get(rid, '?')}"})
    title = doc.get("title", "项目")
    plan = {
        "schema": "storyboard-canvas-plan/1.0",
        "projectId": project_id,
        "title": title,
        "zones": [
            {"id": "refs", "label": "参考素材区（左）", "x": -1260, "y": 0, "columns": 2,
             "note": "ready 素材按 @图片N 顺序上传/放置成卡片并打组；换素材回写 assets.json 后重跑 canvas-plan"},
            {"id": "boards", "label": "清单与分镜表（顶）", "x": 0, "y": -1120,
             "note": "素材上传清单 + 整份分镜表；先看这里再动手"},
            {"id": "shots", "label": "生成列（右，3 列网格）", "x": 0, "y": 0,
             "note": "每镜一个节点；按 edges 从参考卡连线；生成结果放该节点右侧，作为下游镜头的参考"},
        ],
        "groups": [
            {"name": f"参考素材 · {title}", "members": [f"{c['card']} {c['assetId']}" for c in reference_cards],
             "tool": "manage_group(action=create)"},
            {"name": f"分镜生成 · {title}", "members": [n["name"] for n in nodes], "tool": "manage_group(action=create)"},
        ],
        "referenceCards": reference_cards,
        "nodes": nodes,
        "edges": edges,
        "actions": [
            {"label": "打组", "when": "参考区、生成列各自成组，整组移动 / 复制 / 批量操作",
             "tool": "manage_group(action=create|update)"},
            {"label": "保存到资产", "when": "关键帧或角色设定图满意后存进资产库，回写 file 并 assets --pin",
             "tool": "save_asset_from_node(nodeId, folderId, name, idempotencyKey)"},
            {"label": "创建副本", "when": "同一镜头换模型 / 换提示词试变体，不动原节点（新 idempotencyKey 后缀 -v2）",
             "tool": "create_node"},
            {"label": "创建为Skill", "when": "一套画布流程跑通后固化为模板，下次直接套项目",
             "tool": "search_skill_templates / 保存项目模板"},
            {"label": "重试", "when": "错误卡出现后先读文案：写明未扣积分可直接重试；扣过积分先改提示词或参数",
             "tool": "task_status / generate_video（先确认）"},
        ],
        "retry": {
            "observedError": "動画を生成できません。今回の生成でクレジットは消費されませんでした。",
            "rule": "失败是一个卡片（文本节点 + 重试），不是弹窗：先读原文判断是否扣积分，再决定重试还是改字段。",
        },
        "checklist": [
            "validate + gates + assets 全绿（sha256 fresh）后再上画布",
            "参考卡编号与上传顺序一致（@图片N）",
            "角色有正脸 + 全身锚点；道具三视图；场景锚点",
            "每镜节点都有来自 refs 的连线，扇出关系能一眼看清",
            "失败卡先读文案再重试；未确认不跑 run: true",
        ],
    }
    return plan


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
    # Always emit UTF-8 so subprocess/CI consoles (cp1252, cp936) do not choke on CJK or dashes.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except (OSError, ValueError):
                pass
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    p_validate = sub.add_parser("validate", help="check a storyboard JSON (structure + asset layer)")
    p_validate.add_argument("file")
    p_validate.add_argument("--json", action="store_true", help="print a JSON report")
    p_validate.add_argument("--no-assets", action="store_true", help="skip the assets manifest checks")

    p_assets = sub.add_parser("assets", help="resolve local assets: files, sha256 freshness, @图片N mapping")
    p_assets.add_argument("file")
    p_assets.add_argument("--manifest", default="", help="override assets_manifest path")
    p_assets.add_argument("--json", action="store_true")
    p_assets.add_argument("--pin", action="store_true", help="write current sha256 + updated_at back into the manifest")

    p_gates = sub.add_parser("gates", help="run editorial quality gates")
    p_gates.add_argument("file")
    p_gates.add_argument("--json", action="store_true")

    p_render = sub.add_parser("render", help="render Markdown (good for humans and LibTV text nodes)")
    p_render.add_argument("file")
    p_render.add_argument("-o", "--out")

    p_csv = sub.add_parser("export-csv", help="export the shot table as CSV")
    p_csv.add_argument("file")
    p_csv.add_argument("-o", "--out", default="storyboard.csv")

    p_plan = sub.add_parser("canvas-plan", help="canvas layout plan: reference zone, generation columns, ref->shot edges")
    p_plan.add_argument("file")
    p_plan.add_argument("--project-id", required=True)
    p_plan.add_argument("--manifest", default="", help="override assets_manifest path")
    p_plan.add_argument("-o", "--out")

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
        base = Path(args.file).resolve().parent
        if args.command == "assets":
            if args.pin:
                pinned = pin_assets(doc, base, args.manifest)
                print(f"pinned {pinned} asset hash(es) in {manifest_path(doc, base, args.manifest)}")
            report = asset_report(doc, base, args.manifest)
            if args.json:
                write_out(json.dumps(report, ensure_ascii=False, indent=2))
            else:
                print(f"manifest: {report['manifest'] or '(none declared)'}")
                by_id = _asset_by_id(report)
                for aid, n in sorted(report["mapping"].items(), key=lambda kv: kv[1]):
                    a = by_id.get(aid, {})
                    if a.get("sha_ok") is True:
                        fresh = "sha256 fresh"
                    elif a.get("sha_ok") is False:
                        fresh = "sha256 STALE"
                    elif a.get("status") == "planned":
                        fresh = "planned (no file)"
                    else:
                        fresh = "unpinned"
                    shots = ",".join(report["used_by"].get(aid, []))
                    print(f"  @图片{n}  {aid}  {a.get('type','')}  {a.get('name','')}  {a.get('file') or '—'}  [{fresh}]  used by {shots}")
                for msg in report["warnings"]:
                    print(f"WARN: {msg}")
                for msg in report["errors"]:
                    print(f"ERROR: {msg}")
                print(f"\n{'PASS' if report['ok'] else 'FAIL'}: {len(report['mapping'])} assets linked, {len(report['assets'])} in manifest, {len(report['errors'])} error(s), {len(report['warnings'])} warning(s)")
            return 0 if report["ok"] else 1

        if args.command == "validate":
            errors = validate(doc)
            if not args.no_assets:
                errors = errors + validate_assets(doc, base)
            if args.json:
                payload = {"ok": not errors, "errors": errors, "shots": len(doc.get("shots", [])), "total_duration_sec": total_duration(doc)}
                write_out(json.dumps(payload, ensure_ascii=False, indent=2))
            elif errors:
                for error in errors:
                    print(f"ERROR: {error}")
            else:
                print(f"OK: {len(doc.get('shots', []))} shots, {total_duration(doc):g}s total")
                if not args.no_assets and manifest_path(doc, base) is not None:
                    report = asset_report(doc, base)
                    print(f"assets: {len(report['assets'])} in manifest, {len(report['mapping'])} linked, sha256 fresh")
            return 1 if errors else 0

        if args.command == "gates":
            results = gates(doc, base)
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
            write_out(render_markdown(doc, base), args.out or "")
            return 0

        if args.command == "export-csv":
            count = export_csv(doc, Path(args.out))
            print(f"wrote {args.out} ({count} shots)")
            return 0

        if args.command == "canvas-plan":
            payload = canvas_plan(doc, args.project_id, base, args.manifest)
            write_out(json.dumps(payload, ensure_ascii=False, indent=2), args.out or "")
            return 0

        if args.command == "libtv-args":
            payload = libtv_args(doc, args.project_id, args.key, base)
            write_out(json.dumps(payload, ensure_ascii=False, indent=2), args.out or "")
            return 0

        if args.command == "libtv-nodes":
            payload = libtv_nodes(doc, args.project_id, include_doc=args.doc, base_dir=base)
            write_out(json.dumps(payload, ensure_ascii=False, indent=2), args.out or "")
            return 0

        if args.command == "prompt":
            shot = find_shot(doc, args.shot)
            mapping = asset_report(doc, base)["mapping"] if manifest_path(doc, base) is not None else {}
            kinds = ["image", "video", "frame", "negative"] if args.kind == "all" else [args.kind]
            for kind in kinds:
                write_out(substitute_refs(str(shot.get(f"{kind}_prompt", "")), mapping))
            return 0
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
