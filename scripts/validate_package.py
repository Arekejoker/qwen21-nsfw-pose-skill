#!/usr/bin/env python3
"""Offline integrity checks for the shareable Qwen-Image pose package."""
from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # optional locally; CI installs PyYAML
    yaml = None

ROOT = Path(__file__).resolve().parent.parent
errors: list[str] = []


def check(condition: bool, message: str) -> None:
    if not condition:
        errors.append(message)


python_files = sorted((ROOT / "scripts").glob("*.py"))
for path in python_files:
    try:
        ast.parse(path.read_text(encoding="utf-8"), filename=str(path.relative_to(ROOT)))
    except (SyntaxError, UnicodeDecodeError) as exc:
        errors.append(f"Python syntax error in {path.relative_to(ROOT)}: {exc}")

json_dirs = (
    ROOT / "workflows",
    ROOT / "prompts",
    ROOT / "downloads" / "samples",
    ROOT / "pose_library" / "local_user_poses",
    ROOT / "pose_library" / "gallery_poses",
    ROOT / "reference_library" / "catalog",
)
json_files = sorted(path for directory in json_dirs for path in directory.rglob("*.json"))
for path in json_files:
    try:
        json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        errors.append(f"Invalid JSON in {path.relative_to(ROOT)}: {exc}")

pose_dir = ROOT / "pose_library" / "local_user_poses" / "Uncategorized"
pose_jsons = sorted(pose_dir.glob("*.json"))
pose_previews = sorted(pose_dir.glob("*.webp"))
check(len(pose_jsons) == 55, f"expected 55 curated pose JSONs, found {len(pose_jsons)}")
check(len(pose_previews) == 55, f"expected 55 pose previews, found {len(pose_previews)}")
for path in pose_jsons:
    check(path.with_suffix(".webp").is_file(), f"missing pose preview for {path.name}")
for path in pose_previews:
    check(path.with_suffix(".json").is_file(), f"missing pose JSON for {path.name}")
    check(path.stat().st_size > 0, f"empty pose preview file: {path.name}")

gallery_catalog = ROOT / "pose_library" / "gallery_poses" / "catalog.json"
gallery: list = []
check(gallery_catalog.is_file(), "missing pose_library/gallery_poses/catalog.json")
check(
    (ROOT / "pose_library" / "gallery_poses" / "README.md").is_file(),
    "missing pose_library/gallery_poses/README.md",
)
if gallery_catalog.is_file():
    try:
        gallery = json.loads(gallery_catalog.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        errors.append(f"Invalid pose atlas catalog: {exc}")
        gallery = []
    if isinstance(gallery, dict) and isinstance(gallery.get("items"), list):
        gallery = gallery["items"]
    check(isinstance(gallery, list) and len(gallery) == 1439,
          f"pose atlas catalog should have 1439 entries, found "
          f"{len(gallery) if isinstance(gallery, list) else 'n/a'}")
    if isinstance(gallery, list) and gallery:
        required = {"id", "体系", "姿势编号", "分类", "姿势名称", "角度", "原图"}
        check(all(required <= set(item) for item in gallery),
              "pose atlas entries are missing required fields")
        ids = [item.get("id") for item in gallery]
        check(len(ids) == len(set(ids)), "duplicate pose atlas ids")
        groups = {str(item.get("id", "")).rsplit("_", 1)[0] for item in gallery}
        check(len(groups) == 288, f"pose atlas should have 288 pose groups, found {len(groups)}")

reference_dir = ROOT / "reference_library"
check((reference_dir / "README.md").is_file(), "missing reference_library/README.md")
reference_catalogs = {
    "costume.json": 1407,
    "anime.json": 1760,
    "dynasties.json": 57,
    "portrait.json": 1499,
    "expression.json": 95,
    "hair.json": 122,
    "scene.json": 64,
    "light.json": 50,
    "prop.json": 32,
    "furniture.json": 41,
}
single_image = {"costume.json", "anime.json", "portrait.json"}
reference_total = 0
for filename, expected in reference_catalogs.items():
    path = reference_dir / "catalog" / filename
    check(path.is_file(), f"missing reference catalog: {filename}")
    if not path.is_file():
        continue
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        errors.append(f"Invalid reference catalog {filename}: {exc}")
        continue
    if not isinstance(data, list):
        errors.append(f"reference catalog {filename} should be a list")
        continue
    reference_total += len(data)
    check(len(data) == expected, f"{filename} should have {expected} items, found {len(data)}")
    ids = [item.get("id") for item in data]
    check(len(ids) == len(set(ids)), f"duplicate ids in {filename}")
    for item in data:
        check("id" in item and "zh" in item, f"{filename} item missing id/zh")
        if filename in single_image:
            check(bool(item.get("t")), f"{filename} item missing thumbnail: {item.get('id')}")
        else:
            angles = item.get("angles")
            if not angles:
                # hair is a mixed collection: H037+ are single-image items
                check(filename == "hair.json" and bool(item.get("t")),
                      f"{filename} item missing angles: {item.get('id')}")
                continue
            for angle in angles:
                check(any(angle.get(key) for key in ("t", "i", "o")),
                      f"{filename} angle missing image: {item.get('id')}")
check(reference_total == sum(reference_catalogs.values()),
      f"reference catalogs total {reference_total}, expected {sum(reference_catalogs.values())}")

readmes = [ROOT / "README.md", ROOT / "README.en.md"]
image_paths: list[str] = []
for readme in readmes:
    check(readme.is_file(), f"missing {readme.name}")
    if not readme.is_file():
        continue
    images = re.findall(r'<img\s+[^>]*src="([^"]+)"', readme.read_text(encoding="utf-8"))
    image_paths.extend(images)
    check(bool(images), f"{readme.name} has no embedded showcase images")
    for image_path in images:
        local_path = image_path.split("?", 1)[0]  # strip cache-busting query
        target = ROOT / local_path
        check(target.is_file(), f"README image does not exist: {local_path}")
        if target.is_file():
            check(target.stat().st_size > 0, f"empty README image: {local_path}")

for relative in (
    "LICENSE",
    "SKILL.md",
    "install/setup.md",
    "references/src_standing.png",
    "downloads/samples/phase5_meta.json",
    "reference_library/web/index.html",
    "reference_library/web/app.js",
    "reference_library/web/style.css",
    "reference_library/web/README.md",
    "qpose.py",
    "bin/qpose",
    "studio/README.md",
    "studio/pose3d/index.html",
    "studio/pose3d/app.js",
    "studio/pose3d/catalog.json",
    "studio/pose3d/pose_studio/assets/pose_studio_makehuman.v2.bin.gz",
):
    check((ROOT / relative).is_file(), f"missing required package file: {relative}")

# qpose card must stay standalone: every preview has to be an embedded data URL
sys.path.insert(0, str(ROOT))
try:
    import qpose
except Exception as exc:  # noqa: BLE001 - report, do not crash the checker
    errors.append(f"cannot import qpose.py: {exc}")
else:
    try:
        card_rows = qpose._card_items(qpose._load_pose_catalog())
    except Exception as exc:  # noqa: BLE001
        errors.append(f"qpose card data failed: {exc}")
    else:
        check(len(card_rows) == len(pose_jsons),
              f"qpose card should include {len(pose_jsons)} poses, found {len(card_rows)}")
        check(all(str(row.get("preview", "")).startswith("data:image/")
                  and ";base64," in str(row.get("preview", ""))
                  for row in card_rows),
              "qpose card previews must be embedded data: URLs")

    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    match = re.search(r"^## \[(\d+\.\d+\.\d+)\]", changelog, re.MULTILINE)
    check(match is not None, "CHANGELOG has no versioned release heading")
    if match:
        check(match.group(1) == qpose.VERSION,
              f"qpose VERSION {qpose.VERSION} does not match CHANGELOG {match.group(1)}")

skill_path = ROOT / "SKILL.md"
if skill_path.is_file():
    text = skill_path.read_text(encoding="utf-8")
    parts = text.split("---", 2)
    check(len(parts) >= 3, "SKILL.md has no YAML frontmatter")
    if len(parts) >= 3:
        if yaml is None:
            print("SKIP: PyYAML not installed; SKILL.md frontmatter not validated", file=sys.stderr)
        else:
            try:
                front = yaml.safe_load(parts[1])
            except yaml.YAMLError as exc:
                errors.append(f"invalid SKILL.md frontmatter: {exc}")
            else:
                check(isinstance(front, dict), "SKILL.md frontmatter is not a mapping")
                if isinstance(front, dict):
                    check(front.get("name") == "qwen21-nsfw-pose",
                          "SKILL.md frontmatter name must be qwen21-nsfw-pose")
                    description = front.get("description")
                    check(isinstance(description, str) and bool(description.strip()),
                          "SKILL.md description must be a non-empty string")
                    check("Triggers" not in front,
                          "SKILL.md description must be a YAML scalar (Triggers parsed as a key)")

if errors:
    for error in errors:
        print(f"FAIL: {error}", file=sys.stderr)
    raise SystemExit(1)

print(
    f"OK: {len(python_files)} Python files, {len(json_files)} JSON files, "
    f"{len(pose_jsons)} pose JSON/preview pairs, {len(gallery)} atlas entries, "
    f"{reference_total} reference items, {len(image_paths)} README images"
)
