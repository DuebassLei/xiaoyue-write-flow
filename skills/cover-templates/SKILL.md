---
name: xiaoyue-cover-templates
description: 公众号首图（2.35:1，1080×460）的代码封面模板。当前内置 editorial-blue（蓝图编辑体）模板：用 Playwright 把 cover.html 按参数渲染成 PNG（默认 2x → 2160×920）。当用户说要改封面模板、换封面版式，或要直接调用 render.py 出封面时使用；日常出封面优先走 `python scripts/make_cover.py --dir <workspace>`。
---

# 封面模板（代码封面 · 2.35:1）

`skills/cover-templates/<模板名>/` 是一个封面模板目录：`cover.html` 是版式，`render.py` 是命令行渲染入口。
当前内置 1 套：`editorial-blue`（蓝图编辑体：白纸底、克莱因蓝 + 黑色细线、大留白）。

## 使用

日常不用直接调：`python scripts/make_cover.py --dir <workspace>` 默认走 editorial-blue，模板渲染失败会打印原因并回退纯色版。

直接渲染：

```bash
python skills/cover-templates/editorial-blue/render.py \
  --blue "文章主标题前半" --black "文章主标题后半" \
  --sub "关键词一 · 关键词二 · 关键词三" --art docs \
  --out samples/01.png
```

参数：

| 参数 | 说明 |
| --- | --- |
| `--blue` / `--black` | 两行主标题（蓝 / 黑） |
| `--sub` | 副信息（用 `·` 分隔） |
| `--art` | 右侧线稿插画：`docs` / `portrait` / `map` |
| `--kicker` | 底部英文眉标（默认隐藏） |
| `--badge` | 右上角角标（默认隐藏；传 `none` 也隐藏） |
| `--wm` | 右下角极淡水印（默认隐藏；传 `""` 也隐藏） |
| `--brand` | 顶部品牌名（默认不显示） |
| `--out` | 输出 PNG 路径（默认相对本目录 `samples/cover.png`） |
| `--scale` | 像素密度，默认 2（1080×460 视口 → 2160×920） |

依赖：可选依赖 Playwright（`pip install -r requirements-optional.txt` 后 `python -m playwright install chromium`）；本机已有 Chrome / Chromium / Edge 时自动使用。没装 Playwright 时由调用方打印原因并回退纯色版，不会静默降级。

## 约定

- 模板不调用生图模型，纯 HTML/CSS + 本机字体渲染。
- 通用文案默认隐藏：`brand` / `kicker` / `badge` / `wm` 都要显式传入才显示。
- 画布固定 1080×460（公众号首图 2.35:1），文案全部由参数传入，不写死在 HTML 里。
- 渲染失败不回退到模板内的假数据：由 `scripts/lib/cover.py` 打印原因，再回退纯色版。

## 新增模板

1. 在 `skills/cover-templates/<模板名>/` 放 `cover.html` 和 `render.py`（argparse 接参数 + Playwright 截图，参考 editorial-blue）。
2. 在 `scripts/lib/cover.py` 里指向新模板目录（`TEMPLATE_DIR`），或直接调用该目录的 `render.py`。
3. 输出尺寸保持 1080×460；模板参数保持与 editorial-blue 同名，调用方才能无缝切换。
