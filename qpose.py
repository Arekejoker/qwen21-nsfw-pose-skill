#!/usr/bin/env python3
"""qpose — agent-first CLI for the Qwen pose / reference / generation framework.

Design goals
------------
* One stable entry point for any agent (Claude Code, Codex, Cursor, OpenClaw, ...).
* Every command supports ``--json`` and returns the same envelope:
      {"ok": true,  "command": "pose.list", "data": ...}
      {"ok": false, "command": "pose.list", "error": {"message": "...", "hint": "..."}}
* Exit code 0 on success, 1 on runtime error, 2 on usage error.
* No interactive prompts. Safe to call from scripts.

The heavy lifting stays in ``scripts/``; this file is the stable public contract.
"""

from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import os
import re
import sys
import webbrowser
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
SCRIPTS = ROOT / "scripts"
VIEWER_DIR = ROOT / "studio" / "pose3d"
POSE_CATALOG = VIEWER_DIR / "catalog.json"
# Package version — same value as the top CHANGELOG entry and the git tag.
# Bump it in the release commit; scripts/validate_package.py enforces the match.
VERSION = "1.3.3"
DEFAULT_PORT = 8787


# ---------------------------------------------------------------------------
# envelope helpers
# ---------------------------------------------------------------------------

def envelope(command: str, data=None, error: str | None = None, hint: str | None = None) -> dict:
    if error is not None:
        payload = {"ok": False, "command": command, "error": {"message": error}}
        if hint:
            payload["error"]["hint"] = hint
        return payload
    return {"ok": True, "command": command, "data": data}


def emit(command: str, data, as_json: bool, human: str | None = None) -> int:
    if as_json:
        print(json.dumps(envelope(command, data=data), ensure_ascii=False, indent=1))
    elif human is not None:
        print(human)
    return 0


def fail(command: str, message: str, as_json: bool, hint: str | None = None) -> int:
    if as_json:
        print(json.dumps(envelope(command, error=message, hint=hint), ensure_ascii=False, indent=1))
    else:
        print(f"qpose: {message}", file=sys.stderr)
        if hint:
            print(f"hint: {hint}", file=sys.stderr)
    return 1


def _last_json_line(text: str):
    for line in reversed(text.splitlines()):
        line = line.strip()
        if line.startswith("{"):
            try:
                return json.loads(line)
            except json.JSONDecodeError:
                continue
    return None


def delegate(command: str, script: str, argv: list[str], as_json: bool,
             json_passthrough: bool = False) -> int:
    """Run one of the repo scripts and normalise its output into the envelope."""
    import subprocess

    cmd = [sys.executable, str(SCRIPTS / script), *argv]
    if as_json and json_passthrough:
        cmd.append("--json")
    proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True)
    if proc.returncode != 0:
        message = (proc.stderr or proc.stdout or f"{script} exited {proc.returncode}").strip()
        return fail(command, message, as_json)
    if as_json:
        text = proc.stdout.strip()
        data = None
        if text:
            try:
                data = json.loads(text)
            except json.JSONDecodeError:
                data = _last_json_line(text)
                if data is None:
                    data = text
        print(json.dumps(envelope(command, data=data), ensure_ascii=False, indent=1))
    else:
        if proc.stdout:
            sys.stdout.write(proc.stdout)
        if proc.stderr:
            sys.stderr.write(proc.stderr)
    return 0


# ---------------------------------------------------------------------------
# capabilities
# ---------------------------------------------------------------------------

CAPABILITIES = {
    "name": "qpose",
    "version": VERSION,
    "description": "Agent-first CLI for Qwen pose / reference / generation workflows.",
    "contract": {
        "json_envelope": {"ok": True, "command": "<command>", "data": "<payload>"},
        "error_envelope": {
            "ok": False,
            "command": "<command>",
            "error": {"message": "<what failed>", "hint": "<optional next step>"},
        },
        "exit_codes": {"0": "success", "1": "runtime error", "2": "usage error"},
        "json_flag": "add --json to any command",
    },
    "commands": {
        "version": {"usage": "qpose version [--json]"},
        "capabilities": {"usage": "qpose capabilities [--json]"},
        "doctor": {
            "usage": "qpose doctor [--json]",
            "description": "read-only environment self-check (ComfyUI, models, LoRAs, pose library)",
        },
        "pose.list": {
            "usage": "qpose pose list [--query Q] [--limit N] [--json]",
            "returns": "array of {id,name,category,json,preview} (55 bundled VNCCS poses)",
        },
        "pose.show": {
            "usage": "qpose pose show <id> [--full] [--json]",
            "returns": "{id,name,category,bones,prompt,json,preview} or the full pose with --full",
        },
        "pose.view": {
            "usage": "qpose pose view [<id>] [--port N] [--url-only] [--no-open] [--json]",
            "returns": "3D viewer URL; ?pose=<id> preselects the pose; --json does not open a browser",
        },
        "gallery.stats": {"usage": "qpose gallery stats [--json]"},
        "gallery.list": {
            "usage": "qpose gallery list [--query Q] [--angle A] [--category C] [--family F] [--group G] [--json]",
            "returns": "online pose atlas entries (288 groups / 1,439 renders)",
        },
        "gallery.fetch": {
            "usage": "qpose gallery fetch (--id ID... | --all | filters) [--depth] [--dest DIR] [--json]",
        },
        "gallery.sync": {"usage": "qpose gallery sync [--url URL] [--json]"},
        "ref.collections": {
            "usage": "qpose ref collections [--json]",
            "returns": "12 collections with item/image counts",
        },
        "ref.stats": {"usage": "qpose ref stats [--json]"},
        "ref.list": {
            "usage": "qpose ref list --collection NAME [--query Q] [--category C] [--line L] [--angle A] [--id ID...] [--json]",
        },
        "ref.fetch": {
            "usage": "qpose ref fetch --collection NAME (--id ID... | --all | filters) [--variant original|thumb] [--json]",
        },
        "ref.sync": {"usage": "qpose ref sync [--collection NAME] [--json]"},
        "generate.t2i": {
            "usage": "qpose generate t2i --name N --prompt P --out PATH [--lora L] [--seed N] [--refine] [--json]",
            "route": "①",
        },
        "generate.edit": {
            "usage": "qpose generate edit --input IMG --name N --prompt P --out PATH [--refine] [--json]",
            "route": "②",
        },
        "generate.transfer": {
            "usage": "qpose generate transfer --char IMG (--pose-ref IMG | --gallery-pose ID) --out PATH [--json]",
            "route": "③",
        },
        "serve": {
            "usage": "qpose serve [--port 8787] [--bind 127.0.0.1] [--json]",
            "description": "static server for the 3D viewer / picker",
        },
        "card": {
            "usage": "qpose card [--out FILE] [--viewer-base URL] [--query Q] [--limit N] [--json]",
            "description": "self-contained HTML card for agent side panels (2D thumbnails + 3D deep link)",
        },
    },
    "environment": {
        "COMFYUI_URL": "default http://127.0.0.1:8188",
        "COMFYUI_INPUT": "ComfyUI input dir",
        "COMFYUI_OUTPUT": "ComfyUI output dir",
        "POSELAB": "repo root (auto-detected)",
        "QPOSE_VIEWER_BASE": "default card viewer base (remote side panels need a reachable URL)",
    },
}


# ---------------------------------------------------------------------------
# pose commands (bundled VNCCS 3D poses)
# ---------------------------------------------------------------------------

def _load_pose_catalog() -> list[dict]:
    if not POSE_CATALOG.is_file():
        raise FileNotFoundError(f"pose catalog missing: {POSE_CATALOG}")
    return json.loads(POSE_CATALOG.read_text(encoding="utf-8"))


def _find_pose(items: list[dict], needle: str) -> dict | None:
    needle = needle.strip()
    for item in items:
        if item["id"] == needle:
            return item
    lower = needle.lower()
    for item in items:
        if item["name"].lower() == lower:
            return item
    for item in items:
        if lower in item["id"].lower() or lower in item["name"].lower():
            return item
    return None


def cmd_pose_list(args) -> int:
    items = _load_pose_catalog()
    query = (args.query or "").strip().lower()
    if query:
        items = [i for i in items if query in i["name"].lower() or query in i["category"].lower()
                 or query in i["id"].lower()]
    if args.limit:
        items = items[: args.limit]
    if args.json:
        return emit("pose.list", items, True)
    if not items:
        print("没有匹配的姿势。", file=sys.stderr)
        return 1
    for item in items:
        print(f"{item['id']:<52} {item['name']}")
    return 0


def cmd_pose_show(args) -> int:
    items = _load_pose_catalog()
    item = _find_pose(items, args.id)
    if item is None:
        return fail("pose.show", f"pose not found: {args.id}", args.json,
                    hint="run `qpose pose list` to see ids")
    pose_path = (VIEWER_DIR / item["json"]).resolve()
    pose = json.loads(pose_path.read_text(encoding="utf-8"))
    data = {
        "id": item["id"],
        "name": item["name"],
        "category": item["category"],
        "json": str(pose_path),
        "preview": str((VIEWER_DIR / item["preview"]).resolve()) if item.get("preview") else None,
        "bones": len(pose.get("bones") or {}),
        "prompt": pose.get("prompt") or "",
        "schema_version": pose.get("schema_version"),
    }
    if args.full:
        data["pose"] = pose
    if args.json:
        return emit("pose.show", data, True)
    print(f"id       : {data['id']}")
    print(f"name     : {data['name']}")
    print(f"category : {data['category']}")
    print(f"bones    : {data['bones']}")
    print(f"json     : {data['json']}")
    print(f"preview  : {data['preview']}")
    return 0


def _server_alive(port: int) -> bool:
    try:
        with urlopen(f"http://127.0.0.1:{port}/studio/pose3d/", timeout=2) as response:
            return response.status == 200
    except Exception:
        return False


def cmd_pose_view(args) -> int:
    port = args.port
    query = f"?pose={quote(args.id)}" if args.id else ""
    url = f"http://127.0.0.1:{port}/studio/pose3d/{query}"
    if args.url_only:
        if args.json:
            return emit("pose.view", {"url": url, "server": _server_alive(port)}, True)
        print(url)
        return 0
    if not _server_alive(port):
        return fail(
            "pose.view",
            f"no viewer server on 127.0.0.1:{port}",
            args.json,
            hint=f"run `qpose serve --port {port}` in another terminal, or use --url-only",
        )
    if not args.no_open and not args.json:
        webbrowser.open(url)
    if args.json:
        return emit("pose.view", {"url": url, "server": True}, True)
    print(url)
    return 0


# ---------------------------------------------------------------------------
# gallery commands (online atlas)
# ---------------------------------------------------------------------------

def cmd_gallery(args) -> int:
    argv: list[str] = [args.gallery_cmd]
    if args.gallery_cmd in ("stats",):
        return delegate("gallery.stats", "gallery_poses.py", argv, args.json,
                        json_passthrough=True)
    if args.gallery_cmd == "list":
        for flag in ("family", "category", "angle", "query", "group"):
            value = getattr(args, flag, None)
            if value:
                argv += [f"--{flag}", value]
        if args.limit:
            argv += ["--limit", str(args.limit)]
        return delegate("gallery.list", "gallery_poses.py", argv, args.json,
                        json_passthrough=True)
    if args.gallery_cmd == "fetch":
        for flag in ("family", "category", "angle", "query", "group"):
            value = getattr(args, flag, None)
            if value:
                argv += [f"--{flag}", value]
        if args.id:
            argv += ["--id", *args.id]
        if args.all:
            argv.append("--all")
        if args.depth:
            argv.append("--depth")
        if args.dest:
            argv += ["--dest", args.dest]
        if args.force:
            argv.append("--force")
        if args.dry_run:
            argv.append("--dry-run")
        return delegate("gallery.fetch", "gallery_poses.py", argv, args.json,
                        json_passthrough=True)
    if args.gallery_cmd == "sync":
        if args.url:
            argv += ["--url", args.url]
        return delegate("gallery.sync", "gallery_poses.py", argv, args.json,
                        json_passthrough=True)
    return 2


# ---------------------------------------------------------------------------
# reference-library commands (12 collections)
# ---------------------------------------------------------------------------

def cmd_ref(args) -> int:
    argv: list[str] = [args.ref_cmd]
    if args.ref_cmd in ("collections", "stats"):
        return delegate(f"ref.{args.ref_cmd}", "reference_library.py", argv, args.json,
                        json_passthrough=True)
    if args.ref_cmd == "list":
        argv += ["--collection", args.collection]
        for flag in ("query", "category", "line", "angle", "group"):
            value = getattr(args, flag, None)
            if value:
                argv += [f"--{flag}", value]
        if args.id:
            argv += ["--id", *args.id]
        if args.limit:
            argv += ["--limit", str(args.limit)]
        return delegate("ref.list", "reference_library.py", argv, args.json,
                        json_passthrough=True)
    if args.ref_cmd == "fetch":
        argv += ["--collection", args.collection]
        for flag in ("query", "category", "line", "angle", "group"):
            value = getattr(args, flag, None)
            if value:
                argv += [f"--{flag}", value]
        if args.id:
            argv += ["--id", *args.id]
        if args.all:
            argv.append("--all")
        if args.depth:
            argv.append("--depth")
        if args.variant:
            argv += ["--variant", args.variant]
        if args.dest:
            argv += ["--dest", args.dest]
        if args.force:
            argv.append("--force")
        if args.dry_run:
            argv.append("--dry-run")
        return delegate("ref.fetch", "reference_library.py", argv, args.json,
                        json_passthrough=True)
    if args.ref_cmd == "sync":
        if args.collection:
            argv += ["--collection", args.collection]
        return delegate("ref.sync", "reference_library.py", argv, args.json,
                        json_passthrough=True)
    return 2


# ---------------------------------------------------------------------------
# generation
# ---------------------------------------------------------------------------

def _add_common_generate(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--name", required=True, help="run name / ComfyUI subfolder")
    parser.add_argument("--prompt", required=True)
    parser.add_argument("--out", required=True, help="output image path")
    parser.add_argument("--negative", default="")
    parser.add_argument("--seed", type=int, default=424242)
    parser.add_argument("--steps", type=int, default=40)
    parser.add_argument("--cfg", type=float, default=1.0)
    parser.add_argument("--sampler", default="euler")
    parser.add_argument("--scheduler", default="simple")
    parser.add_argument("--width", type=int, default=1344)
    parser.add_argument("--height", type=int, default=768)
    parser.add_argument("--resolution", type=int, default=1024)
    parser.add_argument("--lora")
    parser.add_argument("--lora-strength", type=float, default=0.8)
    parser.add_argument("--refine", action="store_true",
                        help="add the hires refine pass (lanczos upscale + low-denoise resample)")
    parser.add_argument("--refine-scale", type=float, default=2.0)
    parser.add_argument("--refine-denoise", type=float, default=0.35)
    parser.add_argument("--refine-steps", type=int, default=25)
    parser.add_argument("--json", action="store_true")


def _add_refine_flags(argv: list[str], args) -> None:
    if args.refine:
        argv += ["--refine", "--refine-scale", str(args.refine_scale),
                 "--refine-denoise", str(args.refine_denoise),
                 "--refine-steps", str(args.refine_steps)]


def cmd_generate_t2i(args) -> int:
    argv = [
        "--mode", "t2i", "--name", args.name, "--prompt", args.prompt,
        "--out", args.out, "--negative", args.negative,
        "--seed", str(args.seed), "--steps", str(args.steps),
        "--cfg", str(args.cfg), "--sampler", args.sampler,
        "--scheduler", args.scheduler,
        "--width", str(args.width), "--height", str(args.height),
        "--resolution", str(args.resolution),
        "--lora-strength", str(args.lora_strength),
    ]
    if args.lora:
        argv += ["--lora", args.lora]
    _add_refine_flags(argv, args)
    return delegate("generate.t2i", "qwen_pose_test.py", argv, args.json)


def cmd_generate_edit(args) -> int:
    argv = [
        "--mode", "edit", "--input", args.input, "--name", args.name,
        "--prompt", args.prompt, "--out", args.out, "--negative", args.negative,
        "--seed", str(args.seed), "--steps", str(args.steps),
        "--cfg", str(args.cfg), "--sampler", args.sampler,
        "--scheduler", args.scheduler, "--denoise", str(args.denoise),
        "--resolution", str(args.resolution),
        "--lora-strength", str(args.lora_strength),
    ]
    if args.lora:
        argv += ["--lora", args.lora]
    _add_refine_flags(argv, args)
    return delegate("generate.edit", "qwen_pose_test.py", argv, args.json)


def cmd_generate_transfer(args) -> int:
    argv = [
        "--char", args.char, "--out", args.out,
        "--seed", str(args.seed), "--steps", str(args.steps),
        "--cfg", str(args.cfg), "--sampler", args.sampler,
        "--scheduler", args.scheduler, "--resolution", str(args.resolution),
        "--lora", args.lora, "--lora-strength", str(args.lora_strength),
    ]
    if args.name:
        argv += ["--name", args.name]
    if args.pose_ref:
        argv += ["--pose-ref", args.pose_ref]
    if args.gallery_pose:
        argv += ["--gallery-pose", args.gallery_pose]
    if args.prompt:
        argv += ["--prompt", args.prompt]
    if args.negative:
        argv += ["--negative", args.negative]
    return delegate("generate.transfer", "run_pose_transfer.py", argv, args.json)


# ---------------------------------------------------------------------------
# inline card (agent side panels)
# ---------------------------------------------------------------------------

_CARD_TEMPLATE = """<!doctype html>
<html lang="zh">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  :root { color-scheme: light dark; }
  * { box-sizing: border-box; }
  html, body { margin: 0; padding: 0; }
  body {
    font: 13px/1.45 var(--font-sans, system-ui, -apple-system, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif);
    color: var(--foreground, #1f2430);
  }
  @media (prefers-color-scheme: dark) { body { color: var(--foreground, #e8edf4); } }
  #qpose-card { display: flex; flex-direction: column; gap: 10px; padding-bottom: 8px; }
  .head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .meta { min-width: 150px; }
  .title { font-size: 15px; font-weight: 650; letter-spacing: .01em; }
  .sub { color: var(--muted, #7b8494); font-size: 11.5px; margin-top: 2px; }
  .grow { flex: 1; }
  #search {
    width: 168px; max-width: 42vw; padding: 6px 9px;
    border: 1px solid var(--border, rgba(127,127,127,.3));
    border-radius: var(--radius, 8px);
    background: var(--background, transparent); color: inherit; font: inherit; outline: none;
  }
  #search:focus { border-color: var(--primary, #3b82f6); }
  .open {
    text-decoration: none; font-weight: 600; font-size: 12.5px;
    color: var(--primary, #2563eb); white-space: nowrap;
  }
  .open:hover { text-decoration: underline; }
  .grid {
    display: grid; grid-template-columns: repeat(auto-fill, minmax(104px, 1fr));
    gap: 8px; max-height: 420px; overflow: auto; padding: 2px;
  }
  .pose {
    display: flex; flex-direction: column; gap: 4px; padding: 5px;
    border: 1px solid var(--border, rgba(127,127,127,.25));
    border-radius: var(--radius, 8px);
    background: var(--card, transparent); cursor: pointer; text-align: left;
    color: inherit; font: inherit;
  }
  .pose:hover { border-color: var(--primary, #3b82f6); }
  .pose.active { border-color: var(--primary, #3b82f6); box-shadow: 0 0 0 1px var(--primary, #3b82f6) inset; }
  .pose img {
    width: 100%; aspect-ratio: 3 / 4; object-fit: contain;
    border-radius: calc(var(--radius, 8px) - 3px); background: rgba(127,127,127,.08);
  }
  .pose span {
    font-size: 10.5px; line-height: 1.3; color: var(--muted, #7b8494);
    display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
  }
</style>
</head>
<body>
<div id="qpose-card">
  <div class="head">
    <div class="meta">
      <div class="title">姿势库</div>
      <div class="sub" id="sel">__COUNT__ 个 VNCCS 3D 姿势 · 点选后在 3D 中查看</div>
    </div>
    <div class="grow"></div>
    <input id="search" type="search" placeholder="搜索姿势…" autocomplete="off">
    <a id="open" class="open" target="_blank" rel="noreferrer">在 3D 中打开 →</a>
  </div>
  <div class="grid" id="grid"></div>
</div>
<script>
const POSES = __DATA__;
const VIEWER = __VIEWER__;
const grid = document.getElementById('grid');
const search = document.getElementById('search');
const sel = document.getElementById('sel');
const open = document.getElementById('open');
let current = null;

function applySelection(p, button) {
  current = p;
  const active = grid.querySelector('.pose.active');
  if (active) active.classList.remove('active');
  if (button) button.classList.add('active');
  sel.textContent = '已选：' + p.name;
  open.href = VIEWER + '/studio/pose3d/?pose=' + encodeURIComponent(p.id);
}

function render() {
  const q = search.value.trim().toLowerCase();
  grid.replaceChildren();
  const rows = POSES.filter((p) => !q
    || p.name.toLowerCase().includes(q)
    || p.id.toLowerCase().includes(q));
  for (const p of rows) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'pose' + (current && current.id === p.id ? ' active' : '');
    const img = document.createElement('img');
    img.src = p.preview;
    img.alt = '';
    img.loading = 'lazy';
    const label = document.createElement('span');
    label.textContent = p.name;
    button.append(img, label);
    button.addEventListener('click', () => applySelection(p, button));
    grid.appendChild(button);
  }
  if (current) {
    applySelection(current, grid.querySelector('.pose.active'));
  } else {
    sel.textContent = '点一个姿势';
  }
}
search.addEventListener('input', render);
if (POSES.length) current = POSES[0];
render();
</script>
</body>
</html>
"""


def _script_json(value) -> str:
    """JSON for an inline <script> block; '<' must not close the element."""
    return json.dumps(value, ensure_ascii=False).replace("<", "\\u003c")


def _render_card(rows: list[dict], viewer_base: str) -> str:
    replacements = {
        "DATA": _script_json(rows),
        "VIEWER": _script_json(viewer_base.rstrip("/")),
        "COUNT": str(len(rows)),
    }
    return re.sub(r"__(DATA|VIEWER|COUNT)__",
                  lambda match: replacements[match.group(1)], _CARD_TEMPLATE)


def _card_items(items: list[dict]) -> list[dict]:
    from urllib.parse import unquote

    rows = []
    for item in items:
        preview = item.get("preview")
        if not preview:
            continue
        path = (VIEWER_DIR / unquote(preview)).resolve()
        if not path.is_file():
            raise FileNotFoundError(f"pose preview missing: {path}")
        mime = mimetypes.guess_type(path.name)[0] or "image/webp"
        encoded = base64.b64encode(path.read_bytes()).decode("ascii")
        rows.append({
            "id": item["id"],
            "name": item["name"],
            "preview": f"data:{mime};base64,{encoded}",
        })
    return rows


def cmd_card(args) -> int:
    items = _load_pose_catalog()
    query = (args.query or "").strip().lower()
    if query:
        items = [i for i in items if query in i["name"].lower() or query in i["id"].lower()]
    if args.limit:
        items = items[: args.limit]
    rows = _card_items(items)
    if not rows:
        return fail("card", "no poses matched", args.json)
    html = _render_card(rows, args.viewer_base)
    out = Path(args.out) if args.out else VIEWER_DIR / "card.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    data = {"out": str(out.resolve()), "poses": len(rows), "viewer_base": args.viewer_base}
    if args.viewer_base.startswith(("http://127.0.0.1", "https://127.0.0.1",
                                    "http://localhost", "https://localhost",
                                    "http://[::1]", "https://[::1]")):
        data["warning"] = "viewer_base is local; remote side panels need a reachable URL"
    if args.json:
        return emit("card", data, True)
    if "warning" in data:
        print(f"qpose: warning: {data['warning']}", file=sys.stderr)
    print(out.resolve())
    return 0


# ---------------------------------------------------------------------------
# serve
# ---------------------------------------------------------------------------

def cmd_serve(args) -> int:
    import functools
    import http.server

    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT))
    try:
        with http.server.ThreadingHTTPServer((args.bind, args.port), handler) as httpd:
            port = httpd.server_address[1]
            urls = [
                f"http://{args.bind}:{port}/studio/pose3d/",
                f"http://{args.bind}:{port}/reference_library/web/",
            ]
            if args.json:
                emit("serve", {"bind": args.bind, "port": port, "urls": urls}, True)
            else:
                print(f"qpose serve: {urls[0]}")
                print(f"             {urls[1]}")
            sys.stdout.flush()
            httpd.serve_forever()
    except KeyboardInterrupt:
        return 0
    except OSError as exc:
        return fail("serve", f"cannot bind {args.bind}:{args.port}: {exc}", args.json)
    return 0


# ---------------------------------------------------------------------------
# parser
# ---------------------------------------------------------------------------

def _non_negative_int(text: str) -> int:
    value = int(text)
    if value < 0:
        raise argparse.ArgumentTypeError("must be 0 or greater")
    return value


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="qpose",
        description="Agent-first CLI for the Qwen pose / reference / generation framework.",
        epilog="Every command supports --json. See `qpose capabilities --json`.",
    )
    parser.add_argument("--version", action="version", version=f"qpose {VERSION}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_version = sub.add_parser("version", help="print qpose version")
    p_version.add_argument("--json", action="store_true")
    p_version.set_defaults(func=lambda a: emit(
        "version", {"name": "qpose", "version": VERSION}, a.json, f"qpose {VERSION}"))

    p_caps = sub.add_parser("capabilities", help="machine-readable command manifest")
    p_caps.add_argument("--json", action="store_true")
    p_caps.set_defaults(func=lambda a: _cmd_capabilities(a))

    p_doctor = sub.add_parser("doctor", help="read-only environment self-check")
    p_doctor.add_argument("--json", action="store_true")
    p_doctor.set_defaults(func=lambda a: delegate("doctor", "doctor.py", [], a.json,
                                                  json_passthrough=True))

    # pose
    p_pose = sub.add_parser("pose", help="bundled VNCCS 3D poses")
    pose_sub = p_pose.add_subparsers(dest="pose_cmd", required=True)

    p_pose_list = pose_sub.add_parser("list", help="list / search poses")
    p_pose_list.add_argument("--query")
    p_pose_list.add_argument("--limit", type=_non_negative_int, default=0)
    p_pose_list.add_argument("--json", action="store_true")
    p_pose_list.set_defaults(func=cmd_pose_list)

    p_pose_show = pose_sub.add_parser("show", help="show one pose")
    p_pose_show.add_argument("id")
    p_pose_show.add_argument("--full", action="store_true")
    p_pose_show.add_argument("--json", action="store_true")
    p_pose_show.set_defaults(func=cmd_pose_show)

    p_pose_view = pose_sub.add_parser("view", help="open the 3D viewer")
    p_pose_view.add_argument("id", nargs="?")
    p_pose_view.add_argument("--port", type=int, default=DEFAULT_PORT)
    p_pose_view.add_argument("--url-only", action="store_true")
    p_pose_view.add_argument("--no-open", action="store_true")
    p_pose_view.add_argument("--json", action="store_true")
    p_pose_view.set_defaults(func=cmd_pose_view)

    # gallery
    p_gallery = sub.add_parser("gallery", help="online pose atlas (288 groups / 1,439 renders)")
    gallery_sub = p_gallery.add_subparsers(dest="gallery_cmd", required=True)

    p_g_stats = gallery_sub.add_parser("stats")
    p_g_stats.add_argument("--json", action="store_true")
    p_g_stats.set_defaults(func=cmd_gallery)

    p_g_list = gallery_sub.add_parser("list")
    for flag in ("family", "category", "angle", "query", "group"):
        p_g_list.add_argument(f"--{flag}")
    p_g_list.add_argument("--limit", type=_non_negative_int, default=0)
    p_g_list.add_argument("--json", action="store_true")
    p_g_list.set_defaults(func=cmd_gallery)

    p_g_fetch = gallery_sub.add_parser("fetch")
    for flag in ("family", "category", "angle", "query", "group"):
        p_g_fetch.add_argument(f"--{flag}")
    p_g_fetch.add_argument("--id", nargs="+")
    p_g_fetch.add_argument("--all", action="store_true")
    p_g_fetch.add_argument("--depth", action="store_true")
    p_g_fetch.add_argument("--dest")
    p_g_fetch.add_argument("--force", action="store_true")
    p_g_fetch.add_argument("--dry-run", action="store_true")
    p_g_fetch.add_argument("--json", action="store_true")
    p_g_fetch.set_defaults(func=cmd_gallery)

    p_g_sync = gallery_sub.add_parser("sync")
    p_g_sync.add_argument("--url")
    p_g_sync.add_argument("--json", action="store_true")
    p_g_sync.set_defaults(func=cmd_gallery)

    # ref
    p_ref = sub.add_parser("ref", help="12-collection character reference library")
    ref_sub = p_ref.add_subparsers(dest="ref_cmd", required=True)

    p_r_collections = ref_sub.add_parser("collections")
    p_r_collections.add_argument("--json", action="store_true")
    p_r_collections.set_defaults(func=cmd_ref)

    p_r_stats = ref_sub.add_parser("stats")
    p_r_stats.add_argument("--json", action="store_true")
    p_r_stats.set_defaults(func=cmd_ref)

    p_r_list = ref_sub.add_parser("list")
    p_r_list.add_argument("--collection", required=True)
    for flag in ("query", "category", "line", "angle", "group"):
        p_r_list.add_argument(f"--{flag}")
    p_r_list.add_argument("--id", nargs="+")
    p_r_list.add_argument("--limit", type=_non_negative_int, default=0)
    p_r_list.add_argument("--json", action="store_true")
    p_r_list.set_defaults(func=cmd_ref)

    p_r_fetch = ref_sub.add_parser("fetch")
    p_r_fetch.add_argument("--collection", required=True)
    for flag in ("query", "category", "line", "angle", "group"):
        p_r_fetch.add_argument(f"--{flag}")
    p_r_fetch.add_argument("--id", nargs="+")
    p_r_fetch.add_argument("--all", action="store_true")
    p_r_fetch.add_argument("--depth", action="store_true")
    p_r_fetch.add_argument("--variant", choices=["original", "thumb"])
    p_r_fetch.add_argument("--dest")
    p_r_fetch.add_argument("--force", action="store_true")
    p_r_fetch.add_argument("--dry-run", action="store_true")
    p_r_fetch.add_argument("--json", action="store_true")
    p_r_fetch.set_defaults(func=cmd_ref)

    p_r_sync = ref_sub.add_parser("sync")
    p_r_sync.add_argument("--collection")
    p_r_sync.add_argument("--json", action="store_true")
    p_r_sync.set_defaults(func=cmd_ref)

    # generate
    p_gen = sub.add_parser("generate", help="run a generation route")
    gen_sub = p_gen.add_subparsers(dest="gen_cmd", required=True)

    p_t2i = gen_sub.add_parser("t2i", help="route ①: text to image + NSFW LoRA")
    _add_common_generate(p_t2i)
    p_t2i.set_defaults(func=cmd_generate_t2i)

    p_edit = gen_sub.add_parser("edit", help="route ②: edit an existing image")
    _add_common_generate(p_edit)
    p_edit.add_argument("--input", required=True)
    p_edit.add_argument("--denoise", type=float, default=1.0)
    p_edit.set_defaults(func=cmd_generate_edit)

    p_transfer = gen_sub.add_parser("transfer", help="route ③: pose transfer from a 3D doll")
    p_transfer.add_argument("--char", required=True)
    p_transfer.add_argument("--pose-ref")
    p_transfer.add_argument("--gallery-pose")
    p_transfer.add_argument("--out", required=True)
    p_transfer.add_argument("--name")
    p_transfer.add_argument("--prompt")
    p_transfer.add_argument("--negative", default="")
    p_transfer.add_argument("--seed", type=int, default=424242)
    p_transfer.add_argument("--steps", type=int, default=25)
    p_transfer.add_argument("--cfg", type=float, default=1.0)
    p_transfer.add_argument("--sampler", default="euler")
    p_transfer.add_argument("--scheduler", default="simple")
    p_transfer.add_argument("--resolution", type=int, default=1024)
    p_transfer.add_argument("--lora", default="VNCCS_QI2_PoseStudioV1.1.safetensors")
    p_transfer.add_argument("--lora-strength", type=float, default=1.0)
    p_transfer.add_argument("--json", action="store_true")
    p_transfer.set_defaults(func=cmd_generate_transfer)

    # card
    p_card = sub.add_parser("card", help="self-contained HTML pose card for agent side panels")
    p_card.add_argument("--out", help="output HTML path (default: studio/pose3d/card.html)")
    p_card.add_argument("--viewer-base",
                        default=os.environ.get("QPOSE_VIEWER_BASE") or "http://127.0.0.1:8787",
                        help="base URL of the running viewer server (env: QPOSE_VIEWER_BASE)")
    p_card.add_argument("--query")
    p_card.add_argument("--limit", type=_non_negative_int, default=0)
    p_card.add_argument("--json", action="store_true")
    p_card.set_defaults(func=cmd_card)

    # serve
    p_serve = sub.add_parser("serve", help="static server for the 3D viewer / picker")
    p_serve.add_argument("--port", type=int, default=DEFAULT_PORT)
    p_serve.add_argument("--bind", default="127.0.0.1")
    p_serve.add_argument("--json", action="store_true")
    p_serve.set_defaults(func=cmd_serve)

    return parser


def _cmd_capabilities(args) -> int:
    if args.json:
        return emit("capabilities", CAPABILITIES, True)
    print(f"qpose {VERSION} — {CAPABILITIES['description']}")
    print()
    for name, meta in CAPABILITIES["commands"].items():
        print(f"{name:<20} {meta['usage']}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except KeyboardInterrupt:
        return 130
    except Exception as exc:  # keep the agent contract even on unexpected errors
        return fail(getattr(args, "command", "qpose"), str(exc),
                    getattr(args, "json", False))


if __name__ == "__main__":
    raise SystemExit(main())
