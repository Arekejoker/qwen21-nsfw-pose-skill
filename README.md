# qwen21-nsfw-pose

[![Package checks](https://github.com/Arekejoker/qwen21-nsfw-pose-skill/actions/workflows/validate.yml/badge.svg?branch=main)](https://github.com/Arekejoker/qwen21-nsfw-pose-skill/actions/workflows/validate.yml)

[English](README.en.md) | 中文

**Qwen-Image 2.1 本地 NSFW / 姿势出图完整配方** — 作者级提示词结构 + NSFW LoRA + 136 个 VNCCS 3D 骨骼姿势 + 288 组 / 1,439 张在线姿势参考 + 12 库角色参考（5,703 条目录）+ VNCCS 人偶精确姿势控制。

基于 ComfyUI + `qwen_image_2.1_int8_convrot` 底模（与 Civitai 作者同款底模），复刻并验证过 Civitai 作者样图（2026-10-12）。

- 适用：Claude Code / Codex / Cursor / OpenClaw（agent 技能）+ 人类手动使用
- 内容：可跟跑的作者案例、强制配方、姿势大胆度阶梯（L0–L3）、完整依赖与安装指南

**演示**（3D 人偶调姿势 → 一键生成 → 成品，Route ④）：

<img src="references/demo_pose_studio.gif" width="100%" alt="演示：3D 人偶变形 → 实时生成 → 成品" />

---

## 效果展示

### 本配方输出：同一海边场景的三级对照（L0 → L1 → L2）

| L0 · 全着装，无 LoRA（提示词即全部） | L1 · 湿身泳装 + LoRA@1.0 | L2 · 极低机位 + 湿身蹲姿 + LoRA@1.0 |
| --- | --- | --- |
| <img src="references/pose_examples/01_seaside.png" width="290" /> | <img src="references/pose_examples/01b_seaside_lora.png" width="290" /> | <img src="references/pose_examples/06_l2_squat_lowangle.png" width="290" /> |

三张图同场景递进：L0 只有提示词；L1 加 LoRA + 显式皮肤/水珠描写；L2 再加低机位与开合姿态。**LoRA 负责质感，提示词负责信息密度，机位负责大胆度。**

### NSFW 效果（⚠️ 以下图片包含裸露内容）

<details>
<summary><picture><img src="references/author_samples_cover_cursor.gif?v=3" width="100%" alt="作者原图（NSFW）· 点击卡片展开" /></picture><br/><b>👇 点击上方卡片展开作者原图（含裸露内容 · 18+，再点收起）</b></summary>

**作者原图**（Civitai showcase，本配方复刻的目标）：

| 作者 · 淋浴（tawsLoRa） | 作者 · 按摩（tawsLoRa） | 作者 · 自拍（TheseAlpacas） |
| --- | --- | --- |
| <img src="downloads/samples/taws_v13_shower_author.jpg" width="300" /> | <img src="downloads/samples/taws_v13_massage_author.jpg" width="300" /> | <img src="downloads/samples/thesealpacas_v2_selfie_author.jpg" width="300" /> |

</details>

用 §「快速开始」的命令可复刻淋浴那张（复刻输出已验证与作者原图同场景同构图，见 `downloads/samples/phase5_meta.json` 与本文快速开始一节）。

### 3D 人偶精确姿势（Route ④，136 姿势库）

默认人物图 `references/src_standing.png`；姿势 = 骨骼旋转 JSON（MakeHuman 网格 + three.js 渲染），
换姿势且保身份。姿势库来源：HuggingFace 4 个公开仓库（`Totemistyk/General_Poses`、
`Totemistyk/Ballet_PoseStudio`、`MIUProject/VNCCS_PoseLibrary_Main`、
`MIUProject/MySuperPoseRepo`）+ 55 个手工精选，共 **136 个**。

### 在线姿势参考图库（288 组 / 1,439 张）

[POSE & CHARACTER Atlas](https://ai-pose-gallery.anhao.app/) 收录 **288 组多角度人体姿势、共 1,439 张素体白模参考图**
（每组最多 5 个视角：正面 / 斜侧 / 侧面 / 俯视 / 仰视，另配同视角深度图），以及 1,407 套服装和 1,499 张 CC0 人像。
本包同步了它的姿势目录，可按名称 / 体系 / 分类 / 视角检索，并按需下载到 `pose_library/gallery_poses/`：

```bash
python3 scripts/gallery_poses.py stats                          # 288 组 / 1,439 张；本地已下载多少
python3 scripts/gallery_poses.py list --query 跪 --angle 正面      # 先搜姿势
python3 scripts/gallery_poses.py fetch --group full_sexy_P001 --depth
python3 scripts/run_pose_transfer.py --char references/src_standing.png \
  --gallery-pose full_sexy_P001_front --out outputs/pose_transfer.png
```

- **两套库的分工**：`gallery_poses/` 是图片参考（查姿势、多角度、给模型当参考）；`local_user_poses/` 是 VNCCS 骨骼 JSON（路线③④的精确 3D 姿势）。
- 白模参考图是**裸体素体**：直接走路线③时姿势能跟对、但衣服容易被带掉；`--gallery-pose` 的默认提示词已明确要求保留原有服装（实测 T 恤 + 牛仔裤保住），个别情况把衣物写进 `--prompt`；想要裸体效果就自己传 `--prompt`（实测 2026-12-02）。
- 图片**不随仓库分发**（每张约 0.5 MB，全量约 740 MB），`fetch` 时才下载；版权归原作者，仅限个人学习与非商业参考。

### 12 库角色参考（PoseWear 集成）

姿势之外，本包还同步了 [PoseWear](https://posewear.pages.dev/) 的 12 个素材库目录（MIT），
覆盖人像、服装、动画服装、历代服饰、表情、发型、场景、光影、道具、家具；加姿势 / 深度共
**5,703 条目录 / 8,820 个图片引用**。PoseWear 的姿势 / 深度与上面的图库是同一套（原图 SHA-256 一致），
这里新增的是其余 10 个库。目录随仓库分发，图片按需下载：

| 库 | 条目 | 典型用途 |
| --- | ---: | --- |
| 人像 `portrait` | 1,499 | 脸型 / 发型参考 |
| 服装 `costume` / 动画 `anime` / 历代 `dynasty` | 1,407 / 1,760 / 57 | 穿搭、角色造型 |
| 表情 `expression` / 发型 `hair` | 95 / 122 | 情绪、发色变体 |
| 场景 `scene` / 光影 `light` | 64 / 50 | 背景、布光 |
| 道具 `prop` / 家具 `furniture` | 32 / 41 | 手持物、陈设 |
| 姿势 `pose` / 深度 `depth` | 288 / 288 | 与上面的姿势图库同一套 |

```bash
python3 scripts/reference_library.py collections        # 12 个库
python3 scripts/reference_library.py list --collection costume --query 连衣裙
python3 scripts/reference_library.py fetch --collection costume --id SPR-0001
python3 scripts/reference_library.py fetch --collection scene --id E001 --variant thumb
```

- 姿势 / 深度仍复用 `pose_library/gallery_poses/` 的缓存；其余 10 个库缓存在 `reference_library/cache/`（git 忽略）。
- 默认下原图（生成用，约 0.1–2 MB/张）；`--variant thumb` 只下缩略图（约 3–12 KB/张）。
- **本地选图台（可选）**：在仓库根目录 `python3 qpose.py serve --port 8787`，打开 `http://localhost:8787/reference_library/web/`；12 库筛选、多视角、「用作角色/服装/场景」写入工作台、复制命令和配方托盘，零构建。
- **3D 姿势工作台（可选）**：`http://localhost:8787/studio/pose3d/`；55 个 VNCCS 姿势可 3D 旋转、缩放、搜索；右侧面板显示当前角色/服装/场景/结果，可一键生成姿势参考图。状态写入 `studio/pose3d/state.json`，任何 agent 或工具都能读取（`GET /api/state`）。
- **统一 CLI（`qpose`）**：`python3 qpose.py capabilities --json` 列出全部命令；查询/生成/card 命令支持 `--json`（`serve`、`gallery sync`、`ref sync` 为纯文本）；`qpose serve` 同时提供工作台状态 API、3D 工作台和选图台；`qpose card` 生成可内联到 agent 侧栏的 2D 姿势选择卡片。
- 授权按库区分：姿势 / 服装 © ギア（非商业），人像 CC0，发型 CharaDB，表情 WaveSpeed / ICT，场景等 CC0；详见 `reference_library/README.md`。

---

## 快速开始（作者案例跟跑）

前置安装见 [install/setup.md](install/setup.md)。装好后先跑一次自检（只读，不改动任何东西）：

```bash
python3 scripts/doctor.py
```

它逐项检查 ComfyUI 连通性、底模/LoRA、VNCCS 节点、姿势库、浏览器后端，并给出缺失项的修复指引。
全绿后一条命令复刻作者淋浴样图（~5 分钟）：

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

对比对象：`downloads/samples/taws_v13_shower_author.jpg`。
完整元数据（提示词/参数/seed/完整工作流）：`downloads/samples/phase5_meta.json`。

### 硬件要求（参考）

底模为 Qwen-Image 2.1 int8 套件，模型文件合计约 16GB（diffusion 6.8GB / text encoder 8.7GB / VAE 0.6GB），LoRA 各自 ≤608MB。

- **最低**：NVIDIA 12GB 显存 + 32GB 内存——能跑，ComfyUI 会自动把部分模型卸载到内存，出图慢一些
- **推荐**：24GB 显存（3090/4090 级）+ 32–64GB 内存——模型基本常驻，体验最顺
- **8GB 显存**：建议用 GGUF 量化版（社区实测 12–16GB 显存可跑 Q4；8GB 靠 offload 会明显更慢）
- 纯 CPU 不推荐（单张图耗时过长）
- 硬盘预留 ~40GB；CPU 无特殊要求（现代 x86_64/ARM 均可）；Linux 最省事；Windows 可原生运行基础脚本（doctor / `--list-poses` / 媒体锁回退，社区贡献），完整流程仍建议 WSL2；Mac（Apple Silicon）见下方单独小节
- 路线④额外需要一个可连接的桌面浏览器（Playwright/CDP，见 `install/setup.md`）

本仓库案例图与实测数据来自统一内存设备（DGX Spark）：1024×1024、40 步约 32 秒/张，峰值增量约 7–10GB。

### macOS（Apple Silicon）

- 适用 M 系芯片（M1 及以上）；Intel Mac 不建议
- **模型选择看统一内存**：≥32GB 直接用本仓库原版 int8 套件（ComfyUI + MPS）；16–32GB 建议改用 GGUF 量化版（搭配 ComfyUI-GGUF；社区实测 Q8 更快、Q4 更省内存）
- **速度预期：分钟级/张**——社区报告：M5 Pro 48GB 跑 int8 约 144 秒/1024；M1 Max 64GB 约 7–10 分钟/张（加缓存优化节点如 Comfyui-Spectrum-Qwen2.1 可提速 2–3 倍）。对比本仓库 DGX Spark 实测 32 秒/张，仅供参考
- 已知坑：编辑模式在 MPS 上偶发 VAE 编码异常，可用 ComfyUI 的 `--cpu-vae` 绕过（ComfyUI issue #16433，已有修复讨论）；内存紧张时建议单张生成、关闭其他大内存应用
- 路线兼容：①②③ 脚本在 macOS 可直接运行（纯 Python 标准库、POSIX 兼容）；④ 需 `playwright install chromium`（macOS 版），`install/setup.md` 中的 AppArmor 提示不适用
- ⚠️ 以上 Mac 数据来自社区报告，维护者没有 Mac 硬件、未经实测；如果你在 Mac 上跑通或遇到问题，欢迎开 issue 反馈，我们会持续更新本说明

## 四条路线

| 需求 | 路线 | 命令 |
| --- | --- | --- |
| 新 NSFW/性感图（文字出图） | ① T2I + NSFW LoRA（必开） | `scripts/qwen_pose_test.py --mode t2i` |
| 已有角色图换姿势（保脸/保服装） | ② Edit | `scripts/qwen_pose_test.py --mode edit` |
| 已有 3D 人偶姿势渲染图，脚本换姿势（不开浏览器） | ③ 脚本姿势迁移（人偶参考 + VNCCS LoRA） | `scripts/run_pose_transfer.py --char <角色图> --pose-ref <人偶渲染图> --out <出图.png>` |
| 指定 3D 姿势库里的精确姿势 | ④ VNCCS PoseStudio | `scripts/run_vnccs_ui.py --pose <name> [--prompt "<场景>"]` |

路线③的人偶参考图可由路线④的运行自动保存（输出目录里的 `doll_*.png`），或任何 3D 姿态渲染图。
不要用带人物形象的照片/插画当姿势参考——模型会把参考人物拼进画面，或直接重画参考人物；请使用无身份特征的 3D 人偶渲染图（路线③/④）。
找姿势参考图（288 组 / 1,439 张白模 + 深度图）用 `scripts/gallery_poses.py`；它们是素体线稿，走路线③时注意保留服装，见上节「在线姿势参考图库」。配服装 / 人像 / 场景 / 光影用 `scripts/reference_library.py`（12 库），见「12 库角色参考」。

姿势怎么选（大胆度阶梯 L0–L3、用户要求→姿势族映射表）：见 `SKILL.md` §4，或
`scripts/run_vnccs_ui.py --list-poses` 列出全部 136 个姿势。

## 配方要点（摘要）

- `er_sde` + `beta`，CFG 2.5，50 步，1152×1728 竖版
- **NSFW LoRA 永远开**（默认 `femaledVaginus v1.3b` @ 1.0）
- 提示词必须按作者结构写满 7 要素、300–1500 字符、含 LoRA 触发词
- 弱化配方（无 LoRA/短提示词/减步数）前必须告知用户代价，不许默默减弱

完整规则与证据：`SKILL.md`。

## 目录结构

```
├── SKILL.md            # agent 技能（完整规则）
├── CHANGELOG.md        # 版本变更记录
├── install/setup.md    # 安装指南（模型/LoRA/节点/姿势库）
├── scripts/            # doctor.py 自检、出图/自定义姿势脚本、浏览器 fallback、media_lock.py、validate_package.py
├── workflows/          # qwen21_t2i.json / qwen21_edit.json / VNCCS_PoseStudio_QI2.1.json
├── prompts/            # 3 篇作者原提示词 + 参数
├── references/         # 效果展示图（L0/L1/L2 海边对照）+ 默认人物图
├── downloads/samples/  # 作者原图 + 作者元数据 + 原始工作流 JSON
├── pose_library/       # 55 个手工精选 VNCCS 姿势 + gallery_poses/（1,439 条在线姿势目录，按需下载参考图）
├── qpose.py            # agent 优先的统一 CLI（--json 契约，封装 scripts/）
├── bin/qpose           # CLI 包装器（无需 python3 前缀）
├── reference_library/  # 12 库角色参考目录（PoseWear 集成，5,703 条；含 web/ 本地选图台；图片按需下载）
└── studio/             # 本地工作台：pose3d/ 3D 姿势查看器（55 个 VNCCS 姿势）
```

## 说明

- 本仓库原创代码与文档（`scripts/`、`workflows/`、`prompts/`、`SKILL.md`、README 等）采用 [Apache License 2.0](LICENSE)
- 第三方素材不在 Apache-2.0 覆盖范围内，权利归各自原作者：`downloads/samples/` 作者原图（Civitai 作者）、`pose_library/local_user_poses/` 社区姿势与预览（MIUProject / Totemistyk，其中 Ballet 仓库为 MIT）、`pose_library/gallery_poses/` 的图库元数据与按需下载图片（姿势图 © ギア @giaaibusi，中文整理 Anhao，仅限个人非商业参考）、`reference_library/` 的 12 库目录与按需下载图片（目录来自 PoseWear MIT；图片授权按库区分，见 `reference_library/README.md`）、模型与 LoRA（HF `Comfy-Org/Qwen-Image-2.1`、Civitai 2986844 / 2958918 / 2988215、RunningHubAI、MIUProject 等）
- NSFW 示例图仅供配方演示；仓库为公开仓库，介意图片的先收藏后阅读

## 致谢

本仓库的姿势控制能力（路线③④）与 136 姿势库基于 [AHEKOT](https://github.com/AHEKOT/ComfyUI_VNCCS_Utils)（VNCCS_Utils）、[Totemistyk](https://huggingface.co/Totemistyk)、[MIUProject](https://huggingface.co/MIUProject) 的开源工作；在线姿势目录来自 [POSE & CHARACTER Atlas](https://ai-pose-gallery.anhao.app/)（原图 ギア [@giaaibusi](https://x.com/giaaibusi)，中文整理 [Anhao](https://x.com/anhao_ai)）；12 库目录来自 [PoseWear](https://github.com/atuizz/posewear)（MIT）；底模与 LoRA 来自 Qwen / Comfy-Org、RunningHubAI 及 Civitai 的 tawsLoRa、TheseAlpacas、posture-v3。感谢所有作者。
