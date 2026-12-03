# 在线姿势参考库（POSE & CHARACTER Atlas）

本目录把 [POSE & CHARACTER Atlas](https://ai-pose-gallery.anhao.app/) 的姿势目录同步进本包，作为
**姿势参考图库**使用；它和 `local_user_poses/` 的 VNCCS 骨骼 JSON 是两套东西：

| | 本目录 `gallery_poses/` | `local_user_poses/` |
| --- | --- | --- |
| 内容 | 1,439 张白模姿势参考图（288 组多角度）+ 可选深度图 | 55 个 VNCCS 骨骼旋转 JSON + 预览 |
| 用途 | 查姿势、看多角度、给接受参考图的模型当姿势/构图参考 | 路线③④的精确 3D 人偶姿势 |
| 进入 ComfyUI | 否（按需下载到本地缓存） | 是（安装时拷入 `PoseLibrary/local_user_poses/`） |
| 体积 | 每张约 0.5 MB；全部约 740 MB，按需下载 | 约 2 MB |

**目录内容**

- `catalog.json` — 上游 `data/pose-zh.json` 的同步副本：1,439 条，含体系、分类、姿势编号、姿势名称、视角、图片相对路径。
- `images/` — 下载的白模原图（`.png`，不提交到 git）。
- `depth/` — 下载的深度图（`.webp`，不提交到 git）。
- `manifest.json` — 已下载条目的记录（来源、URL、本地路径，不提交到 git）。

## 用法

```bash
# 统计：288 组 / 1,439 张 / 各体系与视角数量 / 本地已下载多少
python3 scripts/gallery_poses.py stats

# 搜索：按体系、分类、视角、关键词
python3 scripts/gallery_poses.py list --family 全身单人・性感系 --angle 正面 --limit 12
python3 scripts/gallery_poses.py list --query 跪 --json

# 下载单张 / 一整组（5 个视角）/ 某个体系的正面图
python3 scripts/gallery_poses.py fetch --id full_sexy_P001_front
python3 scripts/gallery_poses.py fetch --group full_sexy_P001 --depth
python3 scripts/gallery_poses.py fetch --family 全身单人・标准系 --angle 正面 --limit 20

# 重新同步目录（上游图库更新后）
python3 scripts/gallery_poses.py sync
```

`--angle` 接受中文视角或缩写：`front`=正面、`diag`=斜侧、`side`=侧面、`high`=俯视、`low`=仰视。
`--dest` 可改缓存目录，`--base-url` 可换镜像站，`--dry-run` 只估算不下载。

## 和路线③的关系（2026-12-02 实测）

把 `full_sexy_P001_front`（白模线稿）作为 `run_pose_transfer.py --pose-ref`，姿势能跟对，
但**人物衣服会被参考图里的裸体素体带掉**（同一条命令换成 VNCCS 人偶渲染则保服装）。
`--gallery-pose` 的默认提示词已明确要求“保留原有整套服装、不脱任何衣物”，实测 T 恤 + 牛仔裤
可以保住；复杂/宽松服装把具体衣物写进 `--prompt` 更稳。所以：

- 要**保服装**的换姿势：仍用路线③的 VNCCS `doll_*.png` / 路线④；
- 想要**裸体/素体姿态**或只借姿势构图：可以用这里的白模图；
- 图库的深度图适合接 ControlNet Depth 一类的工作流（本包默认工作流不含 ControlNet）。

## 其他 10 个参考库

同一套姿势之外，PoseWear 的服装 / 人像 / 场景 / 光影 / 道具 / 家具等 10 个库已经接入
`reference_library/`，用 `python3 scripts/reference_library.py collections` 查看，用法见
`reference_library/README.md`。姿势与深度仍复用本目录的缓存。

## 来源与授权

- 图库：<https://ai-pose-gallery.anhao.app/> · 源码/数据：<https://github.com/anhao/ai-pose-gallery-zh>
- 原始姿势图作者：ギア（[@giaaibusi](https://x.com/giaaibusi)，<https://ai-pose-gallery.pages.dev/>）；中文整理：Anhao（[@anhao_ai](https://x.com/anhao_ai)）
- 图片版权归原作者，**仅限个人学习与非商业创作参考**，不得打包倒卖；本包 Apache-2.0 不覆盖这些图片。
- `catalog.json` 是上游元数据的同步副本，版权与授权同上；`sync` 只更新目录，不下载图片。
