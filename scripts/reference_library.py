#!/usr/bin/env python3
"""Browse and sync the 12-collection character reference library.

The catalogs come from the MIT-licensed PoseWear project
(https://posewear.pages.dev, https://github.com/atuizz/posewear):

  pose / depth      288 pose groups, 1,439 white-model + 1,439 depth renders
  costume           1,407 outfits
  anime             1,760 animation outfits
  portrait          1,499 CC0 fictional portraits
  dynasty           57 historical Chinese outfits
  expression        95 facial expressions (3 angles)
  hair              122 hairstyles (CharaDB, hotlinked)
  scene             64 environments
  light             50 lighting setups
  prop              32 props
  furniture         41 furniture pieces

Images are never vendored: fetch downloads the requested variant into
`reference_library/cache/<collection>/` (git-ignored). The pose collection
reuses `pose_library/gallery_poses/` and `scripts/gallery_poses.py`, because
route ③ already depends on that cache.

Examples:
  python3 scripts/reference_library.py collections
  python3 scripts/reference_library.py stats
  python3 scripts/reference_library.py list --collection costume --query 连衣裙
  python3 scripts/reference_library.py fetch --collection costume --id SPR-0001
  python3 scripts/reference_library.py fetch --collection scene --id E001 --variant image
  python3 scripts/reference_library.py fetch --collection pose --group full_sexy_P001 --depth
  python3 scripts/reference_library.py sync
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LIB_DIR = ROOT / "reference_library"
CATALOG_DIR = LIB_DIR / "catalog"
CACHE_DIR = LIB_DIR / "cache"
MANIFEST_PATH = CACHE_DIR / "manifest.json"
POSE_CATALOG = ROOT / "pose_library" / "gallery_poses" / "catalog.json"
POSE_IMAGE_DIR = ROOT / "pose_library" / "gallery_poses" / "images"
POSE_DEPTH_DIR = ROOT / "pose_library" / "gallery_poses" / "depth"

SITE = "https://posewear.pages.dev"
ASSET_HOST = "https://pwimg.0vo.pro/"
USER_AGENT = "qwen21-nsfw-pose-skill/reference_library (+https://github.com/Arekejoker/qwen21-nsfw-pose-skill)"

VARIANTS = ("original", "thumb")
# Only `o` (original) and `t` (thumb) exist on the current asset host; `i`/`m`
# are legacy fields kept as fallbacks in case an item lacks an original.
VARIANT_FALLBACK = {
    "original": ("o", "i", "m", "t"),
    "thumb": ("t", "o", "i", "m"),
}
ANGLE_CODES = {
    "正面": "front", "斜侧": "diag", "侧面": "side", "俯视": "high", "仰视": "low",
    "平视": "eye", "俯拍": "high", "仰拍": "low", "3/4 侧": "tq",
}

# collection -> catalog file / kind / expected count / labels
COLLECTIONS: dict[str, dict] = {
    "pose": dict(label="姿势", en="Poses", kind="pose", count=288, angles=1439, file=None),
    "depth": dict(label="深度姿势", en="Depth poses", kind="pose", count=288, angles=1439, file=None),
    "costume": dict(label="服装", en="Outfits", kind="single", count=1407, file="costume.json"),
    "anime": dict(label="动画服装", en="Anime outfits", kind="single", count=1760, file="anime.json"),
    "portrait": dict(label="人像", en="Portraits", kind="single", count=1499, file="portrait.json"),
    "dynasty": dict(label="历代服饰", en="Historical outfits", kind="multi", count=57, file="dynasties.json"),
    "expression": dict(label="表情", en="Expressions", kind="multi", count=95, file="expression.json"),
    "hair": dict(label="发型", en="Hairstyles", kind="multi", count=122, file="hair.json"),
    "scene": dict(label="场景", en="Scenes", kind="multi", count=64, file="scene.json"),
    "light": dict(label="光影", en="Lighting", kind="multi", count=50, file="light.json"),
    "prop": dict(label="道具", en="Props", kind="multi", count=32, file="prop.json"),
    "furniture": dict(label="家具", en="Furniture", kind="multi", count=41, file="furniture.json"),
}
ASSET_FILES = {
    "costume": "costumes", "anime": "anime", "dynasty": "dynasties", "portrait": "portraits",
    "expression": "expressions", "hair": "hair", "scene": "scenes", "light": "lights",
    "prop": "props", "furniture": "furniture",
}
SEARCH_FIELDS = (
    "id", "no", "zh", "en", "ja", "ti", "kw", "cat", "catEn", "line", "lineEn",
    "emo", "emoEn", "int", "intEn", "sec", "len", "st", "era", "eraEn", "gender",
    "setting", "检索",
)


def _request(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=90) as response:
        return response.read()


def _download(url: str, dest: Path, force: bool = False) -> tuple[str, int]:
    if dest.is_file() and dest.stat().st_size > 0 and not force:
        return "exists", dest.stat().st_size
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


def _angle_code(label: str, index: int) -> str:
    return ANGLE_CODES.get(label, f"a{index}")


def _safe(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", value).strip("_") or "item"


def _load_pose_groups() -> list[dict]:
    data = json.loads(POSE_CATALOG.read_text(encoding="utf-8"))
    if isinstance(data, dict) and isinstance(data.get("items"), list):
        data = data["items"]
    groups: dict[str, dict] = {}
    for row in data:
        item_id = str(row.get("id", ""))
        group_id = item_id.rsplit("_", 1)[0] if "_" in item_id else item_id
        group = groups.setdefault(group_id, {
            "id": group_id,
            "title": row.get("姿势名称", ""),
            "zh": row.get("姿势名称", ""),
            "line": row.get("体系", ""),
            "cat": row.get("分类", ""),
            "angles": [],
        })
        group["angles"].append({
            "id": item_id,
            "zh": row.get("角度", ""),
            "en": "",
            "file": row.get("原图", ""),
        })
    return sorted(groups.values(), key=lambda item: item["id"])


def _load_collection(name: str) -> list[dict]:
    if COLLECTIONS[name]["kind"] == "pose":
        return _load_pose_groups()
    path = CATALOG_DIR / str(COLLECTIONS[name]["file"])
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict) and isinstance(data.get("items"), list):
        data = data["items"]
    if not isinstance(data, list):
        raise ValueError(f"unexpected catalog format: {path}")
    for item in data:
        if "title" not in item:
            item["title"] = item.get("ti") or item.get("zh") or item.get("id", "")
    return data


def _search_text(item: dict) -> str:
    parts = [str(item.get(key, "")) for key in SEARCH_FIELDS]
    for angle in item.get("angles", []):
        parts.extend((str(angle.get("zh", "")), str(angle.get("en", ""))))
    return " ".join(parts).casefold()


def _matches(item: dict, args: argparse.Namespace) -> bool:
    group = getattr(args, "group", None)
    if group and item.get("id") != group:
        return False
    ids = getattr(args, "id", None)
    if ids and item.get("id") not in ids:
        return False
    query = getattr(args, "query", None)
    if query and query.casefold() not in _search_text(item):
        return False
    category = getattr(args, "category", None)
    if category and category.casefold() not in str(item.get("cat", "")).casefold():
        return False
    line = getattr(args, "line", None)
    if line and line.casefold() not in str(item.get("line", "")).casefold():
        return False
    angle = getattr(args, "angle", None)
    if angle:
        needle = angle.casefold()
        haystack = " ".join(
            f"{a.get('zh','')} {a.get('en','')} {a.get('id','')}" for a in item.get("angles", [])
        ).casefold()
        if needle not in haystack:
            return False
    return True


def _select(args: argparse.Namespace, items: list[dict]) -> list[dict]:
    selected = [item for item in items if _matches(item, args)]
    limit = getattr(args, "limit", 0) or 0
    return selected[:limit] if limit else selected


def _variant_value(entry: dict, variant: str) -> str:
    for key in VARIANT_FALLBACK[variant]:
        value = entry.get(key)
        if value:
            return str(value)
    return ""


def _asset_url(value: str) -> str:
    if value.startswith(("http://", "https://")):
        return value
    return ASSET_HOST + value.lstrip("/")


def _load_manifest() -> dict:
    if not MANIFEST_PATH.is_file():
        return {"items": {}}
    try:
        data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"items": {}}
    data.setdefault("items", {})
    return data


def _save_manifest(manifest: dict) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    manifest["updated"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    tmp = MANIFEST_PATH.with_name(MANIFEST_PATH.name + ".part")
    tmp.write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tmp.replace(MANIFEST_PATH)


def _cached_files(name: str) -> list[Path]:
    if name == "pose":
        return list(POSE_IMAGE_DIR.glob("*.png")) if POSE_IMAGE_DIR.is_dir() else []
    if name == "depth":
        return list(POSE_DEPTH_DIR.glob("*.webp")) if POSE_DEPTH_DIR.is_dir() else []
    directory = CACHE_DIR / name
    return [path for path in directory.glob("*") if path.is_file()] if directory.is_dir() else []


def _totals(items: list[dict]) -> tuple[int, int]:
    images = sum(len(item.get("angles", [])) or 1 for item in items)
    return len(items), images


def cmd_collections(args: argparse.Namespace) -> int:
    if args.json:
        rows = []
        for name, meta in COLLECTIONS.items():
            items = _load_collection(name)
            groups, images = _totals(items)
            rows.append({"id": name, "label": meta["label"], "items": groups, "images": images})
        print(json.dumps(rows, ensure_ascii=False, indent=1))
        return 0
    print(f"{'id':<10} {'library':<14} {'items':>6} {'images':>7}")
    for name, meta in COLLECTIONS.items():
        items = _load_collection(name)
        groups, images = _totals(items)
        print(f"{name:<10} {meta['label']:<12} {groups:>7} {images:>8}")
    return 0


def cmd_stats(args: argparse.Namespace) -> int:
    total_items = total_images = 0
    rows = []
    for name, meta in COLLECTIONS.items():
        items = _load_collection(name)
        groups, images = _totals(items)
        total_items += groups
        total_images += images
        files = _cached_files(name)
        size = sum(path.stat().st_size for path in files)
        rows.append({
            "id": name, "label": meta["label"], "items": groups, "images": images,
            "cached_files": len(files), "cached_bytes": size,
        })
    if args.json:
        print(json.dumps({
            "catalog_root": str(CATALOG_DIR),
            "cache_root": str(CACHE_DIR),
            "collections": rows,
            "total_items": total_items,
            "total_images": total_images,
        }, ensure_ascii=False, indent=1))
        return 0
    print(f"catalog root : {CATALOG_DIR}")
    print(f"cache root   : {CACHE_DIR}")
    for row in rows:
        print(
            f"{row['id']:<10} {row['label']:<10} {row['items']:>5} items / {row['images']:>5} images  "
            f"cached {row['cached_files']:>4} ({row['cached_bytes'] / 1e6:.1f} MB)"
        )
    print(
        f"total        {total_items} catalog entries / {total_images} image references; "
        "pose + depth share one group set"
    )
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    items = _select(args, _load_collection(args.collection))
    if args.json:
        print(json.dumps(items, ensure_ascii=False, indent=1))
        return 0
    if not items:
        print("No matching items.", file=sys.stderr)
        return 1
    print(f"{len(items)} match(es) in {args.collection}:")
    for item in items:
        angles = len(item.get("angles", []))
        shape = f"{angles}角" if angles else "1图"
        line = item.get("line") or ""
        cat = item.get("cat") or ""
        suffix = " / ".join(part for part in (line, cat) if part)
        tail = f"  [{suffix}]" if suffix else ""
        print(f"  {item.get('id',''):<24} {shape:<4} {item.get('title','')}{tail}")
    return 0


def _targets(name: str, item: dict, variant: str, angle_filter: str | None) -> list[dict]:
    meta = COLLECTIONS[name]
    if meta["kind"] == "pose":
        return []
    if not item.get("angles"):  # single-image item (all costumes/portraits, some hair)
        value = _variant_value(item, variant)
        if not value:
            return []
        suffix = Path(value).suffix.lstrip(".") or "img"
        return [{
            "item": item,
            "angle": "",
            "value": value,
            "filename": f"{_safe(str(item.get('id','')))}.{suffix}",
        }]
    targets = []
    for index, angle in enumerate(item.get("angles", [])):
        label = str(angle.get("zh", ""))
        if angle_filter:
            needle = angle_filter.casefold()
            haystack = f"{label} {angle.get('en','')}".casefold()
            if needle not in haystack:
                continue
        value = _variant_value(angle, variant)
        if not value:
            continue
        targets.append({
            "item": item,
            "angle": label,
            "value": value,
            "filename": f"{_safe(str(item.get('id','')))}__{_angle_code(label, index)}"
                        f"{Path(value).suffix or '.img'}",
        })
    return targets


def cmd_fetch(args: argparse.Namespace) -> int:
    name = "depth" if args.depth else args.collection
    if args.depth and args.collection != "pose":
        print("ERROR: --depth is only valid with --collection pose", file=sys.stderr)
        return 2
    if name not in COLLECTIONS:
        print(f"ERROR: unknown collection {name}", file=sys.stderr)
        return 2
    if not any((args.id, args.group, args.query, args.category, args.line, args.angle, args.all)):
        print("ERROR: give a selector (--id/--group/--query/--category/--line/--angle) or --all.",
              file=sys.stderr)
        return 2

    if COLLECTIONS[name]["kind"] == "pose":
        items = _load_collection(name)  # group-level selection happens below
    else:
        items = _select(args, _load_collection(name))
        if not items:
            print("No matching items.", file=sys.stderr)
            return 1

    manifest = _load_manifest()
    totals = {"downloaded": 0, "exists": 0, "would-download": 0, "failed": 0}
    total_bytes = 0
    paths: list[str] = []

    if COLLECTIONS[name]["kind"] == "pose":
        from gallery_poses import resolve_pose  # noqa: PLC0415

        depth = args.depth or name == "depth"
        groups = _load_collection(name)
        allowed_ids = set(args.id) if args.id else set()
        if allowed_ids:
            groups = [
                group for group in groups
                if group["id"] in allowed_ids
                or any(angle["id"] in allowed_ids for angle in group.get("angles", []))
            ]
            filter_args = argparse.Namespace(**vars(args))
            filter_args.id = None
            groups = [group for group in groups if _matches(group, filter_args)]
        else:
            groups = _select(args, groups)
        if not groups:
            print("No matching items.", file=sys.stderr)
            return 1
        for group in groups:
            for angle in group.get("angles", []):
                if allowed_ids and group["id"] not in allowed_ids and angle["id"] not in allowed_ids:
                    continue
                if args.angle:
                    needle = args.angle.casefold()
                    if needle not in f"{angle.get('zh','')} {angle.get('en','')}".casefold():
                        continue
                angle_id = angle["id"]
                if args.dry_run:
                    totals["would-download"] += 1
                    continue
                try:
                    local = resolve_pose(angle_id, kind="depth" if depth else "image",
                                         force=args.force)
                except (OSError, ValueError, json.JSONDecodeError) as exc:
                    totals["failed"] += 1
                    print(f"FAIL {angle_id}: {exc}", file=sys.stderr)
                    continue
                totals["downloaded"] += 1
                paths.append(str(local))
                print(f"ok             {angle_id} -> {local}")
        if args.dry_run:
            print(f"dry run: {totals['would-download']} pose file(s) would download")
        else:
            print(f"done: {len(paths)} pose file(s) resolved, {totals['failed']} failed")
        return 1 if totals["failed"] else 0

    for item in items:
        targets = _targets(name, item, args.variant, args.angle)
        if not targets:
            print(f"WARN no '{args.variant}' asset for {item.get('id')}", file=sys.stderr)
            continue
        for target in targets:
            url = _asset_url(target["value"])
            dest = Path(args.dest) if args.dest else CACHE_DIR / name
            local = dest / target["filename"]
            if args.dry_run:
                totals["would-download"] += 1
                continue
            try:
                status, size = _download(url, local, force=args.force)
            except OSError as exc:
                totals["failed"] += 1
                print(f"FAIL {item.get('id')} {target['angle']}: {exc}", file=sys.stderr)
                continue
            totals[status] += 1
            total_bytes += size
            paths.append(str(local))
            key = f"{name}:{item.get('id')}:{target['angle'] or '-'}"
            manifest["items"][key] = {
                "collection": name,
                "id": item.get("id", ""),
                "angle": target["angle"],
                "title": item.get("title", ""),
                "local": str(local.relative_to(ROOT)) if local.is_relative_to(ROOT) else str(local),
                "url": url,
            }
            if status == "downloaded":
                print(f"downloaded     {item.get('id')} {target['angle']} -> {local}")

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


def _discover_assets() -> dict[str, str]:
    html = _request(SITE + "/").decode("utf-8", "replace")
    match = re.search(r"/assets/(app\.[a-f0-9]+\.js)", html)
    if not match:
        raise OSError("could not find the app bundle on posewear.pages.dev")
    bundle = _request(f"{SITE}/assets/{match.group(1)}").decode("utf-8", "replace")
    found = {
        item.group(1): item.group(2)
        for item in re.finditer(r"assets/([a-z]+)\.([a-f0-9]+)\.json", bundle)
    }
    return found


def cmd_sync(args: argparse.Namespace) -> int:
    import contextlib
    import io

    json_mode = getattr(args, "json", False)
    targets = [args.collection] if args.collection else list(ASSET_FILES)
    pose_failed = False
    if not args.collection or args.collection in ("pose", "depth"):
        from gallery_poses import cmd_sync  # noqa: PLC0415

        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = cmd_sync(argparse.Namespace(url=None, json=json_mode))
        if code:
            if args.collection in ("pose", "depth"):
                return code
            pose_failed = True
            print("WARNING: pose catalog sync failed; continuing with the 10 PoseWear catalogs",
                  file=sys.stderr)
        elif args.collection in ("pose", "depth"):
            sys.stdout.write(buffer.getvalue())
            return 0
        elif buffer.getvalue() and not json_mode:
            sys.stdout.write(buffer.getvalue())
    try:
        found = _discover_assets()
    except OSError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    failed = 0
    synced: list[dict] = []
    for name in targets:
        if name not in ASSET_FILES:
            continue
        asset = ASSET_FILES[name]
        hashed = found.get(asset)
        if not hashed:
            print(f"ERROR: no asset for {name} in the app bundle", file=sys.stderr)
            failed += 1
            continue
        url = f"{SITE}/assets/{asset}.{hashed}.json"
        try:
            payload = json.loads(_request(url).decode("utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            print(f"ERROR: {name}: {exc}", file=sys.stderr)
            failed += 1
            continue
        data = payload.get("items") if isinstance(payload, dict) else payload
        if not isinstance(data, list):
            print(f"ERROR: {name}: unexpected JSON shape", file=sys.stderr)
            failed += 1
            continue
        path = CATALOG_DIR / str(COLLECTIONS[name]["file"])
        tmp = path.with_name(path.name + ".part")
        tmp.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n",
                       encoding="utf-8")
        tmp.replace(path)
        synced.append({"collection": name, "items": len(data), "path": str(path)})
        if not json_mode:
            print(f"synced {name:<10} {len(data):>5} items from {url}")
    if json_mode:
        print(json.dumps({
            "collections": synced,
            "failed": failed,
            "pose_failed": pose_failed,
        }, ensure_ascii=False))
    return 1 if failed or pose_failed else 0


def _non_negative_int(text: str) -> int:
    value = int(text)
    if value < 0:
        raise argparse.ArgumentTypeError("must be 0 or greater")
    return value


def _add_filters(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--collection", choices=sorted(COLLECTIONS), default="pose",
                        help="collection to query (default: pose)")
    parser.add_argument("--query", help="free-text search across zh/en/ja/title/tags")
    parser.add_argument("--category", help="分类 substring")
    parser.add_argument("--line", help="系列/line substring")
    parser.add_argument("--angle", help="angle substring (multi-angle collections)")
    parser.add_argument("--group", help="exact group id (pose/depth and multi-angle)")
    parser.add_argument("--id", nargs="+", help="one or more exact item ids")
    parser.add_argument("--limit", type=_non_negative_int, default=0, help="stop after N matches")


def _parse() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Browse/sync the 12-collection character reference library.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_collections = sub.add_parser("collections", help="list the 12 collections")
    p_collections.add_argument("--json", action="store_true", help="machine-readable output")
    p_collections.set_defaults(func=cmd_collections)

    p_stats = sub.add_parser("stats", help="counts + local cache size")
    p_stats.add_argument("--json", action="store_true", help="machine-readable output")
    p_stats.set_defaults(func=cmd_stats)

    p_list = sub.add_parser("list", help="search a collection")
    _add_filters(p_list)
    p_list.add_argument("--json", action="store_true", help="print full JSON entries")
    p_list.set_defaults(func=cmd_list)

    p_fetch = sub.add_parser("fetch", help="download images for matching items")
    _add_filters(p_fetch)
    p_fetch.add_argument("--all", action="store_true", help="select the whole collection")
    p_fetch.add_argument("--variant", choices=VARIANTS, default="original",
                         help="image variant (default: original)")
    p_fetch.add_argument("--depth", action="store_true",
                         help="with --collection pose: fetch depth maps instead of white models")
    p_fetch.add_argument("--dest", help="cache directory (default: reference_library/cache/<collection>)")
    p_fetch.add_argument("--force", action="store_true", help="re-download files that exist")
    p_fetch.add_argument("--dry-run", action="store_true", help="list matches without downloading")
    p_fetch.add_argument("--json", action="store_true", help="print paths/totals as JSON")
    p_fetch.set_defaults(func=cmd_fetch)

    p_sync = sub.add_parser("sync", help="refresh catalogs from posewear.pages.dev")
    p_sync.add_argument("--collection", choices=sorted(COLLECTIONS),
                        help="only sync one collection (default: all)")
    p_sync.add_argument("--json", action="store_true", help="print a JSON summary")
    p_sync.set_defaults(func=cmd_sync)

    return parser.parse_args()


def main() -> int:
    args = _parse()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
