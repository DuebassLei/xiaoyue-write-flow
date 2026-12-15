# 方向选定 · v2 明亮现代产品站 · 2026-12-13

## 为什么重做

旧版（dir-3 东方几何构成，墨黑 #14161A + 纸白 + 朱红 + 竖排标题）上线后被否。用户原话：「落地页重新帮我设计下，当前风格不喜欢」。多选反馈：像文档不像产品、竖排 + 几何太做作、配色太重/太暗。选定方向：「明亮现代产品站」。

## 摆出来的三版

| 版本 | 来源 | 文件 | 桌面截图 | 手机截图 |
|---|---|---|---|---|
| dir-1 居中产品站 | 现实参照 cal.com | `design-demos/v2-dir-1.html` | `design-demos/v2-dir-1-desktop.png` | `design-demos/v2-dir-1-mobile.png` |
| dir-2 色条导航 | 秒数轮盘 east #7 节气色谱 | `design-demos/v2-dir-2.html` | `design-demos/v2-dir-2-desktop.png` | `design-demos/v2-dir-2-mobile.png` |
| dir-3 仪器面板 | 最佳设计师 Dieter Rams | `design-demos/v2-dir-3.html` | `design-demos/v2-dir-3-desktop.png` | `design-demos/v2-dir-3-mobile.png` |

方向卡与检查结论：`landing/directions-v2.md`。打磨记录：`design-demos/polish-log.md`。

## 用户选择

选项原话：**「dir-1 居中产品站（推荐）」**（2026-12-13，三选一问题「三版里选哪一版做正式落地页？」）。

## 落地

- 正式页：`site/index.html`（由 `design-demos/v2-dir-1.html` 生成，主题截图放 `site/assets/themes/`，MD 工具截图放 `site/assets/md-tool.png`）。
- 主题切换：首屏主题条可点，11 张截图均来自实际构建产物 `dist/preview.html`。
- 打磨：正式页又过两轮（1024 贴边、手机副标题断行、手机子技能竖排），记录见 `design-demos/polish-log.md` 的 `index.html` 两条。
- 检查：`design_lint check` 红灯 0；保留的黄灯见 `landing/directions-v2.md`「检查结果」。

## 后续统一

2026-12-13：`site/md-tool.html` 由旧深色改为同一套亮色系统（白底、石墨黑、朱红、黑色主按钮、同一顶栏与页脚），着色只用页面自身；预览纸面仍是主题数据渲染，不做改动。安装区的工具截图同步换成亮色版本。

---

# 方向选定 · v4 斜切色带 · 2026-12-15

## 为什么重做

v2 明亮现代产品站上线后用户「不是很满意」；v3 三版全被否（原话「都不满意，再来一版」）。v4 重新出六张方向卡，摆三版后选定「斜切色带」。

## 摆出来的三版

| 版本 | 来源 | 文件 | 桌面截图 | 手机截图 |
|---|---|---|---|---|
| v4-dir-1 正反面 | 最佳设计师 David Carson | `design-demos/v4-dir-1.html` | `design-demos/polish/v4-dir-1/round-2/桌面-01.png` | `design-demos/polish/v4-dir-1/round-2/手机-01.png` |
| v4-dir-2 横滑样张 | 现实参照 App Store 预览截图画廊 | `design-demos/v4-dir-2.html` | `design-demos/polish/v4-dir-2/round-2/桌面-01.png` | `design-demos/polish/v4-dir-2/round-2/手机-01.png` |
| v4-dir-3 斜切色带 | 秒数轮盘 web #14 斜切流体渐变带（Stripe） | `design-demos/v4-dir-3.html` | `design-demos/polish/v4-dir-3/round-2/桌面-01.png` | `design-demos/polish/v4-dir-3/round-2/手机-01.png` |

方向卡与检查结论：`landing/directions-v4.md`。打磨记录：`design-demos/polish-log.md`。

## 用户选择

选项原话：**「v4-dir-3 · 斜切色带」**（2026-12-15，三选一问题「这三版你选哪一版做正式版？」）。

## 落地

- 正式页：`site/index.html`（由 `design-demos/v4-dir-3.html` 生成；主题截图 `site/assets/themes/`，MD 工具截图 `site/assets/md-tool.png`）。
- 打磨：正式页再过两轮，记录见 `site/polish-log.md` 的 `index.html` 两条（第 1、2 轮）。
- 检查：`design_lint check` 红灯 0；黄灯保留理由见 `landing/directions-v4.md`「检查结果」。
