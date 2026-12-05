# 姿势 3D 查看器

零构建的 3D 姿势浏览器：左侧点姿势，右侧 3D 人偶实时摆出，可旋转 / 缩放 / 平移，
用来检查关节、机位和身体朝向，再决定用哪个姿势出图。

## 运行

在仓库根目录：

```bash
python3 -m http.server 8787
```

打开 <http://localhost:8787/studio/pose3d/>。

如果选图台已经在跑，直接点右上角的「3D 姿势查看器」即可。

## 功能

- 55 个本仓库自带的 VNCCS 姿势（`pose_library/local_user_poses/`）
- 浏览器本地解压 MakeHuman 网格 + 形变，不需要 ComfyUI 或后端
- 左键旋转、滚轮缩放、右键平移；切换姿势时保持当前视角
- 姿势列表带预览图，支持关键词搜索

## 技术说明

- 3D 引擎复用 VNCCS PoseStudio 的 `PoseViewerCore`（MIT，© 2025 MiuProject），
  位于 `pose_studio/core.js`
- MakeHuman 网格 / 形变 / 蒙皮资产为 CC0 1.0，位于 `pose_studio/assets/`
- 姿势 JSON 用 50 根骨骼的欧拉角描述，`viewer.setPose()` 直接应用
- 首次加载约 37 MB 网格资产，之后浏览器缓存

## 后续

这是工作台的第一块（P1）：下一版会加入 agent 对话侧栏和生成任务，
让用户选完姿势直接说"换这个姿势，白色连衣裙，海边黄昏"并看到出图进度。
