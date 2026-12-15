#!/usr/bin/env python3
"""Browse and sync the online pose reference atlas into this package.

The POSE & CHARACTER Atlas (https://ai-pose-gallery.anhao.app) collects 288 pose
groups photographed from up to 5 camera angles — 1,439 white-model reference
renders plus matching depth maps. It is an *image* reference library:

  * use it to find a pose by name/category/angle, or
  * download the render(s) and feed them to an image model that accepts a pose
    reference.

It is NOT VNCCS bone JSON. Route ④ (exact 3D pose via PoseStudio) still uses
`pose_library/local_user_poses/`; the atlas expands the *reference* side of the
library, it does not add entries to the VNCCS catalog.

Examples:
  python3 scripts/gallery_poses.py stats
  python3 scripts/gallery_poses.py list --family 全身单人・性感系 --angle 正面 --limit 12
  python3 scripts/gallery_poses.py list --query 跪 --json
  python3 scripts/gallery_poses.py fetch --id full_sexy_P001_front
  python3 scripts/gallery_poses.py fetch --group full_sexy_P001 --depth
  python3 scripts/gallery_poses.py fetch --family 全身单人・标准系 --angle 正面 --limit 20
  python3 scripts/gallery_poses.py sync

Images keep their upstream names (`<id>.png`), depth maps are `<id>.webp` under
`depth/`, and every download is recorded in `manifest.json` next to the catalog.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
GALLERY_DIR = ROOT / "pose_library" / "gallery_poses"
CATALOG_PATH = GALLERY_DIR / "catalog.json"
MANIFEST_PATH = GALLERY_DIR / "manifest.json"
IMAGE_DIR = GALLERY_DIR / "images"
DEPTH_DIR = GALLERY_DIR / "depth"

DEFAULT_BASE = os.environ.get("POSE_GALLERY_BASE", "https://ai-pose-gallery.anhao.app").rstrip("/")
CATALOG_URLS = (
    "https://raw.githubusercontent.com/anhao/ai-pose-gallery-zh/main/data/pose-zh.json",
    f"{DEFAULT_BASE}/data/pose-zh.json",
)
USER_AGENT = "qwen21-nsfw-pose-skill/gallery_poses (+https://github.com/Arekejoker/qwen21-nsfw-pose-skill)"

# Camera-angle aliases, so shell users can type ASCII instead of the Chinese labels.
ANGLES = ("正面", "斜侧", "侧面", "俯视", "仰视")
ANGLE_ALIASES = {
    "front": "正面",
    "diag": "斜侧",
    "diagonal": "斜侧",
    "side": "侧面",
    "high": "俯视",
    "low": "仰视",
}
ANGLE_ORDER = {name: i for i, name in enumerate(ANGLES)}


def _load_catalog(path: Path = CATALOG_PATH) -> list[dict]:
    if not path.is_file():
        raise SystemExit(
            f"ERROR: catalog not found: {path}\n"
            "Run `python3 scripts/gallery_poses.py sync` first."
        )
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict) and isinstance(data.get("items"), list):
        data = data["items"]
    if not isinstance(data, list):
        raise SystemExit(f"ERROR: unexpected catalog format in {path}")
    return data


def _group_id(item: dict) -> str:
    item_id = str(item.get("id", ""))
    return item_id.rsplit("_", 1)[0] if "_" in item_id else item_id


def _angle(value: str | None) -> str | None:
    if not value:
        return None
    value = value.strip()
    return ANGLE_ALIASES.get(value.lower(), value)


def _matches(item: dict, args: argparse.Namespace) -> bool:
    group = getattr(args, "group", None)
    if group and _group_id(item) != group:
        return False
    family = getattr(args, "family", None)
    if family and family not in str(item.get("体系", "")):
        return False
    category = getattr(args, "category", None)
    if category and category not in str(item.get("分类", "")):
        return False
    angle = _angle(getattr(args, "angle", None))
    if angle and angle != str(item.get("角度", "")):
        return False
    query = getattr(args, "query", None)
    if query:
        haystack = " ".join(
            str(item.get(key, "")) for key in ("检索", "姿势名称", "分类", "体系", "姿势编号")
        ).casefold()
        if query.casefold() not in haystack:
            return False
    return True


def _select(args: argparse.Namespace, catalog: list[dict]) -> list[dict]:
    items = [item for item in catalog if _matches(item, args)]
    items.sort(
        key=lambda item: (
            str(item.get("体系", "")),
            str(item.get("姿势编号", "")),
            ANGLE_ORDER.get(str(item.get("角度", "")), 99),
        )
    )
    limit = getattr(args, "limit", 0) or 0
    return items[:limit] if limit else items


def _request(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=90) as response:
        return response.read()


def _download(url: str, dest: Path, force: bool = False, dry_run: bool = False) -> tuple[str, int]:
    """Return (status, bytes). status is downloaded / exists."""
    if dest.is_file() and dest.stat().st_size > 0 and not force:
        return "exists", dest.stat().st_size
    if dry_run:
        return "would-download", 0
    dest.parent.mkdir(parents=True, exist_ok=True)
    last_error: Exception | None = None
    for attempt in range(3):
        try:
            payload = _request(url)
            if len(payload) < 1024:
                raise OSError(f"response too small ({len(payload)} bytes): {url}")
            tmp = dest.with_name(dest.name + ".part")
            tmp.write_bytes(payload)
            tmp.replace(dest)
            return "downloaded", len(payload)
        except (urllib.error.URLError, OSError, TimeoutError) as exc:  # noqa: PERF203
            last_error = exc
            if attempt < 2:
                time.sleep(1 + attempt * 2)
    raise OSError(f"download failed: {url}: {last_error}")


def _rel_path(item: dict, kind: str) -> str:
    if kind == "image":
        raw = str(item.get("原图", "")).lstrip("/")
        if not raw:
            raise ValueError(f"catalog item has no 原图: {item.get('id')}")
        return raw
    raw = str(item.get("原图", "")).lstrip("/")
    stem = raw.rsplit("/", 1)[-1].rsplit(".", 1)[0]
    return f"img/depth/{stem}.webp"


def _load_manifest() -> dict:
    if not MANIFEST_PATH.is_file():
        return {"source": DEFAULT_BASE, "items": {}}
    try:
        data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"source": DEFAULT_BASE, "items": {}}
    if not isinstance(data.get("items"), dict):
        data["items"] = {}
    return data


def _save_manifest(manifest: dict) -> None:
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    manifest["updated"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    tmp = MANIFEST_PATH.with_name(MANIFEST_PATH.name + ".part")
    tmp.write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tmp.replace(MANIFEST_PATH)


def resolve_pose(item_id: str, base: str = DEFAULT_BASE, force: bool = False,
                 kind: str = "image") -> Path:
    """Return a local pose render for `item_id`, downloading it if needed.

    kind="image" is the white-model render; kind="depth" is its depth map.
    """
    if kind not in ("image", "depth"):
        raise ValueError(f"unknown pose kind: {kind}")
    catalog = _load_catalog()
    item = next((entry for entry in catalog if entry.get("id") == item_id), None)
    if item is None:
        raise ValueError(
            f"unknown pose id: {item_id} (search with `gallery_poses.py list --query ...`)"
        )
    relative = _rel_path(item, kind)
    directory = DEPTH_DIR if kind == "depth" else IMAGE_DIR
    local = directory / Path(relative).name
    url = f"{base.rstrip('/')}/{urllib.parse.quote(relative)}"
    _download(url, local, force=force)
    manifest = _load_manifest()
    record = manifest["items"].setdefault(item_id, {"id": item_id})
    record.update({
        "pose": item.get("姿势名称", ""),
        "family": item.get("体系", ""),
        "category": item.get("分类", ""),
        "angle": item.get("角度", ""),
        kind: str(local.relative_to(ROOT)) if local.is_relative_to(ROOT) else str(local),
        f"{kind}_url": url,
    })
    _save_manifest(manifest)
    return local


def cmd_stats(args: argparse.Namespace) -> int:
    catalog = _load_catalog()
    groups = {_group_id(item) for item in catalog}
    families: dict[str, int] = {}
    angles: dict[str, int] = {}
    for item in catalog:
        families[str(item.get("体系", ""))] = families.get(str(item.get("体系", "")), 0) + 1
        angles[str(item.get("角度", ""))] = angles.get(str(item.get("角度", "")), 0) + 1
    images = len(list(IMAGE_DIR.glob("*.png"))) if IMAGE_DIR.is_dir() else 0
    depths = len(list(DEPTH_DIR.glob("*.webp"))) if DEPTH_DIR.is_dir() else 0
    if args.json:
        size = sum(path.stat().st_size for path in IMAGE_DIR.glob("*.png")) if images else 0
        print(json.dumps({
            "catalog": str(CATALOG_PATH),
            "groups": len(groups),
            "entries": len(catalog),
            "families": families,
            "angles": {name: angles[name] for name in ANGLES if name in angles},
            "local": {
                "renders": images,
                "depth_maps": depths,
                "bytes": size,
                "image_dir": str(IMAGE_DIR),
            },
        }, ensure_ascii=False, indent=1))
        return 0
    print(f"catalog : {CATALOG_PATH}")
    print(f"groups  : {len(groups)}")
    print(f"images  : {len(catalog)} entries")
    for name, count in families.items():
        print(f"  - {name}: {count}")
    for name in ANGLES:
        if name in angles:
            print(f"  angle {name}: {angles[name]}")
    print(f"local   : {images} white-model renders, {depths} depth maps")
    if images:
        size = sum(path.stat().st_size for path in IMAGE_DIR.glob("*.png"))
        print(f"          {size / 1e6:.1f} MB in {IMAGE_DIR}")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    catalog = _load_catalog()
    items = _select(args, catalog)
    if args.json:
        print(json.dumps(items, ensure_ascii=False, indent=1))
        return 0
    if not items:
        print("No matching poses.", file=sys.stderr)
        return 1
    print(f"{len(items)} match(es):")
    for item in items:
        print(
            f"  {item.get('id',''):<28} {item.get('角度',''):<3} "
            f"{item.get('体系','')} / {item.get('分类','')} — {item.get('姿势名称','')}"
        )
    return 0


def cmd_fetch(args: argparse.Namespace) -> int:
    catalog = _load_catalog()
    if not any((args.id, args.group, args.family, args.category, args.query, args.angle, args.all)):
        print("ERROR: give a selector (--id/--group/--family/--category/--query/--angle) or --all.",
              file=sys.stderr)
        return 2
    items = _select(args, catalog)
    if args.id:
        wanted = set(args.id)
        items = [item for item in items if item.get("id") in wanted]
        missing = wanted - {item.get("id") for item in items}
        if missing:
            print(f"ERROR: unknown pose id(s): {', '.join(sorted(missing))}", file=sys.stderr)
            return 2
    if not items:
        print("No matching poses.", file=sys.stderr)
        return 1

    base = args.base_url.rstrip("/") if args.base_url else DEFAULT_BASE
    image_dir = Path(args.dest) / "images" if args.dest else IMAGE_DIR
    depth_dir = Path(args.dest) / "depth" if args.dest else DEPTH_DIR
    manifest = _load_manifest()
    totals = {"downloaded": 0, "exists": 0, "would-download": 0, "failed": 0}
    total_bytes = 0
    paths: list[str] = []

    for item in items:
        item_id = str(item.get("id", ""))
        record = manifest["items"].setdefault(item_id, {
            "id": item_id,
            "pose": item.get("姿势名称", ""),
            "family": item.get("体系", ""),
            "category": item.get("分类", ""),
            "angle": item.get("角度", ""),
        })
        record.update({
            "pose": item.get("姿势名称", ""),
            "family": item.get("体系", ""),
            "category": item.get("分类", ""),
            "angle": item.get("角度", ""),
        })
        for kind, directory in (("image", image_dir), ("depth", depth_dir)):
            if kind == "depth" and not args.depth:
                continue
            relative = _rel_path(item, kind)
            local = directory / Path(relative).name
            url = f"{base}/{urllib.parse.quote(relative)}"
            try:
                status, size = _download(url, local, force=args.force, dry_run=args.dry_run)
            except OSError as exc:
                totals["failed"] += 1
                print(f"FAIL {item_id} ({kind}): {exc}", file=sys.stderr)
                continue
            totals[status] += 1
            total_bytes += size
            field = "image" if kind == "image" else "depth"
            record[field] = str(local.relative_to(ROOT)) if local.is_relative_to(ROOT) else str(local)
            record[f"{field}_url"] = url
            if kind == "image":
                paths.append(str(local))
            if status == "exists" or args.dry_run:
                continue
            print(f"{status:<14} {item_id} -> {local}")

    if not args.dry_run:
        _save_manifest(manifest)

    print(
        f"done: {totals['downloaded']} downloaded, {totals['exists']} already present, "
        f"{totals['would-download']} would download (dry run), {totals['failed']} failed, "
        f"{total_bytes / 1e6:.1f} MB"
    )
    if args.json:
        print(json.dumps({"paths": paths, "totals": totals}, ensure_ascii=False))
    return 1 if totals["failed"] else 0


def cmd_sync(args: argparse.Namespace) -> int:
    urls = (args.url,) if args.url else CATALOG_URLS
    last_error: Exception | None = None
    payload: bytes | None = None
    used = ""
    for url in urls:
        try:
            payload = _request(url)
            used = url
            break
        except (urllib.error.URLError, OSError, TimeoutError) as exc:  # noqa: PERF203
            last_error = exc
    if payload is None:
        print(f"ERROR: could not fetch catalog: {last_error}", file=sys.stderr)
        return 1
    try:
        data = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(f"ERROR: invalid catalog JSON from {used}: {exc}", file=sys.stderr)
        return 1
    if isinstance(data, dict) and isinstance(data.get("items"), list):
        data = data["items"]
    if not isinstance(data, list) or not data or "id" not in data[0]:
        print(f"ERROR: unexpected catalog shape from {used}", file=sys.stderr)
        return 1
    ids = [str(item.get("id", "")) for item in data]
    if len(ids) != len(set(ids)):
        print("WARNING: duplicate ids in upstream catalog", file=sys.stderr)
    CATALOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = CATALOG_PATH.with_name(CATALOG_PATH.name + ".part")
    tmp.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    tmp.replace(CATALOG_PATH)
    groups = {_group_id(item) for item in data}
    if getattr(args, "json", False):
        print(json.dumps({
            "entries": len(data),
            "groups": len(groups),
            "source": used,
            "path": str(CATALOG_PATH),
        }, ensure_ascii=False))
    else:
        print(f"synced {len(data)} entries ({len(groups)} pose groups) from {used} -> {CATALOG_PATH}")
    return 0


def _non_negative_int(text: str) -> int:
    value = int(text)
    if value < 0:
        raise argparse.ArgumentTypeError("must be 0 or greater")
    return value


def _add_filters(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--family", help="体系 substring, e.g. 全身单人・性感系")
    parser.add_argument("--category", help="分类 substring, e.g. 跪姿")
    parser.add_argument("--angle", help=f"camera angle: one of {', '.join(ANGLES)} (or front/side/diag/high/low)")
    parser.add_argument("--query", help="free-text search over 姿势名称/分类/体系/检索")
    parser.add_argument("--group", help="exact pose group id, e.g. full_sexy_P001")
    parser.add_argument("--limit", type=_non_negative_int, default=0, help="stop after N matches")


def _parse() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Browse/sync the online pose reference atlas (288 groups, 1,439 renders).")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_stats = sub.add_parser("stats", help="show catalog and local cache statistics")
    p_stats.add_argument("--json", action="store_true", help="machine-readable output")
    p_stats.set_defaults(func=cmd_stats)

    p_list = sub.add_parser("list", help="search the catalog")
    _add_filters(p_list)
    p_list.add_argument("--json", action="store_true", help="print full JSON entries")
    p_list.set_defaults(func=cmd_list)

    p_fetch = sub.add_parser("fetch", help="download white-model renders (and depth maps)")
    _add_filters(p_fetch)
    p_fetch.add_argument("--id", nargs="+", help="one or more exact ids, e.g. full_sexy_P001_front")
    p_fetch.add_argument("--all", action="store_true", help="select every entry (1,439 images ≈ 740 MB)")
    p_fetch.add_argument("--depth", action="store_true", help="also download the matching depth map")
    p_fetch.add_argument("--dest", help="cache root (default: pose_library/gallery_poses)")
    p_fetch.add_argument("--base-url", help=f"image host (default: {DEFAULT_BASE})")
    p_fetch.add_argument("--force", action="store_true", help="re-download files that already exist")
    p_fetch.add_argument("--dry-run", action="store_true", help="show what would be downloaded")
    p_fetch.add_argument("--json", action="store_true", help="print downloaded paths as JSON")
    p_fetch.set_defaults(func=cmd_fetch)

    p_sync = sub.add_parser("sync", help="refresh catalog.json from the upstream gallery repo")
    p_sync.add_argument("--url", help="catalog JSON URL override")
    p_sync.add_argument("--json", action="store_true", help="print a JSON summary")
    p_sync.set_defaults(func=cmd_sync)

    return parser.parse_args()


def main() -> int:
    args = _parse()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
