# 本地选图台（12 库）

一个零构建的单页选图器，直接读取仓库里的 12 库目录，用来：
挑参考图 → 看多视角/提示词 → 复制 ID、下载命令、路线③姿势命令 → 拼一个参考配方。

它不下载原图、不上传任何内容、不调用模型；缩略图直接从上游热链加载。

## 启动

```bash
cd qwen21-nsfw-pose   # 或你的仓库路径
python3 -m http.server 8787
```

浏览器打开：<http://localhost:8787/reference_library/web/>

> 必须用 HTTP 打开（页面用 `fetch` 读 catalog JSON），直接双击 `index.html` 会被浏览器的 `file://` 限制拦住。

## 功能

- 12 个 tab：姿势 / 深度 / 服装 / 动画服装 / 人像 / 历代服饰 / 表情 / 发型 / 场景 / 光影 / 道具 / 家具
- 搜索（中/英/日，姿势库为中文）+ 分类 / 系列 / 视角筛选
- 缩略图网格按需加载，默认直接显示；右上角可一键隐藏（投屏/演示时有用）
- 详情：多视角、`zh/en/ja` 描述、完整 ID
- 一键复制：
  - `fetch` 命令（姿势走 `gallery_poses.py`，其余走 `reference_library.py`）
  - 姿势的路线③ `--gallery-pose` 命令
  - 提示词
- 「加入配方」：最多 8 项，生成一段参考描述 + 批量下载命令；配方存在浏览器 localStorage

## 数据来源

- 姿势 / 深度：`pose_library/gallery_poses/catalog.json`
- 其余 10 库：`reference_library/catalog/*.json`
- 缩略图：`ai-pose-gallery.anhao.app` / `pwimg.0vo.pro` / `charadb-2fi.pages.dev`

图片版权归原作者，仅限个人学习与非商业参考；详见仓库根 README 与 `reference_library/README.md`。
