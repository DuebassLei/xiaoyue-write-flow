---
name: xiaoyue-write-flow
description: 面向自媒体图文创作的写作与排版流水线。当用户要写公众号/小红书图文、给选题或多个链接/文件要求查资料并原创重写、把一段话或文件整理成文章、Markdown 转公众号排版、切换排版主题、生成可预览且可一键复制格式的成品、自动生成封面、把文章推送微信草稿箱、或规划漫图（多格插画）配图时使用。支持写作风格约束与风格蒸馏、按『时间+标题』归档、素材核验与来源重合提示、配图方案审阅、三层去 AI 味检测与复测、发布前质检与两段式草稿审阅确认。小红书通道支持文本草稿与 1080×1440 图文卡片，发布预留。
---

# xiaoyue-write-flow · 自媒体图文创作流水线

把「灵感 → 成稿 → 排版 → 预览 → 发布」串成可审查的链路。核心理念：**内容与样式解耦、平台以适配器扩展、产物按文章归档、预览即成品、改动先审阅**。

## 先选路径（不要默认跑完整流水线）

| 用户意图 | 只做这些 | 不要做 |
| :--- | :--- | :--- |
| **只排版 / Markdown 转公众号 / 换主题** | `python scripts/build.py --dir <workspace> [--theme <id>]`，打开 `dist/preview.html`；需要发布到公众号时再走「推草稿」 | 不重写正文、不自动配图、不推送 |
| **写新稿 / 给素材原创重写** | `intake.py` 入库 → 补 `brief.md` 与 `sources/facts.json` → 写作 → `validate.py`（可 `--fix`）→ 可选编辑审稿 `editor-review` → 可选标题/DNA/去 AI 味 → `build.py` | 未要求物料时，不自动生成封面/章节配图；未要求发布时不推送 |
| **生成物料：标题 / 封面 / 章节配图** | 标题 `check_title.py`；封面 `make_cover.py --dir <ws>`；配图 `make_assets.py --dir <ws>` 先生成方案与审阅页，确认后再 `--apply` | 不在未确认方案时改写 `article.md`；不擅自调用生图模型 |
| **附加物料：开头横幅 / 动画卡片 / 一稿多发** | 开头横幅 `skills/opening-banner/`；动画卡片 `skills/wechat-svg-cards/`；串推 `skills/repurpose-thread/`；小红书方案 `skills/repurpose-xhs/` → 卡片 `scripts/xhs_cards.py` | 不自动改写 `article.md`；不擅自生图、不发布 |
| **推微信草稿箱** | `publish.py --dir <ws>` 生成审阅快照和预览；确认后 `publish.py --dir <ws> --confirm <revision>` | 不用默认最新一篇；不跳过审阅直接推送；不自动群发 |

所有 `--dir` 建议传具体工作区路径；**`publish.py` 的 `--dir` 必填**。完整命令细节见 `references/workflow.md`。

### 路径 1：只排版

```bash
python scripts/build.py --dir <workspace> [--theme <id>] [--platform wechat|xiaohongshu]
# 打开 <workspace>/dist/preview.html，右上角可切主题/明暗/设备宽度
# 「复制排版」复制富文本，「复制 MD」复制 Markdown；wechat.html 为全内联成品
```

`build.py --theme/--platform` 只对本次构建生效，不写回 `meta.json`。小红书文本草稿 `dist/xiaohongshu.txt`：标题截断提示、正文格式化、图片仅保留 `[配图] alt（路径）` 占位、话题待填写。图文卡片单独走 `xhs_cards.py`（见路径 3.5），发布仍是预留通道。

### 路径 2：写新稿 / 原创重写

```bash
# 素材入库：四选一；--url 与 --file 均可重复传多个来源
python scripts/intake.py --topic "选题"
python scripts/intake.py --text "一段话或草稿"
python scripts/intake.py --url https://example.com/a --url https://example.com/b
python scripts/intake.py --file notes.md --file ref.html
# 写入已有工作区时只增量追加 sources/，事实核验结果保留，旧 brief 自动备份
# 素材正文中的 http(s) 图片会下载到 assets/source/，清单写入 sources/images.json；单张失败不中断入库

# 写作前必须完成：
# 1) 补全 brief.md 的目标读者、原创角度等（残留「（待填…」等占位会触发 brief-incomplete error）
# 2) 逐条处理 sources/facts.json：status=verified 需写 checked 核验依据；不采用的填 dropped
# 3) 文章要有自己的论点和案例；直接引用放 > 引用块并注明出处，其余改写

python scripts/validate.py --dir <workspace>            # 通用 + 风格 + 素材核验 + 配图过期提示
python scripts/validate.py --dir <workspace> --fix      # 只自动修规则确定的问题，写前备份
python scripts/watch.py --dir <workspace>               # 可选：保存即质检 + 构建
```

- 事实清单 `sources/facts.json` 仍有 pending → `source-fact-pending` error；verified 缺 `checked` → `source-fact-unchecked` error；缺出处 → `source-fact-no-source` error。
- 未放在引用块里、与 `sources/` 原文连续重合 ≥20 字 → `source-overlap` warn，提示人工判断是否合理引用或应改写；引用块视为已标记引用。
- 风格在 `meta.json` 的 `style` 指定，见 `references/styles/index.json`；蒸馏风格见 `skills/style-distiller/`。标题可选 `skills/title-craft/SKILL.md`，去 AI 味可选 `skills/lieflat-less-ai-tone/SKILL.md`（三层：脚本检测 → 语义层判读 → 人审区；先出改前报告、**等用户回复再改写**，改后复测出对比报告）；有蒸馏风格时冲突以 `styles/<id>/DNA.md` 为准。
- 编辑审稿（`validate.py` 通过之后、去 AI 味之前）：`python skills/editor-review/scripts/review.py --dir <workspace>` 生成 `review.md` 骨架（含机器体检），由模型填写判词 / 6 维评分（编辑判断）/ 3–8 个问题 / 3–6 条修改处方 / 标题候选；**重写正文前必须等用户确认**，确认后先 `review.py --dir <workspace> --backup --no-init` 备份 `article.md.bak` 再改。
- `validate.py` 新增 `editor-*` 机检：开头套话、结尾硬求点赞收藏转发关注、无依据亲测表述、正文混入编辑说明/AI 自述/自我评分、工具教程缺适用人群/获取方式/局限提示、满屏粗体（warn/info）；绝对化承诺（必爆/保证过审/绕过检测/100%通过）为 `banned-word` error。
- 句法指纹已并入质检：`deai-comma-ratio`（逗句比，<1.2 为 warn）、`deai-colon`（冒号密度）、`deai-dunhao`（三连顿号清单）。依据是 2026-12-18 朱雀实测：一篇 `validate` 全绿的稿子（逗句比 0.51、冒号 6.9/千字、顿号 17.4/千字）人工特征占比为 0。写作时把相邻短句合并成带逗号的呼吸句，不要等检测报告再返工。`validate.py` 末尾另有一行 `[提示] 去 AI 味 A 级候选…`（只提示、不计入 error/warn/info，不改质检结论）。
- 三层去 AI 味（可选，按需触发；规则/脚本来自 `skills/lieflat-less-ai-tone/`，CC BY-NC 4.0，商业用途需授权）：
  ```bash
  python scripts/deai_tone.py --dir <workspace>              # ① 脚本检测分级报告，并存 assets/deai-tone/before.md + before.json
  python scripts/deai_tone.py --dir <workspace> --candidates # ①.5 抽语义层四类候选 → assets/deai-tone/candidates.json
  # 按 skills/lieflat-less-ai-tone/references/semantic-criteria.md 逐条写 label/confidence/reason → assets/deai-tone/semantic.json
  python scripts/deai_tone.py --dir <workspace> --summary --semantic assets/deai-tone/semantic.json  # 语义层四项汇总表
  # ② 给用户改前报告（指标/例句/改法/排除项），停下等用户回复「按建议改」；③ 按白名单规则最小改写
  python scripts/deai_tone.py --dir <workspace> --report [--format html]   # ④ 复测 + 前后对比报告 → assets/deai-tone/report.md|html
  ```
  未满 500 汉字不做；C 级（句长分布等）只报告不追目标值，H 级比喻/拟人只人审，X 级永不改。
- 备选能力：`skills/zhuque-deai-loop/`（朱雀检测驱动的标红段闭环）**默认不使用**，只有用户明确要求或贴出朱雀检测结果时才走；与三层去 AI 味的分工见 `skills/zhuque-deai-loop/SKILL.md`。

文章 Markdown 常用语法：`#`/`##`/`###`、列表、`---`、`> 引用`；图片 `![alt](assets/x.jpg "题注")`；行内 `**粗体**`、`` `代码` ``、`==高亮==`、`++下划线++`、链接；提示框 `::: tip` 或 `> [!TIP]` / `[!NOTE]` / `[!WARN]` / `[!TLDR]` / `[!SUCCESS]`；可选金句卡 `> [!QUOTE]`；围栏代码；`lang=prompt` 渲染提示词卡。每个有正文的 `##` 小节至少 1 处 `**加粗**` 或 `==高亮==`（`emphasis-section`/`emphasis-body` 为 info 提示）。

### 路径 3：标题 / 封面 / 章节配图

配图先用素材图。`assets/source/` 中已下载且能对应章节的图片直接引用，不要再生成一张同类插图：

```markdown
![界面说明](assets/source/gallery.png "来源名称")
```

封面优先从最能代表选题的素材图裁成 2.35:1，保存为 `assets/cover.png`。只有素材没有可用图、图和章节对不上，或作者明确要求插画时，才用下面的生成流程补缺图。

```bash
# 标题候选与体检（--save 留档到 assets/title-candidates.md，建议 ≥5 条）
python skills/title-craft/scripts/check_title.py --dir <workspace> --save --title "候选A" --title "候选B"

# 封面（2.35:1；副信息取文章内容关键词，默认不显示角标/眉标/水印）
python scripts/make_cover.py --dir <workspace> --sub "关键词一 · 关键词二 · 关键词三"
# 不传 --sub 时自动从文章小标题提炼；--badge/--kicker/--wm 只有显式传入才显示
# 模板与纯色版均按中央 1:1 安全区排版，同时导出 assets/cover-square.png（meta.cover_square）
# 手绘/插画封面：只生成提示词（主体与标题落中央 1:1 安全区；短文案单列 meta.cover_kicker），出图后存 assets/cover.png
python skills/handraw-cover/scripts/cover_prompt.py --dir <workspace>
```

**章节配图默认纯代码（蓝图线稿插画 + ≤3 条短要点），先方案后应用**：

```bash
python scripts/make_assets.py --dir <workspace>       # 默认 --mode code：封面 + 配图方案/暂存图/审阅页
# 打开 <workspace>/assets/figure-review/review.html 审阅；此时不改写 article.md
python scripts/illustrate.py --dir <workspace> --apply <REVISION>   # 确认后应用，写前备份原稿
# --force-sections 生成重建方案；人工配图章节始终跳过
# 应用后用 manifest 记录章节指纹；正文改动后旧图会被 validate 标为 img-stale
```

**AI 路径（用户明确要求生图/AI 插画时）**：

```bash
python scripts/make_assets.py --dir <workspace> --mode ai
# 只生成 assets/cover-prompt.md、assets/fig-plan.md、assets/style-lock.json；
# fig-plan.md 每条含：插入位置/用途/素材类型/建议比例/图注/真实截图建议；默认配图上限 ≤5（--max-figures 可调）
# meta.asset_status=ai_planned 表示「计划已生成」，不等于配图完成
# 按提示词出图存 assets/figs/sNN-raw.png 后：
python skills/section-illustration/scripts/apply.py --dir <workspace>
# 默认本地叠字（无字提示词出图后 annotate 叠字），写入前备份原稿；完成后 asset_status=ai_applied（有缺图则 ai_partial）
# 可选：显式 plan.py --text-mode inline 让模型连文字一起生成 → apply.py --no-annotate
```

模式记入 `meta.asset_mode`，下次省略 `--mode` 沿用，从未指定默认 `code`。`build.py` 会把 `assets/title-candidates.md`、`cover-prompt.md`、`fig-plan.md` 汇总进 `dist/prompts.md`；有 `sources/` 素材时生成 `dist/sources.md`（事实原文/出处/核验依据/查询日期，未核实与 dropped 单列，GitHub 类补 Star/最近提交/许可证/可商用）；并导出 `dist/article.zip`（article.md / article.html / image-prompts.md / sources.md / review.md / 配图；有 `assets/deai-tone/report.md`、`semantic-summary.md` 时附 `deai-tone-report.md`、`deai-tone-semantic-summary.md`）；图片默认内联成 data URI（缓存 `dist/.img-cache/`），`--no-inline-images` 保留相对路径。

### 路径 3.5：附加物料（开头横幅 / 动画卡片 / 一稿多发）

```bash
# 开头横幅：1246×220 纯代码 SVG（自动从 H1「主标题：副题」与二级标题提炼文案）
python skills/opening-banner/scripts/banner_svg.py --dir <workspace>
#   → assets/banner.svg + banner.html（可复制）+ banner-spec.json；--title/--subtitle/--keyword/--palette 可改

# 公众号动画卡片：SMIL 动画 SVG（概念/步骤/拆解/对比/表格/柱状/时间线/手机演示）
python skills/wechat-svg-cards/scripts/layout.py cards.md --out out
#   写法见 skills/wechat-svg-cards/SKILL.md；一篇最多 3 张、同节最多 1 张

# 一稿多发：先出带 id 的 blocks 素材包，再按 SKILL 产出串推 / 小红书方案
python skills/repurpose-thread/scripts/thread_pack.py --dir <workspace>   # → assets/thread-pack.md
#   串推（即刻/X）看 skills/repurpose-thread/SKILL.md；小红书图文方案看 skills/repurpose-xhs/SKILL.md

# 小红书图文卡片：assets/xhs-plan.json → dist/xhs/cards.html + card-01..NN.html（1080×1440）
python scripts/xhs_cards.py --dir <workspace> [--theme auto|editorial|notebook|techbrief|infographic|paper]
#   没有方案时先 --init 从 article.md 生成初稿；--png 可选（Playwright 截图，DPR 2）

# 一稿多平台相似度：母稿 article.md vs 派生稿（xhs-plan / 串推 / assets/repurpose-*.{json,md,txt}），≥0.6 提示改写
python scripts/similarity.py --dir <workspace> [--limit 0.6] [--json]
```

> 朱雀流程 `skills/zhuque-deai-loop/` 是**备选能力，默认不使用**：只在用户明确要求或贴出朱雀检测结果时才走。常规模板见上（`validate.py` 的 `deai-*` 预检 + `deai_tone.py` 三层去 AI 味）；两者口径冲突时以风格档案与用户要求为准，并在改前报告里写明。

### 路径 4：推微信草稿箱（两步，不群发）

```bash
# 第一步：只生成审阅快照/预览，不调用微信 API
python scripts/publish.py --dir <workspace> [--theme <id>] [--digest "..."] [--cover path] [--new-draft] [--no-comment]
# 查看 <workspace>/dist/publish-review.html：工作区、平台、AppID、新建/更新草稿、主题、标题、作者、摘要、留言、质检结果、revision
# 第二步：确认同一版本后推送（只上传审阅快照里的文章/图片/封面/主题）
python scripts/publish.py --dir <workspace> --confirm <REVISION> [与审阅一致的参数]
```

- 审阅后文章、正文图片、封面、主题、风格、标题/作者/摘要、草稿目标（新建/更新及 media_id）有任何变化，确认会被拒绝为**审阅版本过期**，必须重新审阅。
- 质检有 error 时：审阅需 `--force`，确认也需再次 `--force`；`draft_push_forced` 写入历史。`--dir` 必填，避免并行写作时误推最新一篇。
- 审阅时传了 `--appid/--appsecret`，确认时用相同凭证（或写入 `config.json`）；appid 不一致会拒绝。确认不会使用与审阅不同的主题/摘要/封面/`--new-draft`/留言设置。
- 同一篇默认更新已有草稿，`--new-draft` 另建；推送只进草稿箱，到公众号后台预览后手动发布。发布成功后 `meta.draft_review_revision` / `meta.draft_theme` 留档。

## 质检与门禁速查

- `validate.py`：`error` 阻断；`warn/info` 为建议。`empty` 只指没有有效正文（标题、图片、代码块不算正文）；英文正文不误报。公众号篇幅唯一口径：建议 **800~1500 汉字**（>1600 报 `too-long` warn，<300 报 `short` info），见 `references/platforms/wechat.md`。违禁词（含必爆/保证过审/绕过检测/100%通过等绝对化承诺）/缺图/未核事实/未填 brief 为 error。
- `source-fact-*`、`brief-incomplete`：来源核验门禁；`source-overlap`、`img-stale`、`style-*`、`emphasis-*`：提示类。
- `theme_manager.py --validate` + `skills/wechat-theme-spec/scripts/check_theme_spec.py --theme <id>`：主题结构与规范门禁（新增主题必跑，0 error 才通过）。
- `watch.py`：监听 `article.md`，保存后运行 `validate.py`，通过才 `build.py`。
- 工作流状态记在 `meta.workflow_state`（`created → material_collected → brief_ready → draft_written → validated → assets_planned → assets_applied → built → reviewed → published`），`meta.state_history` 留最近 20 条。状态是提示不是锁：前置不足时打印 `[提示]`，可加 `--force` 跳过（`build.py` / `make_assets.py` / `publish.py`）。`validate.py` 通过会推进到 `validated`；正文再改动会退回 `draft_written`。
- `python scripts/history.py [--style <id>] [--platform <平台>] [--state <阶段>] [--limit N]`：历史文章一览（含工作流阶段列）。

## 能力与入口

| 能力 | 现状 | 入口 |
| :--- | :--- | :--- |
| Markdown 写作 → 平台排版 | ✅ | `scripts/build.py` |
| 多套排版主题（数据化） | ✅ 内置 11 套 | `references/themes/` |
| 主题开发规范门禁 | ✅ 子技能 | `skills/wechat-theme-spec/` |
| 写作风格约束（5 套内置 + 蒸馏） | ✅ | `references/styles/`、`styles/` |
| 风格蒸馏（语料 → style.json + DNA） | ✅ 子技能 | `skills/style-distiller/` |
| 成稿编辑审稿（判词/评分/问题/处方 → review.md） | ✅ 子技能 | `skills/editor-review/` |
| 成稿去 AI 味（三层：脚本检测 / 语义层判读 / 人审区；先报告后改写） | ✅ 子技能 + 入口 | `skills/lieflat-less-ai-tone/`、`scripts/deai_tone.py`（`--candidates` / `--summary` / `--report [--format html]`） |
| 朱雀 AI 味检测闭环（标红段 → 句法四刀 → 四分支停手） | 🟡 备选（默认不用） | `skills/zhuque-deai-loop/` |
| 标题生成与体检 | ✅ 子技能 | `skills/title-craft/` |
| 手绘风封面提示词 | ✅ 子技能 | `skills/handraw-cover/` |
| 开头横幅（1246×220 纯代码 SVG） | ✅ 子技能 | `skills/opening-banner/` |
| 公众号动画卡片（SMIL SVG 8 种版式） | ✅ 子技能 | `skills/wechat-svg-cards/` |
| 一稿多发·串推（即刻 / X Thread） | ✅ 子技能 | `skills/repurpose-thread/` |
| 一稿多发·小红书图文方案 | ✅ 方案+卡片 | `skills/repurpose-xhs/` + `scripts/xhs_cards.py` |
| 素材入库（多来源 + manifest + facts） | ✅ | `scripts/intake.py` |
| 原创核验（brief 完整性 / facts / 20 字重合提示） | ✅ | `scripts/lib/research.py` + `validate.py` |
| 浏览器交互预览 + 复制富文本 / Markdown | ✅ | `dist/preview.html` |
| 封面生成（模板失败回退纯色；中央 1:1 安全区 + cover-square.png） | ✅ | `scripts/make_cover.py` |
| 纯代码章节配图（蓝图线稿插画；先方案后应用 + 备份 + 过期提示） | ✅ | `scripts/illustrate.py` + `scripts/lib/section_art.py` |
| AI 章节插画（计划 → 出图 → 回填） | ✅ 子技能 | `skills/section-illustration/` |
| 封面 + 配图一键生成（默认 code 方案，可 `--mode ai`） | ✅ | `scripts/make_assets.py` |
| 文章质检（通用 + 风格 + 素材 + 配图过期 + 编辑视角 editor-*） | ✅ | `scripts/validate.py` |
| 自动修复（标点/空 alt/超长段） | ✅ | `scripts/validate.py --fix` |
| 去 AI 味脚本层检测 + 语义候选 + 复测对比报告 | ✅ | `scripts/deai_tone.py` + `scripts/lib/deai_tone.py` + `skills/lieflat-less-ai-tone/scripts/` |
| 保存即质检 + 构建 | ✅ | `scripts/watch.py` |
| 发布前质检门禁 + 审阅确认快照 | ✅ | `scripts/publish.py`、`scripts/lib/publish_review.py` |
| 历史文章与状态 | ✅ | `scripts/history.py` |
| 按『时间 + 标题』归档 | ✅ | `scripts/new_article.py` |
| 热点选题（多平台热榜 → 过滤/合并/撞题 → 入库；`--offline` 用本地缓存） | ✅ | `scripts/hot_topics.py` + `scripts/lib/hot.py` |
| 小红书文本草稿（图片占位、话题待填） | ✅ | `scripts/build.py --platform xiaohongshu` → `dist/xiaohongshu.txt` |
| 小红书图文卡片（1080×1440 HTML，5 套主题） | ✅ | `scripts/xhs_cards.py` → `dist/xhs/cards.html` |
| 一稿多平台相似度（母稿 vs 派生稿，≥0.6 提示改写） | ✅ | `scripts/similarity.py` + `scripts/lib/repurpose_sim.py` |
| 小红书发布 | ⬜ 预留通道 | 适配器接口已就位 |

## 配置与凭证

复制 `config.example.json` 为 `config.json`，填入公众号 `platforms.wechat.appid/appsecret`；署名优先级：文章 `meta.author` > `platforms.wechat.default_author` > 全局 `default_author`。运行机器公网 IP 需加入公众号「设置与开发-基本配置-IP 白名单」，否则报 `40164`。`access_token` 自动缓存在 `.cache/wechat_token.json`（过期前复用），网络超时/5xx 与常见可重试错误（-1/45009/45011）自动重试 3 次。`config.json`、`workspace/`、`corpus/`、`styles/`、`.cache/` 等已在 `.gitignore`。

## 按需阅读与扩展

- 完整工作流、目录结构、参数细节：`references/workflow.md`
- 子技能索引：`skills/README.md`
- 写作方法与原创素材规范：`references/writing_playbook.md`
- 配图/漫图/封面指南：`references/visual_guide.md`
- 平台规范：`references/platforms/wechat.md`、`references/platforms/xiaohongshu.md`
- 扩展风格：复制 `references/styles/xiaoyue.json` 为 `<id>.json` → 登记 `references/styles/index.json` → `python scripts/style_manager.py --validate` → `new_article.py --style <id>`。蒸馏风格：`python skills/style-distiller/scripts/distill_style.py --corpus corpus/<id> --id <id> --name "作者名"`，产物 `styles/<id>/style.json` + `DNA.md` 等。
- 扩展主题：复制 `references/themes/olive-green.json` → 改 `page/title/h2/p...` 的 CSS 声明字符串 → 登记 `references/themes/index.json` → `theme_manager.py --validate` → `check_theme_spec.py --theme <id>`（0 error）→ `build.py --theme <id>`；主题是纯数据，无需改渲染代码。
- 扩展平台：在 `scripts/lib/platforms/` 新增适配器（继承 `PlatformAdapter`，实现 `format()`，按需实现 `publish()`），在 `platforms/__init__.py` 注册；`xiaohongshu.py` 为文本草稿示例。
