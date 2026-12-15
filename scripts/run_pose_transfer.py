#!/usr/bin/env python3
"""Route ③: scripted pose transfer from a 3D mannequin render (no browser).

Verified recipe (2026-10-16, see SKILL.md §6):
  image 1 = 3D mannequin render (pose source). It must be a textureless 3D
            render such as a VNCCS PoseStudio doll capture — photo or
            illustration references bleed the reference person's features
            into the output.
  image 2 = the character to keep (identity).
  prompt  = "replace the pose of <image 2> with the pose of <image 1>.
             keep the character of <image 2>"
  LoRA    = VNCCS PoseStudio LoRA @ 1.0 (mandatory — without it the mannequin
            is ignored), 25 steps, cfg 1, euler/simple.

Mannequin renders come from a route-④ browser run (run_vnccs_ui.py saves the
doll capture as `doll_*.png` under the ComfyUI output directory) or from any
other 3D poser render of the target pose. With `--gallery-pose <id>` the script
downloads a white-model render from the online POSE & CHARACTER Atlas instead
(1,439 renders across 288 multi-angle pose groups); those references are nude
base bodies, so the default prompt there also asks to keep the clothes.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from qwen_pose_test import run, upload_image, MediaLockError  # noqa: E402
from gallery_poses import resolve_pose  # noqa: E402

DEFAULT_PROMPT = ("replace the pose of <image 2> with the pose of <image 1>. "
                  "keep the character of <image 2>")
GALLERY_PROMPT = ("replace the pose of <image 2> with the pose of <image 1>. "
                  "keep the character of <image 2>; keep the exact outfit of <image 2> "
                  "unchanged and do not remove any clothing")
# VNCCS_LORA swaps the PoseStudio LoRA file (e.g. V2) without editing the script; --lora still wins
DEFAULT_LORA = os.environ.get("VNCCS_LORA", "VNCCS_QI2_PoseStudioV1.1.safetensors")


def _parse() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Route ③: pose transfer from a 3D mannequin render (script, no browser)")
    p.add_argument("--char", required=True, help="character image (identity to keep)")
    p.add_argument("--pose-ref",
                   help="3D mannequin render of the target pose (pose source; NOT a photo)")
    p.add_argument("--gallery-pose",
                   help="pose id from the online atlas (e.g. full_sexy_P001_front); "
                        "downloads the white-model render when missing")
    p.add_argument("--out", required=True, help="output PNG path")
    p.add_argument("--name", help="run name / ComfyUI subfolder (default: from --out stem)")
    p.add_argument("--prompt",
                   help="override the default prompt (gallery refs default to keeping clothes)")
    p.add_argument("--negative", default="")
    p.add_argument("--seed", type=int, default=424242)
    p.add_argument("--steps", type=int, default=25)
    p.add_argument("--cfg", type=float, default=1.0)
    p.add_argument("--sampler", default="euler")
    p.add_argument("--scheduler", default="simple")
    p.add_argument("--resolution", type=int, default=1024)
    p.add_argument("--lora", default=DEFAULT_LORA)
    p.add_argument("--lora-strength", type=float, default=1.0)
    return p.parse_args()


def main() -> int:
    a = _parse()
    char = Path(a.char)
    if bool(a.pose_ref) == bool(a.gallery_pose):
        print("ERROR: give exactly one of --pose-ref or --gallery-pose", file=sys.stderr)
        return 2
    if a.gallery_pose:
        try:
            pose_ref = resolve_pose(a.gallery_pose)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            print(f"ERROR: could not resolve gallery pose: {exc}", file=sys.stderr)
            return 2
        print(f"gallery pose: {a.gallery_pose} -> {pose_ref}", file=sys.stderr)
    else:
        pose_ref = Path(a.pose_ref)
    prompt = a.prompt or (GALLERY_PROMPT if a.gallery_pose else DEFAULT_PROMPT)
    for label, path in (("character", char), ("pose reference", pose_ref)):
        if not path.is_file():
            print(f"ERROR: {label} not found: {path}", file=sys.stderr)
            return 2

    name = a.name or f"posetransfer_{Path(a.out).stem}"
    try:
        cfg = dict(
            mode="edit", name=name, prompt=prompt, negative=a.negative,
            seed=a.seed, steps=a.steps, cfg=a.cfg, sampler=a.sampler,
            scheduler=a.scheduler, denoise=1.0, resolution=a.resolution, out=a.out,
            image_name=upload_image(pose_ref), source=str(pose_ref),   # image 1 = pose source
            image2_name=upload_image(char), source2=str(char),         # image 2 = character
            lora=a.lora, lora_strength=a.lora_strength,
        )
        res = run(cfg)
    except (MediaLockError, TimeoutError, RuntimeError, OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({"out": res["out"], "seconds": res["seconds"], "ok": res["ok"]},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
