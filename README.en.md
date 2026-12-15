# qwen21-nsfw-pose

[![Package checks](https://github.com/Arekejoker/qwen21-nsfw-pose-skill/actions/workflows/validate.yml/badge.svg?branch=main)](https://github.com/Arekejoker/qwen21-nsfw-pose-skill/actions/workflows/validate.yml)

English | [中文](README.md)

**A complete local Qwen-Image 2.1 NSFW / pose pipeline** — author-grade prompt structure + NSFW LoRAs + a 136-pose VNCCS 3D library + 288 pose groups / 1,439 online references + 12 character-reference libraries (5,703 entries) + precise mannequin pose control with VNCCS.

Built on ComfyUI + the `qwen_image_2.1_int8_convrot` base kit (the same base model the Civitai authors use). The authors' showcase images were reproduced and verified (2026-10-12).

- For: Claude Code / Codex / Cursor / OpenClaw (agent skill) + manual use
- Includes: runnable author cases, the mandatory recipe, boldness tiers (L0–L3), full dependencies and an install guide

**Demo** (deform the 3D mannequin → one-click generate → result, Route ④):

<img src="references/demo_pose_studio.gif" width="100%" alt="Demo: 3D mannequin deformation → live generation → result" />

---

## Showcase

### This recipe's output: three tiers of the same seaside scene (L0 → L1 → L2)

| L0 · fully clothed, no LoRA (prompt only) | L1 · wet swimwear + LoRA@1.0 | L2 · very low angle + wet squat + LoRA@1.0 |
| --- | --- | --- |
| <img src="references/pose_examples/01_seaside.png" width="290" /> | <img src="references/pose_examples/01b_seaside_lora.png" width="290" /> | <img src="references/pose_examples/06_l2_squat_lowangle.png" width="290" /> |

Three images, same scene, escalating: L0 is prompt-only; L1 adds the LoRA plus explicit skin/water-droplet description; L2 adds the low camera angle and an open pose. **The LoRA carries texture, the prompt carries information density, the camera angle carries boldness.**

### NSFW results (⚠️ the images below contain nudity)

<details>
<summary><picture><img src="references/author_samples_cover_cursor.gif?v=3" width="100%" alt="Author originals (NSFW) · click the card to expand" /></picture><br/><b>👇 Click the card above to expand the author originals (nudity · 18+, click again to collapse)</b></summary>

**Author originals** (Civitai showcases — what this recipe targets):

| Author · shower (tawsLoRa) | Author · massage (tawsLoRa) | Author · selfie (TheseAlpacas) |
| --- | --- | --- |
| <img src="downloads/samples/taws_v13_shower_author.jpg" width="300" /> | <img src="downloads/samples/taws_v13_massage_author.jpg" width="300" /> | <img src="downloads/samples/thesealpacas_v2_selfie_author.jpg" width="300" /> |

</details>

The shower image can be reproduced with the command under "Quick start" (the reproduction was verified to match the author original in scene and composition — see `downloads/samples/phase5_meta.json` and the Quick start section below).

### Precise 3D mannequin poses (Route ④, 136-pose library)

Default character image: `references/src_standing.png`. A pose is a skeleton-rotation JSON (MakeHuman mesh, rendered with three.js), so the pose changes while identity is preserved. Pose library sources: four public HuggingFace repos (`Totemistyk/General_Poses`, `Totemistyk/Ballet_PoseStudio`, `MIUProject/VNCCS_PoseLibrary_Main`, `MIUProject/MySuperPoseRepo`) plus 55 hand-picked poses — **136 in total**.

### Online pose reference atlas (288 groups / 1,439 renders)

[POSE & CHARACTER Atlas](https://ai-pose-gallery.anhao.app/) indexes **288 multi-angle pose groups — 1,439 white-model reference renders** (up to 5 camera angles per group: front / diagonal / side / high / low, each with a matching depth map), plus 1,407 outfits and 1,499 CC0 portraits. This package ships the pose catalog and downloads renders on demand into `pose_library/gallery_poses/`:

```bash
python3 scripts/gallery_poses.py stats                            # 288 groups / 1,439 renders; local cache
python3 scripts/gallery_poses.py list --query 跪 --angle front      # search first
python3 scripts/gallery_poses.py fetch --group full_sexy_P001 --depth
python3 scripts/run_pose_transfer.py --char references/src_standing.png \
  --gallery-pose full_sexy_P001_front --out outputs/pose_transfer.png
```

- **Two libraries, different jobs:** `gallery_poses/` holds image references (look up a pose, compare angles, feed models that accept a pose reference); `local_user_poses/` holds VNCCS bone JSON (exact 3D poses for Routes ③④).
- The white-model references are **nude base bodies**. In Route ③ the pose lands, but the clothes tend to be stripped; `--gallery-pose` defaults to a prompt that explicitly keeps the outfit (verified: T-shirt + jeans kept), and naming the garments in `--prompt` handles stubborn cases. Pass your own `--prompt` for a nude result (tested 2026-12-02).
- Renders are **not vendored** (~0.5 MB each, ~740 MB for all 1,439); `fetch` downloads them on demand. Image copyright stays with the original author; personal, non-commercial reference only.

### 12-collection character references (PoseWear integration)

Beyond poses, the package syncs the catalogs of [PoseWear](https://posewear.pages.dev/) (MIT): portraits,
outfits, animation outfits, historical dress, expressions, hairstyles, scenes, lighting, props and
furniture — plus pose / depth — **5,703 entries / 8,820 image references**. PoseWear's pose/depth
set is the same one as the atlas above (identical originals, SHA-256 verified); the 10 other
collections are what is new here. Catalogs ship with the repo; images download on demand:

| Collection | Entries | Use |
| --- | ---: | --- |
| Portrait `portrait` | 1,499 | face / hair reference |
| Outfits `costume` / anime `anime` / historical `dynasty` | 1,407 / 1,760 / 57 | wardrobe and character design |
| Expressions `expression` / hair `hair` | 95 / 122 | emotion and colour variants |
| Scenes `scene` / lighting `light` | 64 / 50 | background and lighting |
| Props `prop` / furniture `furniture` | 32 / 41 | held objects and set dressing |
| Pose `pose` / depth `depth` | 288 / 288 | the same pose set as the atlas above |

```bash
python3 scripts/reference_library.py collections
python3 scripts/reference_library.py list --collection costume --query dress
python3 scripts/reference_library.py fetch --collection costume --id SPR-0001
python3 scripts/reference_library.py fetch --collection scene --id E001 --variant thumb
```

- Pose / depth reuse the `pose_library/gallery_poses/` cache; the other 10 collections cache under `reference_library/cache/` (git-ignored).
- `--variant original` (default) is the full render (≈0.1–2 MB each); `--variant thumb` downloads a 3–12 KB thumbnail for browsing.
- **Agent CLI (`qpose`):** `python3 qpose.py capabilities --json` lists the whole
  command surface; query/generation/card commands support `--json` (`serve`,
  `gallery sync`, `ref sync` print plain text) for direct use by any agent.
  `qpose serve` hosts the workbench state API, 3D workbench and picker.
- **3D workbench (optional):** open `http://localhost:8787/studio/pose3d/`; 55 VNCCS poses with orbit/zoom/search, a right-hand panel for the current character/outfit/scene/result, and one-click pose-reference capture. State is written to `studio/pose3d/state.json` and exposed at `GET /api/state`, so any agent or tool can read it.
- **Local picker (optional):** run `python3 qpose.py serve --port 8787` at the repo root and open `http://localhost:8787/reference_library/web/` — 12-library filters, angles, “use as character/outfit/scene” actions that write workbench state, copyable commands and a recipe tray, no build step.
- Licensing differs per collection: poses/outfits © ギア (non-commercial), portraits CC0, hair CharaDB, expressions WaveSpeed / ICT, scenes etc. CC0 — see `reference_library/README.md`.

---

## Quick start (follow the author's case)

Install first: see [install/setup.md](install/setup.md). Once installed, run the self-check (read-only, changes nothing):

```bash
python3 scripts/doctor.py
```

It checks ComfyUI connectivity, base models/LoRAs, VNCCS nodes, the pose library and the browser backend item by item, and prints fix instructions for anything missing. When everything is green, one command reproduces the author's shower image (~5 minutes):

```bash
python3 scripts/qwen_pose_test.py \
  --mode t2i --name author_case_shower \
  --prompt "$(cat prompts/taws_v13_shower.txt)" \
  --seed 80964 \
  --steps 50 --cfg 2.5 --sampler er_sde --scheduler beta \
  --width 1152 --height 1728 \
  --lora "qwen2_1-femaledVaginus-nsfw-v1_3-fine_L22-31.safetensors" \
  --lora-strength 1.0 \
  --out outputs/author_case/shower.png
```

Compare against `downloads/samples/taws_v13_shower_author.jpg`.
Full metadata (prompt / parameters / seed / complete workflow): `downloads/samples/phase5_meta.json`.

### Hardware requirements (reference)

The base kit is Qwen-Image 2.1 int8; model files total ~16GB (diffusion 6.8GB / text encoder 8.7GB / VAE 0.6GB), and each LoRA is ≤608MB.

- **Minimum**: NVIDIA 12GB VRAM + 32GB RAM — it runs, but ComfyUI offloads part of the models to system memory and generation is slower
- **Recommended**: 24GB VRAM (3090/4090 class) + 32–64GB RAM — models stay resident and it feels smooth
- **8GB VRAM**: use a GGUF quantized build (the community reports Q4 runs in 12–16GB VRAM; 8GB with offload is noticeably slower)
- Pure CPU is not recommended (a single image takes far too long)
- Reserve ~40GB of disk; no special CPU requirement (any modern x86_64/ARM will do); Linux is the least fuss; on Windows the base scripts (doctor / `--list-poses` / media-lock fallback) run natively (community contribution), while the full pipeline is still best on WSL2; macOS (Apple Silicon) has its own section below
- Route ④ additionally needs a desktop browser you can attach to (Playwright/CDP, see `install/setup.md`)

The showcase images and measurements in this repo come from a unified-memory machine (DGX Spark): 1024×1024, 40 steps, about 32 seconds per image, ~7–10GB peak delta.

### macOS (Apple Silicon)

- For M-series chips (M1 and up); Intel Macs are not recommended
- **Pick the model by unified memory**: ≥32GB, use this repo's original int8 kit directly (ComfyUI + MPS); 16–32GB, prefer a GGUF quantized build (with ComfyUI-GGUF; the community reports Q8 is faster and Q4 saves more memory)
- **Speed expectation: minutes per image** — community reports: M5 Pro 48GB runs int8 at ~144s per 1024px; M1 Max 64GB at ~7–10 minutes per image (cache-optimizing nodes such as Comfyui-Spectrum-Qwen2.1 can speed this up 2–3×). Compare against this repo's measured 32s per image on DGX Spark, for reference only
- Known issue: edit mode occasionally hits a VAE encoding error on MPS — work around it with ComfyUI's `--cpu-vae` (ComfyUI issue #16433, a fix is under discussion); when memory is tight, generate one image at a time and close other memory-hungry apps
- Route compatibility: the ①②③ scripts run directly on macOS (pure Python standard library, POSIX-compatible); ④ needs `playwright install chromium` (the macOS build), and the AppArmor note in `install/setup.md` does not apply
- ⚠️ The Mac figures above come from community reports. The maintainers have no Mac hardware and have not measured them; if you get it running on a Mac, or hit problems, please open an issue and we will keep this section updated

## The four routes

| Goal | Route | Command |
| --- | --- | --- |
| A new NSFW/sexy image from text | ① T2I + NSFW LoRA (mandatory) | `scripts/qwen_pose_test.py --mode t2i` |
| Change the pose of an existing character image (keep face/clothes) | ② Edit | `scripts/qwen_pose_test.py --mode edit` |
| Change pose from a 3D mannequin render (script, no browser) | ③ Scripted pose transfer (mannequin reference + VNCCS LoRA) | `scripts/run_pose_transfer.py --char <character.png> --pose-ref <mannequin_render.png> --out <result.png>` |
| An exact pose from the 3D library | ④ VNCCS PoseStudio | `scripts/run_vnccs_ui.py --pose <name> [--prompt "<scene>"]` |

Route ③'s mannequin reference can be saved automatically by a Route ④ run (the `doll_*.png` files in the output directory), or any 3D pose render.
Do not use a photo or illustration **of a person** as the pose reference — the model composites the reference person into the frame, or redraws that person entirely; use a textureless 3D mannequin render instead (Routes ③/④).
To find a pose reference (288 groups / 1,439 renders), use `scripts/gallery_poses.py` — see the atlas section above. For outfits / portraits / scenes / lighting, use `scripts/reference_library.py` (12 collections).

How to pick a pose (boldness tiers L0–L3, user-request → pose-family mapping): see §4 of `SKILL.md`, or list all 136 poses with
`scripts/run_vnccs_ui.py --list-poses`.

## Recipe highlights (summary)

- `er_sde` + `beta`, CFG 2.5, 50 steps, 1152×1728 portrait
- **The NSFW LoRA is always on** (default `femaledVaginus v1.3b` @ 1.0)
- Prompts must follow the author's structure: all 7 elements, 300–1500 characters, including the LoRA trigger words
- Weakening the recipe (no LoRA / short prompt / fewer steps) requires telling the user the cost first — never weaken it silently

Full rules and evidence: `SKILL.md`.

## Repository layout

```
├── SKILL.md            # the agent skill (complete rules)
├── CHANGELOG.md        # release history
├── install/setup.md    # install guide (models / LoRAs / nodes / pose library)
├── scripts/            # doctor.py self-check, generation & custom-pose scripts, browser fallback, media_lock.py, validate_package.py
├── workflows/          # qwen21_t2i.json / qwen21_edit.json / VNCCS_PoseStudio_QI2.1.json
├── prompts/            # the 3 author prompts + their parameters
├── references/         # showcase images (L0/L1/L2 seaside set) + default character image
├── downloads/samples/  # author originals + author metadata + original workflow JSON
├── pose_library/       # 55 hand-picked VNCCS poses + gallery_poses/ (1,439-entry atlas catalog, renders downloaded on demand)
└── reference_library/  # 12-collection catalogs (5,703 entries) + web/ local picker + on-demand image cache
```

## Notes

- Original code and docs in this repo (`scripts/`, `workflows/`, `prompts/`, `SKILL.md`, README, …) are licensed under the [Apache License 2.0](LICENSE)
- Third-party assets are not covered by Apache-2.0 and remain with their respective authors: the author originals in `downloads/samples/` (Civitai authors), the community poses and previews in `pose_library/local_user_poses/` (MIUProject / Totemistyk, of which the Ballet repo is MIT), the atlas catalog and on-demand renders in `pose_library/gallery_poses/` (pose images © ギア @giaaibusi, Chinese index by Anhao; personal, non-commercial reference only), the 12-collection catalogs and renders in `reference_library/` (catalogs from PoseWear, MIT; image licenses vary per collection — see `reference_library/README.md`), and the models and LoRAs (HF `Comfy-Org/Qwen-Image-2.1`, Civitai 2986844 / 2958918 / 2988215, RunningHubAI, MIUProject, …)
- The NSFW sample images are for demonstrating the recipe only; this is a public repository, so if that bothers you, star it first and read later

## Acknowledgements

The pose-control capability (Routes ③④) and the 136-pose library build on the open-source work of [AHEKOT](https://github.com/AHEKOT/ComfyUI_VNCCS_Utils) (VNCCS_Utils), [Totemistyk](https://huggingface.co/Totemistyk) and [MIUProject](https://huggingface.co/MIUProject). The online pose index comes from [POSE & CHARACTER Atlas](https://ai-pose-gallery.anhao.app/) (original renders by ギア [@giaaibusi](https://x.com/giaaibusi), Chinese index by [Anhao](https://x.com/anhao_ai)); the 12-collection catalogs come from [PoseWear](https://github.com/atuizz/posewear) (MIT). The base model and LoRAs come from Qwen / Comfy-Org, RunningHubAI, and tawsLoRa, TheseAlpacas and posture-v3 on Civitai. Thanks to all of them.
