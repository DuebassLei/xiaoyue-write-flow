# Spec · xiaoyue-write-flow 介绍落地页

## 项目是什么

`xiaoyue-write-flow`（小钥写作工作流）是一个面向自媒体图文创作者的写作与排版流水线技能：把「灵感 → 成稿 → 排版 → 预览 → 发布」串成一条可安装、可扩展、可被其他智能体复用的链路。

## 受众与场景

- 两类人同时看：① 开发者 / 智能体用户 —— 关心可约束、可扩展、怎么装；② 内容创作者 —— 关心成品长什么样、能省哪几步。
- 场景：GitHub 仓库首页点进来、或别人分享的 Pages 链接，30 秒内判断「这东西是不是我要的」。

## 核心信息（只用事实，不编造）

1. 一句话定位：一条流水线把灵感变成可直接粘贴的公众号图文。
2. 四步流程（真实命令）：`new_article.py` → 写 article.md → `build.py` → `validate.py` / `publish.py`。
3. 11 套排版主题（olive-green / ink-minimal / warm-paper / handbook / standard / magazine / minimal / geek / neo / zen / bento），主题是 JSON 数据，加一个文件就多一套。
4. 3 套写作风格包（xiaoyue / wechat-info / xhs-note），风格随文章归档，`validate.py` 按风格质检。
5. 风格可蒸馏：子技能 `skills/style-distiller/`，产出 style.json + 量化基线 + 原文样本 + AI 味防火墙。
6. 预览即成品：实时切主题、明暗、设备宽度，一键复制富文本。
7. 公众号一键推草稿箱；小红书通道支持文本草稿与 1080×1440 图文卡片（5 套主题），发布预留。
8. 安装：`pip install -r requirements.txt`，Python 3.9+；MIT。
9. 落地页本身用 GitHub Actions 部署到 Pages。

## 情感基调

正式、克制、工程感。不做营销腔，不喊口号，不要 emoji。

## 输出格式与尺寸（三版统一，否则没法横比）

- 单文件 HTML，桌面 1440 宽为基准，响应式到 375。
- 页面结构固定为 6 屏：首屏 / 流水线四步 / 主题与风格（产品实物）/ 成品与复制 / 安装与部署 / 页脚。
- 正文 ≥14px（移动端 16px），标签 ≥12px，正文对比度 ≥4.5:1。
- 无外网依赖：字体走系统栈，图标用内联 SVG 或纯 CSS，图片只用 `../shots/` 下的真实截图。

## 素材（三版共用）

真实产品截图，均已从实际构建产物截出：

| 文件 | 内容 |
|---|---|
| `../shots/preview-bento.png` | 交互预览页·卡片主题（bento） |
| `../shots/preview-ink-minimal.png` | 交互预览页·墨白极简 |
| `../shots/preview-olive-green.png` | 交互预览页·橄榄手记 |
| `../shots/preview-geek.png` | 交互预览页·等宽极客 |

## 已知约束

- 不出现用户量、评价、logo 墙这类没有的事实。
- 仓库地址：https://github.com/DuebassLei/xiaoyue-write-flow
- 部署目录确定为 `site/`（不用 `docs/`，docs 留给项目文档）。

## 用户偏好（本机品味档案 / 长期 UI 约束）

正式风格、少 emoji、紧凑布局、统一卡片宽度、色彩收敛（中性基调 + 单强调色）、明暗模式、移动端兼容。
