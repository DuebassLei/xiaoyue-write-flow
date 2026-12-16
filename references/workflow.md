# 详细工作流参考

主入口见 `SKILL.md` 的「先选路径」。本文件保存完整命令、产物与边界说明，按需读取。

## 0. 可选：风格蒸馏与热点

```bash
python skills/style-distiller/scripts/distill_style.py --corpus corpus/<id> --id <id> --name "作者名"
python scripts/hot_topics.py
python scripts/hot_topics.py --keywords "AI,公众号" --pick 3
```

- 语料放 `corpus/<id>/`（`.md/.txt/.html`，建议 ≥20 篇）；产物在 `styles/<id>/`：`style.json`、`baseline-report.md`、`samples.md`、`DNA.md`、`_meta/index.md`、`00-INDEX.md` 与 `01`–`06`。蒸馏按六层推进，详见 `skills/style-distiller/references/distill-guide.md`。
- 热点数据源为 DailyHotApi（默认公共实例，可在 `config.json` 的 `hot_topics.base_url` 改为自建）；`--pick N` 会调用 `intake.py` 入库。

## 1. 建工作区与素材入库

```bash
# 直接建区（标题/风格/主题已确定）
python scripts/new_article.py --title "文章标题" --platform wechat --theme ink-minimal --style xiaoyue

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
python scripts/flow.py --dir <workspace>            # 流程状态 + 下一步命令
python scripts/flow.py --dir <workspace> --run      # 顺序执行 validate + build（不推送）
```

- 通用检查：标题、正文非空（标题/图片/代码块不算正文；英文正文不误报）、篇幅、违禁词、AI 套话、图片 alt/存在性、长段、残留 Markdown、强调密度。`style-*` 来自风格包。
- 素材检查：`brief-incomplete`、`source-fact-*`、`source-overlap`（连续 20 字精确重合）、`source-similarity`（句子级近似改写）；配图检查：`img-stale`（`assets/sections/manifest.json` 指纹与当前章节不一致）。
- `--fix` 只修规则确定的标点、行尾空格、空 alt、超长段等，不改写内容；写前递增备份 `article.md.bak`（已存在则 `.bak.2`、`.bak.3`…，不覆盖旧备份）。
- 风格门禁：`references/styles/<id>.json` 的 `gate.block` 列出需要阻断的 `style-*` 代码，命中后升级为 error（内置风格默认阻断 `style-risk`）。
- `sources/facts.json` 校验：每条需有 `quote`/`statement`，`status` 仅限 `pending/verified/dropped`；`verified` 需有效 `checked` 与非空出处，`source_url` 若填必须是 http(s) 链接。

## 3. 封面与配图

### code 路径（默认，纯代码）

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
- `--force-sections` 生成重建方案；手工配图章节始终跳过。正文改动后 `validate.py` 会报 `img-stale`；重新生成方案会标为 `replace`。
- 暂存图在 `assets/figure-review/sections/`，应用后才写入 `assets/sections/sNN.png`。
- 代码配图由 `scripts/lib/section_art.py` 绘制蓝图线稿插画：右侧按章节关键词选主题图形，左侧保留节号、标题与 ≤3 条短要点，不是纯文字要点卡。

### ai 路径（仅在用户要求 AI 出图时）

```bash
python scripts/make_assets.py --dir <workspace> --mode ai
# 生成 assets/cover-prompt.md + assets/fig-plan.md + assets/style-lock.json，meta.asset_status=ai_planned
# 按 fig-plan.md 出图，存为 assets/figs/sNN-raw.png
python skills/section-illustration/scripts/apply.py --dir <workspace>   # 回填并备份 article.md
# 中文支持差时回退：plan.py --text-mode overlay → 出图 → apply.py --annotate
```

`ai_planned` 只表示提示词计划；`apply.py` 完成后才是 `ai_applied`（缺图则 `ai_partial`）。`make_assets --mode ai` 不会调用生图模型，也不会覆盖已有封面。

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

# 朱雀流程（备选，默认不用；用户明确要求或贴检测结果时才走）：本地句法指纹体检 / 检测纯文本导出
python skills/zhuque-deai-loop/scripts/deai_scan.py --dir <workspace> [--json] [--save] [--emit-text assets/zhuque-text.txt]
```

- 开头横幅 / 动画卡片 / 一稿多发方案都**不改写 article.md**，不动 `meta.json`。
- 动画卡片一篇最多 3 张、同一节最多 1 张；`svg-phone` 是示意不是截图，第一行写「按 XX 演示」。
- 一稿多发的 JSON 约定见 `skills/repurpose-thread/SKILL.md`（串推）与 `skills/repurpose-xhs/SKILL.md`（小红书图文方案）。
- 朱雀流程是**备选能力，默认不使用**；进入默认写作/排版/质检路径时不要主动调用。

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

## 6. 历史与目录

```bash
python scripts/history.py
```

```
workspace/<YYYYMMDD-HHMM>-<slug>/
  article.md  meta.json  brief.md  sources/  assets/  dist/
```

- `assets/figure-review/`：code 配图方案与暂存图；`assets/sections/manifest.json`：章节指纹；`article.md.bak*`：应用配图/修复前备份。
- `dist/`：`preview.html`、`wechat.html`、`xiaohongshu.txt`、`blocks.json`、`prompts.md`、`publish-review.html/json`。

## 7. 出问题时

- 缺中文字体：安装 Noto/思源/文泉驿/苹方/雅黑，或设置 `XY_FONT_PATH`；代码配图不会静默画方块。
- 封面模板渲染失败：会打印原因并回退纯色；`make_cover.py --plain` 强制纯色。
- 微信 40164：把运行机公网 IP 加入公众号 IP 白名单；40001 等 API 错误会原样提示。
- 确认推送提示「审阅版本已过期」：重新运行不带 `--confirm` 的审阅命令并再次检查预览。
