# 详细工作流参考

主入口见 `SKILL.md` 的「先选路径」。本文件保存完整命令、产物与边界说明，按需读取。

## 0. 可选：风格蒸馏与热点

```bash
python skills/style-distiller/scripts/distill_style.py --corpus corpus/<id> --id <id> --name "作者名"
python scripts/hot_topics.py
python scripts/hot_topics.py --keywords "AI,公众号" --pick 3
python scripts/hot_topics.py --offline            # 不联网，只读 .cache/hot_topics.json
```

- 语料放 `corpus/<id>/`（`.md/.txt/.html`，建议 ≥20 篇）；产物在 `styles/<id>/`：`style.json`、`baseline-report.md`、`samples.md`、`DNA.md`、`_meta/index.md`、`00-INDEX.md` 与 `01`–`06`。蒸馏按六层推进，详见 `skills/style-distiller/references/distill-guide.md`。
- 热点数据源为 DailyHotApi（默认公共实例，可在 `config.json` 的 `hot_topics.base_url` 改为自建）；`--pick N` 会调用 `intake.py` 入库。拉取成功会缓存到 `.cache/hot_topics.json`；网络失败自动降级读缓存，也可直接 `--offline` 用缓存。

## 1. 建工作区与素材入库

```bash
# 直接建区（标题/风格/主题已确定）
python scripts/new_article.py --title "文章标题" --platform wechat --theme warm-paper

# 从素材建区：--topic / --text / --url / --file 四选一；--url 与 --file 可重复
python scripts/intake.py --url https://a.example/post --url https://b.example/post
python scripts/intake.py --file notes.md --file source.html --dir workspace/20260101-1200-示例
```

- `intake.py` 为每个来源写一份 `sources/NN-类型.md`，追加到 `sources/manifest.json`；`sources/facts.json` 保存从素材中抽取的含数字句子，初始 `status=pending`。
- 写入已有工作区时：追加新素材文件（不覆盖旧素材），合并 manifest/facts 并保留已有人工核验字段，旧 `brief.md` 备份为 `brief.md.bak`（已有备份自动递增后缀）。
- `brief.md` 包含：读者、原文主张、事实表、原创角度、结构草案、重复提示、写作红线、强调配方、素材原文。写作前补齐占位项。

### 原创重写交付要求

1. 关键事实在 `sources/facts.json` 中处理完：`status=verified` 必须填 `checked`（核对什么来源/位置）；不采用的 `status=dropped`；剩余 pending 会在 `validate.py` 报 `source-fact-pending` error。
2. 文章有自己的论点、案例或步骤；不要逐句替换原文。
3. 直接引用放 `> 引用` 块并注明出处；机器默认用连续 20 字（归一化去标点空白）检测未标记重合，报 `source-overlap` warn；引用块视为已标记引用，是否合理由人判断。
4. `brief.md` 还有「（待填」「（从素材中提炼」「（至少写」「（尚未获取到正文」等占位会报 `brief-incomplete` error。

## 2. 写作与质检

编辑 `<workspace>/article.md`；风格由 `meta.style` 决定，默认见 `references/styles/index.json` 的 `default`。

```bash
python scripts/validate.py --dir <workspace>
python scripts/validate.py --dir <workspace> --fix
python scripts/validate.py --dir <workspace> --fix --dry-run
python scripts/watch.py --dir <workspace>
```

- 通用检查：标题、正文非空（标题/图片/代码块不算正文；英文正文不误报）、篇幅、违禁词、AI 套话、图片 alt/存在性、长段、残留 Markdown、强调密度。`style-*` 来自风格包。
- 素材检查：`brief-incomplete`、`source-fact-*`、`source-overlap`；配图检查：`img-stale`（`assets/sections/manifest.json` 指纹与当前章节不一致）。
- `--fix` 只修规则确定的标点、行尾空格、空 alt、超长段等，不改写内容；写前备份 `article.md.bak`。
- 句法指纹预检（`deai-*`，info/warn）：`deai-comma-ratio` 逗句比、`deai-colon` 冒号密度、`deai-dunhao` 三连顿号清单；另有一行 `[提示] 去 AI 味 A 级候选…`（来自 `scripts/lib/deai_tone.py` 的 `quick_hint`，只提示、不计入 error/warn/info，不改通过与否）。
- 编辑视角机检（`editor-*`，warn/info 不阻断）：`editor-opening-cliche` 开头套话、`editor-forced-cta` 结尾硬求点赞收藏转发关注、`editor-unsupported-test` 无依据「我亲测/实测」、`editor-meta-leak` 正文混入编辑说明/AI 自述/自我评分、`editor-tutorial-missing` 教程类缺适用人群/获取方式/局限风险、`editor-bold-overload` 满屏粗体。绝对化承诺（必爆/保证过审/绕过检测/100%通过/百分百通过）归 `banned` error。
- 篇幅唯一口径见 `references/platforms/wechat.md`：建议 800~1500 汉字；>1600 报 `too-long` warn，<300 报 `short` info。

### 编辑审稿（可选子技能 `skills/editor-review`）

`validate.py` 通过之后、去 AI 味之前，可让模型按编辑视角审稿并产出 `<workspace>/review.md`：

```bash
python skills/editor-review/scripts/review.py --dir <workspace>          # 生成 review.md 骨架（含机器体检表），不覆盖已有文件
python skills/editor-review/scripts/review.py --dir <workspace> --force  # 重写骨架
python skills/editor-review/scripts/review.py --dir <workspace> --backup --no-init  # 改正文前备份 article.md.bak（递增）
```

- `review.md` 契约：一句话判词、6 维评分（编辑判断）、3–8 个问题（严重度/原文短句/批评/读者退出原因）、3–6 条修改处方（原句→改写→原因）、标题候选、末尾待确认项。
- 脚本只搭骨架、不自动改写 `article.md`；**重写前必须等用户确认**，确认后先 `--backup` 再改。审稿是建议，不替代原有审阅门禁。

### 三层去 AI 味（可选，按需触发；`skills/lieflat-less-ai-tone/` + `scripts/deai_tone.py`）

实测白名单式的成稿清理：脚本层（数符号）→ 语义层（会话内模型按封闭判据判）→ 人审区（比喻贴切度、拟人化喻体，只列不判）。规则、阈值与实测数据来自上游 lieflat-less-ai-tone（CC BY-NC 4.0，© 2026 shiujan，商业用途需到 lieflat.work 购买授权）；本仓库只加工作区入口与清洗适配，规则未改。**先出改前报告、等用户回复再改写**；不足 500 汉字不做。

```bash
python scripts/deai_tone.py --dir <workspace>                # ① 脚本检测分级报告（A 机械改 / B 建议改 / C 只报告 / H 人审 / X 已否决 / F 指纹），并存 assets/deai-tone/before.md + before.json
python scripts/deai_tone.py --dir <workspace> --candidates  # ①.5 抽语义层四类候选 → assets/deai-tone/candidates.json（rename / cohesion / colon / iso3）
#   按 skills/lieflat-less-ai-tone/references/semantic-criteria.md 封闭判据逐条写回 label/confidence/reason，另存 assets/deai-tone/semantic.json
python scripts/deai_tone.py --dir <workspace> --summary --semantic assets/deai-tone/semantic.json   # 语义层四项汇总表（可写回 semantic.json + semantic-summary.md）
python scripts/deai_tone.py --dir <workspace> --candidates --semantic assets/deai-tone/semantic.json  # 合并已有判读并打印汇总
# ② 给用户改前报告：方法口径 / 指标表（原始-有效-拟改-保留）/ 例句与改法 / 排除项；停下等「按建议改」
# ③ 按白名单规则最小改写，每处记「原文 → 改后 + 规则编号」
python scripts/deai_tone.py --dir <workspace> --report [--format html] [--semantic assets/deai-tone/semantic.json]  # ④ 复测 article.md + 前后对比报告 → assets/deai-tone/report.md|html、after.json
```

- `deai_tone.py` 只读 `article.md`，从不改写正文；改写由模型在收到用户回复后按 `skills/lieflat-less-ai-tone/SKILL.md` 进行。检测前会把独立图片行、分隔线、`:::` 提示框标记、单行注释置空（行号不变）。
- 产物 `assets/deai-tone/`：`before.md` / `before.json`（改前快照，下次普通检测会覆盖）、`candidates.json`、`semantic.json`、`semantic-summary.md`、`after.json`、`report.md` / `report.html`。
- 口径边界：`validate.py` 的 `deai-comma-ratio` 等是朱雀口径的本地预检（写作阶段生效）；三层去 AI 味是实测白名单，C 级句长分布只报告不追目标值，H 级只人审，X 级永不改（序数词小标题、「这意味着」、空转句引列表、概括替代、漂亮词黑名单等）。两者冲突时以风格档案 / 用户要求为准，并在改前报告里写明。需按朱雀检测结果逐段改时再走备选的 `skills/zhuque-deai-loop/`。

### 工作流状态

- `meta.workflow_state` 单向推进：`created → material_collected → brief_ready → draft_written → validated → assets_planned → assets_applied → built → reviewed → published`；`meta.state_history` 留最近 20 条（`from/to/at`）。
- 状态是提示不是锁：`build.py` / `make_assets.py` / `publish.py` 前置不足时打印 `[提示]`，确认无遗漏可加 `--force` 跳过。
- `validate.py` 通过后写 `validated`（并记 `workflow_article_sha`）；之后改动正文再跑 `validate.py` 会提示并退回 `draft_written`。`intake.py` 完成后到 `brief_ready`。

## 3. 封面与配图

### 素材图优先

- `intake.py` 会把素材正文里能解析的图片下载到 `assets/source/`，结果写入 `sources/images.json`。
- 能对应封面或章节的图直接引用：`![说明](assets/source/文件名 "来源")`；封面可从素材图裁成 2.35:1。
- 素材没有可用图、图和章节对不上，或作者明确要求插画时，才生成缺图。生成图不重复表达同一素材内容。

### code 路径（默认，纯代码，只补缺图）

```bash
python scripts/make_assets.py --dir <workspace>            # 封面 + 配图方案/暂存图/审阅页
# 或单独：
python scripts/make_cover.py --dir <workspace> --sub "关键词一 · 关键词二 · 关键词三"
# 封面副信息默认取文章小标题关键词（--sub 可覆盖，meta.cover_sub 可预设）；
# 角标/英文眉标/水印默认隐藏，只有显式传 --badge/--kicker/--wm 才显示
python scripts/illustrate.py --dir <workspace>             # 只生成方案，不改 article.md
# 查看 <workspace>/assets/figure-review/review.html 和 plan.json
python scripts/illustrate.py --dir <workspace> --apply <REVISION>
```

- `plan.json` 记录 `article_sha256`、章节指纹与暂存图哈希；`--apply` 校验版本、文章未变、暂存图未损坏后才应用；写入前备份 `article.md.bak`（已存在则 `article.md.bak.2`…），并更新 `assets/sections/manifest.json`、`meta.asset_status=code_applied`。
- 封面中央 1:1 安全区：模板与纯色版按中间 1:1 排版，`make_cover.py` 同时导出 `assets/cover-square.png`（`meta.cover_square`）；手绘/插画封面提示词也要求主体与标题落中央 1:1，短文案单独记 `meta.cover_kicker`（不写进无字主视觉提示词）。
- `--force-sections` 生成重建方案；手工配图章节始终跳过。正文改动后 `validate.py` 会报 `img-stale`；重新生成方案会标为 `replace`。
- 暂存图在 `assets/figure-review/sections/`，应用后才写入 `assets/sections/sNN.png`。
- 代码配图由 `scripts/lib/section_art.py` 绘制蓝图线稿插画：右侧按章节关键词选主题图形，左侧保留节号、标题与 ≤3 条短要点，不是纯文字要点卡。

### ai 路径（仅在用户要求 AI 出图时）

```bash
python scripts/make_assets.py --dir <workspace> --mode ai
# 生成 assets/cover-prompt.md + assets/fig-plan.md + assets/style-lock.json，meta.asset_status=ai_planned
# 按 fig-plan.md 出图，存为 assets/figs/sNN-raw.png
python skills/section-illustration/scripts/apply.py --dir <workspace>   # 默认本地叠字并回填，写前备份 article.md
# 默认 text_mode=overlay：提示词是无字图，apply.py 本地 annotate 叠字（中文不会乱码）
# 可选：显式 plan.py --text-mode inline 让模型连文字一起生成 → apply.py --no-annotate
```

`ai_planned` 只表示提示词计划；`apply.py` 完成后才是 `ai_applied`（缺图则 `ai_partial`）。`make_assets --mode ai` 不会调用生图模型，也不会覆盖已有封面。

`assets/fig-plan.md`（及 `fig-plan.json`）每条含契约字段：正文插入位置 `insert_after`、用途 `purpose`、素材类型 `material`（真实截图/结构图/概念插画/场景图，概念示意须标「不是真实界面」）、建议比例 `ratio`（默认 16:9，对比类 4:3）、图注建议 `caption`、真实截图获取建议 `screenshot_hint`。默认每篇配图上限 ≤5（优先对比/步骤/结论节），超出标 `skip` 并写原因；`plan.py --max-figures N` 可调。

### 手绘/插画封面

```bash
python skills/handraw-cover/scripts/cover_prompt.py --dir <workspace>
# 出图后保存 assets/cover.png；make_assets 默认不覆盖已有封面
```

## 4. 构建预览

```bash
python scripts/build.py --dir <workspace> [--theme <id>] [--platform wechat|xiaohongshu]
```

产物：`dist/wechat.html`（全内联）、`dist/preview.html`、`dist/blocks.json`、平台草稿（小红书 `dist/xiaohongshu.txt`）。默认图片内联为 data URI（宽 1200 JPEG，缓存 `.img-cache`），`--no-inline-images` 用相对路径。`build.py` 汇总 `assets/title-candidates.md`、`assets/cover-prompt.md`、`assets/fig-plan.md` 到 `dist/prompts.md`。

- 来源清单：存在 `sources/facts.json` 或 `sources/manifest.json` 时生成 `dist/sources.md`，逐条列事实原文/出处/核验依据/查询日期；未核实与已丢弃单列；GitHub 类项目列 Star/最近提交/许可证/可商用，缺失写「未核实」。
- 打包下载：`dist/article.zip`，含 `article.md`、`article.html`（即平台产物）、`image-prompts.md`（即 `dist/prompts.md`）、`sources.md`、`review.md` 与 `assets/figs|sections|source` 下配图（保留工作区相对路径）；有 `assets/deai-tone/report.md` / `semantic-summary.md` 时另附 `deai-tone-report.md` / `deai-tone-semantic-summary.md`。

## 4.5 附加物料（按需）

```bash
# 开头横幅 1246×220（纯代码 SVG；自动从 H1 与二级标题提炼）
python skills/opening-banner/scripts/banner_svg.py --dir <workspace>
#   → assets/banner.svg · banner.html · banner-spec.json
#   --title "主标题" --subtitle "副题" --keyword "词" --palette olive|ink|blue|warm --no-anim

# 公众号动画卡片（SMIL，8 种版式；先写 cards.md，格式见 skills/wechat-svg-cards/SKILL.md）
python skills/wechat-svg-cards/scripts/layout.py cards.md --out out

# 一稿多发：blocks 素材包（b_1… 编号，给 source 引用）
python skills/repurpose-thread/scripts/thread_pack.py --dir <workspace>   # → assets/thread-pack.md

# 小红书图文卡片：xhs-plan.json → dist/xhs/cards.html + card-01..NN.html（1080×1440）
python scripts/xhs_cards.py --dir <workspace> [--theme auto|editorial|notebook|techbrief|infographic|paper] [--png]
python scripts/xhs_cards.py --dir <workspace> --init   # 没有方案时生成初稿（按 repurpose-xhs 再改）

# 一稿多平台相似度：母稿 article.md vs 派生稿（xhs-plan / 串推 / assets/repurpose-*.{json,md,txt}），≥0.6 提示改写
python scripts/similarity.py --dir <workspace> [--limit 0.6] [--json]

# 朱雀流程（备选，默认不用；用户明确要求或贴检测结果时才走）：本地句法指纹体检 / 检测纯文本导出
python skills/zhuque-deai-loop/scripts/deai_scan.py --dir <workspace> [--json] [--save] [--emit-text assets/zhuque-text.txt]
```

- 开头横幅 / 动画卡片 / 一稿多发方案都**不改写 article.md**，不动 `meta.json`。
- 动画卡片一篇最多 3 张、同一节最多 1 张；`svg-phone` 是示意不是截图，第一行写「按 XX 演示」。
- 一稿多发的 JSON 约定见 `skills/repurpose-thread/SKILL.md`（串推）与 `skills/repurpose-xhs/SKILL.md`（小红书图文方案）。
- 小红书图文卡片读 `assets/xhs-plan.json`，输出 `dist/xhs/cards.html` 审阅页 + `card-NN.html`（单页 1080×1440）+ `manifest.json`；5 套主题由 `--theme` 或 `artDirection.genre` 决定；`--png` 需可选依赖 Playwright。平台为 `xiaohongshu` 时 `validate.py` 会顺带体检 `assets/xhs-plan.json`（`xhs-plan-*` 项）。`validate.py` 有 workspace 时还会对比母稿与派生稿相似度（`repurpose-similarity`，≥0.6 提示改写）。
- 朱雀逐段改写闭环是**备选能力，默认不使用**；只在用户明确要求或贴出检测报告时才走。但句法指纹预检已并入 `validate.py`（`deai-comma-ratio` / `deai-colon` / `deai-dunhao`），写作时就要避开碎短句急停、叙述冒号和顿号清单，不要等报告回来再返工。三层去 AI 味走 `scripts/deai_tone.py`（见 §2「三层去 AI 味」），两者是不同口径，冲突时以风格档案与用户要求为准。

## 5. 推送微信草稿箱（两步）

```bash
python scripts/publish.py --dir <workspace> [--theme <id>] [--digest "..."] [--cover <path>] [--new-draft] [--no-comment] [--appid ... --appsecret ...]
# 读 <workspace>/dist/publish-review.html / publish-review.json，取得 revision
python scripts/publish.py --dir <workspace> --confirm <revision> [与审阅一致参数]
```

- 审阅：校验图片路径、复制文章/图片/封面/主题到 `dist/.publish-review/`，写 `publish-review.json` 与 `.html`；**不调用微信接口**。`--dir` 必填。
- 审阅记录绑定 article/图片/封面/主题/风格/标题/作者/摘要/草稿动作/media_id/质检结果/`--force`。确认时重算当前状态，任何输入变化或快照损坏都拒绝并提示重新审阅。
- `--force` 需审阅与确认都带，且仅在质检有 error 时生效并写入 `draft_push_forced`。确认时 `--theme/--digest/--cover/--new-draft/--no-comment` 若传入必须与审阅一致；appid 必须与审阅一致。确认推送使用快照，不用中途变化的工作区文件。
- 推送成功更新 `meta.status=draft_pushed`、`draft_media_id`、`draft_pushed_at`、`draft_push_forced`、`draft_review_revision`、`draft_theme`；不会自动群发。
- `access_token` 本地缓存在 `.cache/wechat_token.json`（过期前 5 分钟失效）；请求超时/5xx 与 errcode `-1/45009/45011` 自动重试 3 次（指数退避）。

## 6. 历史与目录

```bash
python scripts/history.py [--style <id>] [--platform wechat|xiaohongshu] [--state <阶段>] [--limit 20]
```

- 列表含 时间 / 状态 / 工作流阶段 / 平台 / 风格 / 标题；`--state` 可选 `draft_written`、`validated`、`built`、`published` 等；老工作区没有 `workflow_state` 时显示 `-`。

```
workspace/<YYYYMMDD-HHMM>-<slug>/
  article.md  meta.json  brief.md  sources/  assets/  dist/
```

- `assets/figure-review/`：code 配图方案与暂存图；`assets/sections/manifest.json`：章节指纹；`article.md.bak*`：应用配图/修复前备份；`assets/deai-tone/`：三层去 AI 味的快照、候选、语义判读汇总与前后对比报告。
- `dist/`：`preview.html`、`wechat.html`、`xiaohongshu.txt`、`blocks.json`、`prompts.md`、`publish-review.html/json`；`dist/xhs/cards.html` + `card-NN.html` + `manifest.json`（小红书图文卡片）。

## 7. 出问题时

- 缺中文字体：安装 Noto/思源/文泉驿/苹方/雅黑，或设置 `XY_FONT_PATH`；代码配图不会静默画方块。
- 封面模板渲染失败：会打印原因并回退纯色；`make_cover.py --plain` 强制纯色。
- 微信 40164：把运行机公网 IP 加入公众号 IP 白名单；40001 等 API 错误会原样提示。
- 确认推送提示「审阅版本已过期」：重新运行不带 `--confirm` 的审阅命令并再次检查预览。
