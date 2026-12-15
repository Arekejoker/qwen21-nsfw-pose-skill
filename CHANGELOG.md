# Changelog

Notable changes to this package. Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versions are git tags. The package ships as a skill, not a library, so versions mark
documented, reproducible states of the scripts + docs rather than an API contract.

## [1.4.0] — 2026-12-15

### Added

- **Workbench state** — `qpose serve` exposes `GET/POST /api/state` and
  `POST /api/pose-image`, backed by `studio/pose3d/state.json` (git-ignored).
  Any agent or tool can read/write the file or use the HTTP API; the state
  covers `pose`, `poseImage`, `character`, `outfit`, `scene`, `seed`, `prompt`
  and `result`. The remote side-panel hint via `QPOSE_VIEWER_BASE` remains.
- **3D workbench inspector** — `studio/pose3d/` adds a right-hand selection
  panel (pose reference capture, character/outfit/scene slots, seed, result),
  polls the state, auto-switches poses chosen from the card or picker, and
  adds mobile touch hints. The 768×1024 pose capture uses the existing
  `PoseViewerCore.capture` and saves under `outputs/workbench/`.
- **Reference picker actions** — pose / portrait / costume / scene entries can
  be used directly as pose / character / outfit / scene from the modal; they
  write the workbench state. Existing copy commands and recipe tray stay.
- **Card state sync** — `qpose card` selection POSTs to `/api/state` when
  `qpose serve` is reachable; failures fall back to the 3D link without
  blocking it. The card does not sync on mount, so it won't overwrite the
  current workbench pose.
- **Agent workbench contract** — `SKILL.md` documents reading the state for
  “用这个生成 / 换这身衣服”: poseImage or gallery pose, character fetch,
  outfit/scene prompts, seed, result write-back. `capabilities` lists the
  workbench endpoints.

### Fixed

- Reference picker footer now matches the actual default-direct-display
  behavior; removed the stale “18+ 内容默认模糊” copy.

### Changed

- `qpose version` / `qpose --version` report `1.4.0`.

## [1.3.4] — 2026-12-15

### Removed

- `qpose serve --json` — a long-running static server does not need a JSON
  envelope; it prints its plain URLs again.
- `qpose gallery sync --json` / `qpose ref sync --json` — the structured
  summaries and nested stdout capture cost more than they were worth; sync
  stays a maintenance command with plain output.
- The blanket “every command supports `--json`” claim; the contract now
  explicitly excludes `serve`, `gallery sync`, and `ref sync`.

### Changed

- `qpose version` / `qpose --version` report `1.3.4`.

## [1.3.3] — 2026-12-15

### Added

- **`qpose generate t2i|edit --refine`** — the CLI now exposes the optional
  hires pass (`--refine-scale`, `--refine-denoise`, `--refine-steps`) instead
  of requiring a direct `qwen_pose_test.py` call.
- **`QPOSE_VIEWER_BASE`** — default base for `qpose card`; remote side panels
  can set it instead of passing `--viewer-base`. `card --json` warns when the
  base is local.
- **`--json` for the remaining commands** — `pose view` returns `{url, server}`,
  `serve` prints its startup envelope, and `gallery sync` / `ref sync` return
  structured summaries.

### Fixed

- `pose list`, `gallery list`, `ref list` now reject negative `--limit`
  instead of silently dropping items; the underlying scripts use the same
  validator.
- `qpose card` renders placeholders in one pass, so pose names containing
  `__DATA__` / `__VIEWER__` / `__COUNT__` cannot corrupt the HTML.
- `qwen_pose_test.py` / `run_pose_transfer.py` now catch upload failures and
  print a clean error instead of a traceback.

### Changed

- `scripts/validate_package.py` parses `SKILL.md` frontmatter (name and
  non-empty description) and CI installs PyYAML for the check.
- `qpose version` / `qpose --version` report `1.3.3`.

## [1.3.2] — 2026-12-08

### Fixed

- **SKILL.md frontmatter** — the unquoted `description` contained `Triggers: `,
  which YAML reads as a mapping separator, so `skills add` reported
  “No valid skills found”. It is now a folded block scalar with the same text
  (#18, thanks @yanickxia).
- **CLI docs** — the JSON contract now explicitly applies to every `qpose`
  command; the `scripts/*.py` entry points keep their own interfaces (#19).

### Changed

- `qpose version` / `qpose --version` report `1.3.2`.

## [1.3.1] — 2026-12-05

### Changed

- `qpose version` / `qpose --version` / `capabilities` now report the package
  version (`1.3.1`) instead of a separate CLI version starting at `0.1.0`.
  `scripts/validate_package.py` checks that `qpose.VERSION` matches the top
  CHANGELOG entry, so the two cannot drift again.

## [1.3.0] — 2026-12-05

Since 1.2.0: an agent-first CLI, a 3D pose viewer, a self-contained side-panel card,
a local reference picker, and an optional hires refine pass. No breaking changes.

### Added

- **`qpose` CLI** — one agent-first entry point (`qpose.py`, `bin/qpose`).
  Every command supports `--json` and a stable envelope; `capabilities`
  describes the full command surface, `doctor` self-checks the environment, and
  `pose` / `gallery` / `ref` / `generate` wrap the existing scripts. Also adds
  `--json` to `gallery stats` and `ref collections|stats`, and makes the 3D
  viewer accept `?pose=<id>` deep links.
- **`qpose card`** — generates a single self-contained HTML card (2D pose
  thumbnails, search, select, 3D deep link) for agent side panels such as T3
  Code's inline HTML renderer. All 55 previews are embedded as `data:` URLs, so
  the file works from any host, including a remote side panel.
- **3D pose viewer** — `studio/pose3d/` renders the 55 bundled VNCCS poses with a
  MakeHuman mannequin (three.js, MIT/CC0 assets): orbit, zoom, pan, pose search,
  and a pose list with previews. Zero build, no backend; linked from the picker.
- **Local reference-library web picker** — `reference_library/web/` is a zero-build
  static picker over the 12 catalogs: filters/search, angle previews, copyable fetch
  and route-③ commands, a recipe tray. Images show directly by default with an
optional hide toggle. Run it with
  `python3 -m http.server 8787` and open `/reference_library/web/`.
- **`qwen_pose_test.py --refine`** — optional hires pass: 2× lanczos upscale of the
  decoded image, re-encode, then a low-denoise `KSampler` at the larger size
  (`--refine-scale` 2.0, `--refine-denoise` 0.35, `--refine-steps` 25). Off by
  default; the main seed is reused for reproducibility.

### Fixed

- `qpose card` keyboard selection no longer rebuilds the grid, so focus stays on
  the clicked thumbnail; negative `--limit` is rejected instead of being treated
  as a Python slice index.

## [1.2.0] — 2026-12-05

Since 1.1.0: an online pose atlas, a 12-collection character reference library, one-command
gallery poses in route ③, and a selectable VNCCS LoRA. No breaking changes.

### Added

- **Online pose reference atlas** — `pose_library/gallery_poses/catalog.json` syncs the
  288 pose groups / 1,439 white-model renders (up to 5 camera angles, plus matching depth maps)
  from [POSE & CHARACTER Atlas](https://ai-pose-gallery.anhao.app/). `scripts/gallery_poses.py`
  searches it offline and downloads renders on demand (`stats` / `list` / `fetch` / `sync`);
  images stay out of git, keeping the package small.
- **12-collection character reference library** — `reference_library/catalog/` syncs
  PoseWear's 10 non-pose catalogs (1,407 outfits, 1,760 anime outfits, 1,499 portraits,
  57 historical outfits, 95 expressions, 122 hairstyles, 64 scenes, 50 lighting setups,
  32 props, 41 furniture pieces). `scripts/reference_library.py` searches all 12
  collections (pose/depth included) and downloads originals or thumbnails on demand:
  5,703 catalog entries / 8,820 image references, images stay out of git.
- **`run_pose_transfer.py --gallery-pose <id>`** — resolve a pose id from the atlas,
  download the render if needed, and use it as the route ③ pose reference in one command.
- Docs: README / README.en / SKILL / setup now cover the atlas, the two-library split
  (image references vs VNCCS bone JSON), the 12-collection reference library, counts and
  licensing (pose images © ギア, index by Anhao; catalogs from PoseWear, MIT).
- `VNCCS_LORA` environment variable: choose the VNCCS PoseStudio LoRA file for routes ③ and ④
  (`run_pose_transfer.py`, `run_vnccs_ui.py`) and for the `doctor.py` LoRA check. The default is
  still `VNCCS_QI2_PoseStudioV1.1.safetensors`. Route ③'s `--lora` flag still takes precedence.

## [1.1.0] — 2026-10-20

Since 1.0.0: a new browser-free route, a self-check script, macOS and Windows support, and a
rewritten README showcase. Routes are now ①②③④ with no gaps.

### Added

- **Route ③ — scripted pose transfer** (`scripts/run_pose_transfer.py`): change a character's pose
  from a textureless 3D mannequin render, no browser involved. Dual-image edit + VNCCS PoseStudio
  LoRA @1.0. Route ④ saves suitable mannequin renders (`doll_*.png`) automatically.
- **`scripts/doctor.py`** — read-only environment self-check: ComfyUI connectivity, base models,
  LoRAs, VNCCS nodes, pose library and browser backend, each with fix instructions.
- **`scripts/make_custom_pose.py`** — build custom poses from poses already in the library (#4).
- **English README** (`README.en.md`), with a language switcher on both READMEs.
- **macOS (Apple Silicon) support**: documented guidance, plus a `macos-latest` CI job that runs
  the offline package checks on Apple's runner.
- **Windows compatibility** for `doctor.py` output, the media lock and the pose index (#9).
- Hardware requirements section (issue #5) and an acknowledgements section.

### Changed

- Licensed original code and docs under **Apache-2.0** (third-party assets keep their own terms).
- README showcase rewritten: full-width animated cover card for the NSFW author originals,
  click-to-expand instead of inline, plus a Route ④ demo GIF at the top.
- Setup guide corrected for the edit LoRA, VNCCS and the pose library (#2).
- `--list-poses` hint, usage text and setup wording polished; dead code dropped.
- Photo/illustration pose references are now called out explicitly as unsupported (the model
  composites or redraws the reference person) — use a 3D mannequin render instead.

### Fixed

- Result naming for full pose keys (#1).
- Five pose previews replaced; `validate_package.py` now fails on empty preview files.
- Placeholder pose renamed.
- `validate_package.py` also validates `README.en.md` images.

## [1.0.0] — 2026-10-13

Initial stable release: Routes ① T2I and ② Edit, the author recipe and prompt structure,
boldness tiers L0–L3, the 136-pose VNCCS library, install guide and the author-case reproduction.

[1.2.0]: https://github.com/Arekejoker/qwen21-nsfw-pose-skill/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/Arekejoker/qwen21-nsfw-pose-skill/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/Arekejoker/qwen21-nsfw-pose-skill/releases/tag/v1.0.0
