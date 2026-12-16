#!/usr/bin/env python3
"""Check whether the upstream projects we learn from have moved. Stdlib only.

    python scripts/check_upstream.py              # report (exit 0 even if updates exist)
    python scripts/check_upstream.py --strict     # exit 1 when any upstream has a newer commit
    python scripts/check_upstream.py --json       # machine-readable report
    python scripts/check_upstream.py --update     # bump pinned commits to the latest (after you review)

Set GITHUB_TOKEN in the environment to avoid anonymous API rate limits.
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REGISTRY = ROOT / "upstream" / "upstream.json"


def load_registry() -> dict:
    return json.loads(REGISTRY.read_text(encoding="utf-8"))


def latest_commit(repo: str, branch: str) -> str:
    url = f"https://api.github.com/repos/{repo}/commits/{branch}"
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "ai-storyboard-prompts-checker"}
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data["sha"]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--strict", action="store_true", help="exit 1 if any upstream moved")
    parser.add_argument("--update", action="store_true", help="write new commits into upstream/upstream.json")
    args = parser.parse_args(argv)

    registry = load_registry()
    rows = []
    moved = 0
    for item in registry.get("upstreams", []):
        repo, branch, pinned = item["repo"], item.get("branch") or "main", item.get("commit", "")
        try:
            latest = latest_commit(repo, branch)
            status = "up-to-date" if latest == pinned else "moved"
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, KeyError) as exc:
            latest = ""
            status = f"error ({getattr(exc, 'code', type(exc).__name__)})"
        if status == "moved":
            moved += 1
            if args.update:
                item["commit"] = latest
        rows.append({"id": item.get("id"), "repo": repo, "pinned": pinned, "latest": latest, "status": status})

    if args.update and moved:
        registry["checked_at"] = __import__("datetime").date.today().isoformat()
        with open(REGISTRY, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(registry, ensure_ascii=False, indent=2) + "\n")

    if args.json:
        print(json.dumps({"checked_at": registry.get("checked_at"), "moved": moved, "upstreams": rows}, ensure_ascii=False, indent=2))
    else:
        for row in rows:
            mark = "OK " if row["status"] == "up-to-date" else ">> "
            extra = "" if row["status"] == "up-to-date" else f"  pinned {row['pinned'][:10]} -> latest {row['latest'][:10] or '-'}"
            print(f"{mark}{row['id']:<32} {row['status']}{extra}")
            print(f"    https://github.com/{row['repo']}/compare/{row['pinned'][:12]}...{row['latest'][:12]}" if row["status"] == "moved" else f"    https://github.com/{row['repo']}")
        print(f"\n{moved} upstream(s) moved since the pinned commits. Review diffs, then run --update to bump pins.")
    if args.strict and moved:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
