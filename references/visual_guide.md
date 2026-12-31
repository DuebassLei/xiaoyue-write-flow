# 配图与漫图指南

## 总原则（重要）

1. **默认只产出提示词，不擅自生图**。除非用户明确要求"出图 / 生成图片"，否则本技能只给出可直接使用的绘图提示词。
2. **能代码绘制的优先用代码**：流程图、结构图、对比示意图等，优先用 SVG / HTML 代码绘制并导出，保证清晰、可控、可复现。
3. **需要笔触、写实质感、情绪氛围**等代码难以实现的场景，才使用 AI 生图。
4. 风格选择优先使用 `handdraw-style-prompter` 类能力辅助，**默认手绘速写本风格（hand-drawn sketchbook）**。

## 一、单篇图文配图

### 位置与节奏
- 每 1~2 个屏幕配 1 张图，避免大段纯文字。
- 图片紧贴相关段落，配一句题注（caption）说明"这张图在讲什么"。
- 图片走 `assets/` 相对路径引用：`![alt](assets/xx.jpg "题注")`。

### 提示词结构（通用）
```
主体：{画面要讲的核心对象/动作}
风格：hand-drawn sketchbook, 手绘速写本, 细线墨稿 + 少量淡彩
构图：{景别/视角，如 平视/俯视、单主体居中}
配色：{一个主色 + 一个点缀色}
禁用：photorealistic, 3D render, 复杂背景
```

## 二、漫图（多格插画 / 条漫）

漫图强调**一组图的"血缘关系"**，先锁风格母题，再逐格生产。

### 1. 锁定风格母题
- **线条**：统一粗细的手绘墨线
- **配色**：全系列只保留 1 主色 + 1 点缀色
- **镜头**：统一景别与视角，减少跳脱
- **角色**：如有人物，固定其造型特征（发型/服装/比例）保持连贯

### 2. 分镜规划
先用文字把每一格写清楚，再生成：

| 格 | 画面 | 台词/旁白 | 情绪 |
| :--- | :--- | :--- | :--- |
| 1 | 主角遇到的问题场景 | "每次都这样……" | 困惑 |
| 2 | 转折/方法出现 | — | 惊喜 |
| 3 | 结果呈现 | "原来这么简单" | 释然 |

### 3. 单格提示词模板
```
第{N}格 / 共{M}格
画面：{这一格发生的具体动作或场景}
风格：延续系列风格——hand-drawn sketchbook，统一墨线 + 主色{主色}/点缀{点缀色}
角色：{与第1格一致的角色外观描述}
构图：{景别/视角，与前格协调}
文字留白：{是否需要预留对话框/旁白区}
禁用：风格漂移、写实渲染、多余主体
```

### 4. 交付
- 先生成**分镜脚本 + 每格提示词**交用户确认，再按需出图。
- 出图后统一裁切尺寸、统一色调，保证整组观感一致。

## 三、封面

- 公众号封面建议 **2.35:1**（首图），另备 **1:1** 分享图。
- **中央 1:1 安全区**：模板/纯色封面按中间 1:1 排版，`make_cover.py` 自动裁出 `assets/cover-square.png`（`meta.cover_square`）；手绘/插画封面提示词同样要求主体与标题落中央 1:1，两侧只放可裁装饰；封面短文案单独记 `meta.cover_kicker`（不写进无字主视觉提示词，后期叠加）。
- 画面只表达**一个核心信息**，文字不超过 12 字且可读。
- 同样遵循"先提示词、后出图"的默认策略。

## 四、本仓库的配图/封面路径

**素材图优先：** `intake.py` 下载素材正文中的可用图片到 `assets/source/`，并记录 `sources/images.json`。先按章节直接引用这些图，封面优先裁切最有代表性的一张；没有可对应的素材图，或作者明确要求插画时，才使用下表的生成路径。

### 生成缺图的两条路径

| 路径 | 命令 | 是否调用生图模型 | 产出 |
| :--- | :--- | :--- | :--- |
| `code`（默认） | `python scripts/make_assets.py` → `illustrate.py --apply <REV>` | 否 | `make_cover.py` 封面（editorial-blue 模板） + 配图方案/审阅页 + 应用后的章节插画（蓝图线稿 + ≤3 条短要点） |
| `ai`（可选） | `python scripts/make_assets.py --mode ai` → 外部出图 → `apply.py` | 脚本本身不调用；需按提示词外部出图 | `assets/cover-prompt.md` + `assets/fig-plan.md`（仅计划）；出图回填后才完成 |

- **统一风格锁**：AI 路径下，封面与全部章节提示词共用 `assets/style-lock.json` 的同一段 `prompt_suffix`（白纸底、克莱因蓝 + 黑色细线、大量留白、冷幽默），改画风只改这一处。
- **默认封面模板**：code 路径封面走 `skills/cover-templates/editorial-blue/`（蓝图编辑体，Playwright 渲染 2.35:1）：标题按「：｜-」等分隔符自动拆成蓝/黑两行；副信息取文章内容关键词（`--sub` 显式传入优先，未传时从二级标题提炼，也可在 `meta.cover_sub` 预设），不再使用风格 label。角标、底部英文眉标、水印**默认全部隐藏**，只有显式传 `--badge` / `--kicker` / `--wm` 才显示；模板本身也不再内置「建议收藏」「AI PROMPT COLLECTION」「豆包AI」等通用文案。Playwright 是可选依赖（`requirements-optional.txt`），未安装或渲染失败时会打印原因并回退按主题配色的纯色版；`make_cover.py --plain` 可强制纯色版。
- **中文字体**：`make_cover.py` / `illustrate.py` / `annotate.py` 通过 `scripts/lib/fonts.py` 跨平台解析 Noto / 思源 / 文泉驿 / 苹方 / 雅黑等 CJK 字体，并走 fontconfig；找不到会报错退出，不会静默输出方块图。
- **code 章节插画**：`illustrate.py` 调 `scripts/lib/section_art.py`，每张 1600×900（2× 超采样）：右侧按标题/要点关键词选线稿主题（音视频、持续模式、权限、人格、任务交付等 14 类，未命中用通用文档线稿），左侧只放节号、主题标签、标题与 ≤3 条短要点，避免整张图全是文字；找不到中文字体仍会报错退出。
- **code 配图先方案后应用**：`make_assets.py` 默认只生成 `assets/figure-review/plan.json`、暂存图与 `review.html`，不改写 `article.md`；审阅后运行 `python scripts/illustrate.py --dir <workspace> --apply <REVISION>` 才应用。应用前备份原稿（`article.md.bak`，已有则递增后缀），并写 `assets/sections/manifest.json` 指纹；正文改动后 `validate.py` 报 `img-stale`。已有人工配图的章节跳过，`--force` / `--force-sections` 也只重建脚本生成的图。
- **AI 路径状态**：`make_assets.py --mode ai` 只生成提示词计划（`meta.asset_status=ai_planned`），不代表已出图或已插入；`apply.py` 回填前备份原稿，成功后 `asset_status=ai_applied`（有缺图则 `ai_partial`）。
- AI 路径出图：按 `assets/fig-plan.md` 逐节出无字插画（默认 `text_mode=overlay`，提示词明确要求 No text），存 `assets/figs/sNN-raw.png`，再运行 `python skills/section-illustration/scripts/apply.py --dir <workspace>` 本地 `annotate.py` 叠字并插入正文（写前备份 `article.md.bak*`）。`fig-plan.md` 每条含插入位置/用途/素材类型/建议比例（默认 16:9，对比 4:3）/图注/真实截图建议；默认配图上限 ≤5，优先对比/步骤/结论节（`--max-figures` 可调）。
- 可选：显式 `plan.py --text-mode inline` 把中文标题/小注写进提示词，让生图模型连文字一起生成 → `apply.py --no-annotate` 直接回填（仅当模型中文支持好时使用）。
- 默认的 `code` 路径全程不调用生图模型，离线可跑。

## 五、开头横幅与动画卡片（纯代码，新增）

| 物料 | 入口 | 产出 |
| :--- | :--- | :--- |
| 开头横幅 1246×220 | `python skills/opening-banner/scripts/banner_svg.py --dir <workspace>` | `assets/banner.svg` + `banner.html` + `banner-spec.json`（自动从 H1「主标题：副题」和二级标题提炼文案，可 `--title/--subtitle/--keyword/--palette` 覆盖） |
| 公众号动画卡片 | `python skills/wechat-svg-cards/scripts/layout.py cards.md --out out` | 可粘贴公众号的 SMIL 动画 SVG 复制页（8 种：概念/步骤/拆解/对比/表格/柱状/时间线/手机演示），一篇最多 3 张 |

两者都是纯代码、零生图模型依赖；不自动改写 `article.md`。
