# 12 库角色参考（PoseWear 集成）

本目录把 [PoseWear](https://posewear.pages.dev/)（MIT，`atuizz/posewear`）的 12 个素材库目录同步进本包，
用于「人像 + 服装 + 姿势 + 场景/光影/道具」的角色配方。**目录随仓库分发，图片按需下载**，不把
上游图片打包进 git。

| 集合 | 内容 | 条目 | 图片引用 |
| --- | --- | ---: | ---: |
| `pose` | 姿势（白模线稿） | 288 组 | 1,439 |
| `depth` | 深度姿势（与 pose 同组同机位） | 288 组 | 1,439 |
| `costume` | 服装 | 1,407 | 1,407 |
| `anime` | 动画服装 | 1,760 | 1,760 |
| `portrait` | CC0 虚构人像 | 1,499 | 1,499 |
| `dynasty` | 历代服饰 | 57 | 227 |
| `expression` | 表情 | 95 | 190 |
| `hair` | 发型 | 122 | 306 |
| `scene` | 场景 | 64 | 168 |
| `light` | 光影 | 50 | 108 |
| `prop` | 道具 | 32 | 114 |
| `furniture` | 家具 | 41 | 163 |

合计 **5,703 条目录 / 8,820 个图片引用**（pose 与 depth 共用同一组姿势）。

> **和 `pose_library/gallery_poses/` 的关系**：那里的 288 组 / 1,439 张姿势就是这里的 `pose` 集合
> （原图 SHA-256 一致）。本目录不重复存姿势图片，`pose` / `depth` 的下载仍走
> `pose_library/gallery_poses/` 的缓存；`scripts/reference_library.py` 只是多了统一检索入口。

## 本地选图台

```bash
cd qwen21-nsfw-pose   # 或你的仓库路径
python3 -m http.server 8787
```

打开 <http://localhost:8787/reference_library/web/>：12 库 tab、搜索/筛选、多视角预览、
复制 ID / fetch / 路线③命令、参考配方托盘。默认直接显示图片，可一键隐藏。零构建、无后端、不上传。

## 用法

```bash
# 12 个库与数量
python3 scripts/reference_library.py collections
python3 scripts/reference_library.py stats

# 检索：中文 / 英文 / 日文都能搜（姿势库目前是中文名）
python3 scripts/reference_library.py list --collection costume --query 连衣裙
python3 scripts/reference_library.py list --collection scene --query 客厅 --limit 5
python3 scripts/reference_library.py list --collection portrait --query short --limit 5

# 下载：默认原图；--variant thumb 只下缩略图（约 3–12 KB/张）
python3 scripts/reference_library.py fetch --collection costume --id SPR-0001
python3 scripts/reference_library.py fetch --collection scene --id E001 --variant thumb
python3 scripts/reference_library.py fetch --collection expression --id angry-024

# 姿势沿用原来的缓存（--depth 取深度图）
python3 scripts/reference_library.py fetch --collection pose --group full_sexy_P001 --depth

# 上游更新后刷新目录（pose 会调用 gallery_poses.py sync）
python3 scripts/reference_library.py sync
```

- `--id` / `--group` / `--query` / `--category` / `--line` / `--angle` 可组合；`--all` 才会选中整库。
- `--variant original` 是生成用原图（约 0.1–2 MB/张），`--variant thumb` 是浏览用缩略图。
- 图片缓存：`reference_library/cache/<collection>/`（git 忽略），manifest 在
  `reference_library/cache/manifest.json`；姿势缓存仍在 `pose_library/gallery_poses/`。
- `sync` 会从 `posewear.pages.dev` 的 app bundle 里发现当前带 hash 的 JSON，不硬编码版本号。

## 目录结构

```
reference_library/
├── README.md
├── catalog/            # 10 个库的目录（姿势目录仍在 pose_library/gallery_poses/）
│   ├── costume.json    # 1,407
│   ├── anime.json      # 1,760
│   ├── portrait.json   # 1,499
│   ├── dynasties.json  # 57
│   ├── expression.json # 95
│   ├── hair.json       # 122
│   ├── scene.json      # 64
│   ├── light.json      # 50
│   ├── prop.json       # 32
│   └── furniture.json  # 41
└── cache/              # 下载的图片（git 忽略）
```

## 来源与授权

代码、目录结构与界面文案来自 [PoseWear](https://github.com/atuizz/posewear)（MIT）。
**图片版权与代码许可独立**，本包只同步目录、按需下载，不打包图片：

| 集合 | 来源 / 授权 |
| --- | --- |
| 姿势、深度、服装、动画服装 | ギア [@giaaibusi](https://x.com/giaaibusi)；商用/转载需联系原作者。原站：[姿势](https://ai-pose-gallery.pages.dev/) · [深度](https://ai-pose-depth-gallery.pages.dev/) · [服装](https://ai-costume-gallery.pages.dev/) · [动画服装](https://ai-costume-anime-gallery.pages.dev/) |
| 人像 | @agi_aibusi 虚构 AI 人像（CC0）；原作者希望避免原样批量转载。[AI Portrait Gallery](https://ai-portrait-gallery.pages.dev/) |
| 发型、部分动画服装 | たき AI / [CharaDB](https://charadb-2fi.pages.dev/)（标签 CC0，图片走原站热链） |
| 表情 | WaveSpeed AI Emotion Gallery；头模 ICT-FaceKit（© USC ICT，MIT） |
| 历代服饰、场景、光影、道具、家具 | Shisei / wquguru（CC0 1.0） |

本包 Apache-2.0 **不覆盖**上述图片；请按各自授权使用，不要整库转售或二次分发。
