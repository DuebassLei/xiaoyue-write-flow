---
name: xiaoyue-write-flow
description: 面向自媒体图文创作的写作与排版流水线。当用户要写公众号/小红书图文、给选题或链接要求查资料并原创重写（洗稿）、把一段话或文件整理成文章、Markdown 转公众号排版、切换排版主题、生成可预览且可一键复制格式的成品、自动生成封面、把文章推送微信草稿箱、或规划漫图（多格插画）配图时使用。支持写作风格约束与风格蒸馏、按『时间+标题』归档、公众号通道开箱可用、发布前质检门禁、小红书通道预留。
---

# xiaoyue-write-flow · 自媒体图文创作流水线

一个**可被其他智能体安装复用**的自媒体写作技能：把「灵感 → 成稿 → 排版 → 预览 → 发布」串成稳定链路。
核心理念：**内容与样式解耦、平台以适配器扩展、产物按文章归档、预览即成品**。

## 何时使用

- 用户要写公众号 / 小红书 **图文**，或把 Markdown 变成可直接粘贴的公众号排版；
- 用户给 **一个选题 / 一段话 / 一个链接**，要求查资料、洗稿并写成原创文章；
- 需要 **切换多套排版主题**、生成 **浏览器预览 + 一键复制格式**；
- 需要 **新增或校验排版主题**（微信排版主题开发规范门禁）；
- 需要 **自动生成封面**、把文章 **推送微信草稿箱**（而非自动群发）、或 **发布前质检拦截**；
- 需要规划 **漫图 / 多格插画** 的配图方案（默认产出提示词，不擅自生图）；
- 需要 **统一多篇文章的写作风格**（人设 / 句式节奏 / 开头结尾 / 语气），并希望质检时能拦下来；
- 需要 **从某个作者/公众号的历史文章蒸馏写作风格**，变成可复用的风格包；
- 需要 **可扩展** 的写作流水线骨架（后续接更多平台/主题/风格）。

## 能力概览

| 能力 | 现状 | 入口 |
| :--- | :--- | :--- |
| Markdown 写作 → 平台排版 | ✅ 已实现 | `build.py` |
| 多套排版主题（数据化，可扩展） | ✅ 内置 11 套（含手账便签） | `references/themes/` |
| 排版主题开发规范校验（新增主题门禁） | ✅ 子技能 | `skills/wechat-theme-spec/` |
| 写作风格约束（人设/节奏/结构/语气） | ✅ 内置 6 套（小钥本人 / 公众号信息型 / 小红书口语笔记 / 活人感写作 / AI 唠嗑体 / 科技教程），随文章归档 | `references/styles/` |
| 文章风格蒸馏（语料 → style.json + DNA） | ✅ 子技能 | `skills/style-distiller/` |
| 成稿去 AI 味（白名单规则清理，最后一道工序） | ✅ 子技能 | `skills/lieflat-less-ai-tone/` |
| 标题生成与体检（六范式 + 机检） | ✅ 子技能 | `skills/title-craft/` |
| 手绘风封面提示词（隐喻 + 双语） | ✅ 子技能 | `skills/handraw-cover/` |
| 浏览器交互预览 + 复制富文本 / 复制 Markdown | ✅ 已实现 | `dist/preview.html` |
| 推送微信公众号草稿箱 | ✅ 已实现 | `publish.py` |
| 文章质检（标题/字数/违禁词/结构） | ✅ 已实现 | `validate.py` |
| 素材入库（选题/文本/链接 → 简报） | ✅ 已实现 | `intake.py` |
| 热点选题（多平台热榜 → 过滤/合并/撞题 → 入库） | ✅ 已实现 | `hot_topics.py` + `lib/hot.py` |
| 自动修复（标点/空 alt/超长段） | ✅ 已实现 | `validate.py --fix` |
| 保存即质检 + 构建 | ✅ 已实现 | `watch.py` |
| 封面自动生成（2.35:1，editorial-blue 模板，失败回退纯色版） | ✅ 已实现 | `make_cover.py` |
| 章节插画（AI 连文字一起生成，`--mode ai`；中文差时才叠字回退） | ✅ 已实现 | `skills/section-illustration/` |
| 章节文字卡（默认代码配图，不调用生图模型） | ✅ 已实现 | `illustrate.py` |
| 封面 + 配图一键生成（默认 code，可 `--mode ai`） | ✅ 已实现 | `make_assets.py` |
| 发布前质检门禁 | ✅ 已实现（`--force` 可跳过） | `publish.py` |
| 历史文章与状态 | ✅ 已实现 | `history.py` |
| 按『时间 + 标题』归档 | ✅ 已实现 | `new_article.py` |
| 小红书格式化草稿 | 🟡 仅格式化，发布预留 | `dist/xiaohongshu.txt` |
| 小红书发布 / 图文卡片生成 | ⬜ 预留通道 | 适配器接口已就位 |

## 标准工作流

0. **（可选）先蒸馏一套风格**：把目标作者的 N 篇文章放进 `corpus/<id>/`
   ```bash
   python skills/style-distiller/scripts/distill_style.py --corpus corpus/<id> --id <id> --name "作者名"
   ```
   产物写入 `styles/<id>/`：`style.json`（可直接被 `--style` 引用）、`baseline-report.md`、`samples.md`、`DNA.md`（含待补清单）；`_meta/index.md` 与分层产物 `00-INDEX` / `01`–`06` 按需补齐。
1. **建工作区**（两种入口，任选其一）
   - 用户没有想好选题时，先看热点：`python scripts/hot_topics.py`（`--keywords` 过滤、`--pick N` 直接入库、`--json` 给智能体消费）
   - 只有选题 / 一段话 / 链接 / 本地文件：先做素材入库
     ```bash
     python scripts/intake.py --topic "选题"            # 或 --text / --url / --file
     ```
     自动抓正文（失败会提示改用粘贴）、推荐风格与主题，生成 `brief.md`（读者/主张/待核事实/原创角度/结构草案/去重提示）和 `sources/`。
   - 标题与素材已确定：直接建区，风格一并归档
     ```bash
     python scripts/new_article.py --title "文章标题" --platform wechat --theme ink-minimal --style xiaoyue
     ```
   风格 id 见 `references/styles/index.json`，缺省用其中的 `default`；写入 `meta.json`，后续写作与质检都以它为准。
2. **写作**：编辑 `<workspace>/article.md`。若已有 `brief.md`，先补全读者、原创角度与事实核验，再按 brief 的结构草案写；原创重写不逐句替换原文（连续 20 字不重合，至少补 3 条新事实）。标题没把握时，按 `skills/title-craft/SKILL.md` 的六范式出 6–8 个候选，用 `python skills/title-craft/scripts/check_title.py --dir <workspace>` 体检，选定后更新正文 H1，构建和推送会同步 `meta.title`；候选用 `--save` 留档到 `assets/title-candidates.md`（至少 5 条），最终会汇总进 `dist/prompts.md`。常用语法：
   - 结构：`#`/`##`/`###` 标题、`-`/`1.` 列表、`---` 分隔线、`> 引用`；
   - 图片：`![alt](assets/x.jpg "题注")`；
   - 行内：`**粗体**`、`` `代码` ``、`*斜体*`、`==高亮==`（马克笔底色）、`++下划线++`（虚线重点）、`[文字](链接)`；
   - 提示框：`::: tip` 区块，或引用式 `> [!TIP]` / `> [!NOTE]` / `> [!WARN]` / `> [!TLDR]`（省流版）/ `> [!SUCCESS]`；
   - 金句卡：`> [!QUOTE]` + 一行金句，渲染为大号强调卡片（可选，不默认要求）；
   - 强调密度：每个有正文的 `##` 小节至少 1 处 `**加粗**` 或 `==高亮==`（列表项内也算），强调只落在判断句和关键数字上，不整段加粗、不连续堆叠；各风格的 emphasis 配方见 `references/styles/*.json`，`validate.py` 用 `emphasis-section` 提示缺强调的小节；
   - 代码/提示词：围栏 ` ```lang `（`lang=prompt` 渲染为带「复制提示词」按钮的提示词卡片，其余渲染为深色代码块）。
   - **成稿后（可选）去 AI 味**：蒸馏解决「像不像这个作者」，AI 味是「像不像机器写的」，按
     `skills/lieflat-less-ai-tone/SKILL.md` 的白名单规则检测并最小改写；有蒸馏风格时先读
     `styles/<id>/DNA.md`，冲突以蒸馏产物为准。改完跑 `validate.py` 复测。
3. **质检与自动修复**
   ```bash
   python scripts/validate.py                   # 通用 + 风格 + 人味基线
   python scripts/validate.py --fix             # 自动修复标点/行尾空格/空 alt/超长段
   python scripts/validate.py --fix --dry-run   # 只看 diff，不写文件
   python scripts/watch.py                      # 监听 article.md，保存即质检 + 构建
   ```
   `error` 级阻断推送，`warn/info` 为建议；`style-*` 为风格偏离，`emphasis-section` / `emphasis-body` 提示缺加粗/高亮（不要求金句卡）。`--fix` 只改规则确定的问题（断句、标点），长句只给建议；改前自动备份 `article.md.bak`。
4. **生成封面与章节插画，再构建预览（两条路径，默认纯代码）**
   ```bash
   python scripts/make_assets.py              # 默认 --mode code：纯代码绘制，不调用生图模型
   python scripts/make_assets.py --mode ai    # 生图模型按提示词出图，全篇统一风格锁
   python scripts/build.py            # 默认最新一篇；也可 --dir 指定
   ```
   `--theme` / `--platform` 只对本次构建生效，不写回 `meta.json`，不会改变后续发布目标。
   - `--mode code`（默认）：封面 `make_cover.py`（editorial-blue 模板，失败回退纯色版）+ 章节配图 `illustrate.py`（蓝线手绘风要点卡），全程不调用生图模型。模板渲染需要可选依赖 `playwright`，未安装时会打印提示并回退，不静默；代码配图需要中文字体，找不到会报错退出。
   - `--mode ai`：封面提示词 `assets/cover-prompt.md` + 章节插画计划 `assets/fig-plan.md`。标题/小注已写进提示词，按提示词用生图模型出图时**连文字一起生成**，存为 `assets/figs/sNN-raw.png`，再跑 `python skills/section-illustration/scripts/apply.py --dir <workspace>` 插入正文（默认不叠字）。只有生图模型中文支持不好时才回退：`plan.py --text-mode overlay` 出无字图 → `apply.py --annotate` 本地叠字。
   - 统一风格：AI 路径的封面与全部章节提示词共用 `assets/style-lock.json` 的同一段 `prompt_suffix`，全篇一张风格锁；改画风只改锁文件，不要逐条改提示词。
   - 模式会记入 `meta.asset_mode`，下次省略 `--mode` 时沿用（从未指定时默认 `code`）。
   - 已有人工配图的章节会跳过；`illustrate.py` 默认会改写 `article.md`（章节末尾插入/替换 `assets/sections/sNN.png` 引用，原稿不自动备份），`--force-sections` 只重建脚本生成的图，不会覆盖人工配图。产物见 `<workspace>/dist/`：`preview.html`、`wechat.html`、`blocks.json`。
   - 物料留档：`build.py` 会把 `assets/title-candidates.md`（备选标题）、`assets/cover-prompt.md`（封面提示词）、`assets/fig-plan.md`（配图提示词）汇总进 `dist/prompts.md`，最终产物里就能直接翻。缺哪份就在里面标注生成命令。
   - 图片默认内联成 data URI（缩到宽 1200 的 JPEG 并缓存到 `dist/.img-cache/`）：这样 `preview.html` 用 file:// 直接打开也能看图，「复制排版」粘贴到公众号时图片跟着内容一起过去。需要旧行为（相对路径）时加 `--no-inline-images`。
5. **自定义封面（可选）**
   - 本地排版封面：`python scripts/make_cover.py`（2.35:1，默认走 `skills/cover-templates/editorial-blue/` 蓝图编辑体模板，Playwright 渲染；标题按「：｜-」等分隔符自动拆成蓝/黑两行，副信息取风格 label，水印默认隐藏，写入 `meta.cover`）。Playwright 是可选依赖（`pip install -r requirements-optional.txt && python -m playwright install chromium`），未装或模板渲染失败时会打印原因并回退按主题配色的纯色版；`--plain` 强制纯色版，`--brand`/`--art docs|portrait|map`/`--sub`/`--kicker` 可自定义。
   - 手绘/插画风：先生成提示词，再出图
     ```bash
     python skills/handraw-cover/scripts/cover_prompt.py --dir <workspace>
     ```
     提示词写入 `assets/cover-prompt.md`；出图后存为 `assets/cover.png` 即可被 build/publish 使用。`make_assets.py` 默认不覆盖已有封面。
6. **推送草稿箱**（需配置凭证；推送前自动跑质检，error 默认拦截）
   ```bash
   python scripts/publish.py                    # 没传封面时自动用/生成 assets/cover.png
   python scripts/publish.py --force            # 质检有 error 仍推送，并记录强制推送
   python scripts/publish.py --new-draft        # 不覆盖已有草稿，另建一份
   ```
   同一篇文章默认更新已有草稿。推送不会自动群发；到公众号后台预览后手动发布。
7. **查看历史**
   ```bash
   python scripts/history.py
   ```

## 目录结构

```
xiaoyue-write-flow/
├── SKILL.md                 # 本文件（技能入口）
├── README.md                # 安装与使用说明
├── config.example.json      # 凭证与默认配置样例（复制为 config.json）
├── scripts/
│   ├── new_article.py       # 建文章工作区（时间+标题）
│   ├── build.py             # 渲染平台 HTML + 交互预览
│   ├── validate.py          # 文章质检（--fix 自动修复）
│   ├── watch.py             # 监听保存，自动质检 + 构建
│   ├── make_cover.py        # 自动生成 2.35:1 封面（editorial-blue 模板，失败回退纯色版）
│   ├── publish.py           # 发布（微信草稿箱，含质检门禁）
│   ├── history.py           # 历史文章与发布状态
│   ├── theme_manager.py     # 主题列表/查看/校验
│   ├── style_manager.py     # 风格列表/查看/校验（内置 + 蒸馏）
│   └── lib/                 # workspace / markdown / renderer / theme / style / validators / platforms
├── skills/
│   ├── style-distiller/     # 子技能：写作风格蒸馏（自包含，可单独安装）
│   │   ├── SKILL.md
│   │   ├── references/      # 蒸馏方法论（六层 / 人味指纹 / 防火墙 / 节拍 / 排版）
│   │   ├── templates/dna/   # 风格档案模板（语言/结构/排版/视角/禁区/防火墙）
│   │   └── scripts/         # distill_metrics.py / distill_style.py
│   ├── lieflat-less-ai-tone/ # 子技能：成稿去 AI 味（白名单规则，改编自 lieflat-less-ai-tone，CC BY-NC 4.0）
│   │   └── SKILL.md
│   ├── title-craft/         # 子技能：标题生成与体检（改编自 lengyi-title，MIT）
│   │   ├── SKILL.md
│   │   ├── references/      # lexicon.md 词库 / corpus.md 50 条语料
│   │   └── scripts/         # check_title.py 标题体检
│   ├── handraw-cover/       # 子技能：手绘风封面提示词（参考 handraw-style）
│   │   ├── SKILL.md
│   │   ├── references/      # 封面流程 / 风格色号索引 / 双语模板
│   │   └── scripts/         # cover_prompt.py
│   ├── cover-templates/     # 封面模板（editorial-blue 蓝图编辑体，code 路径默认）
│   │   └── editorial-blue/  # cover.html + render.py（Playwright 渲染 2.35:1）
│   └── wechat-theme-spec/   # 子技能：微信排版主题开发规范校验（新增主题门禁）
│       ├── SKILL.md
│       ├── references/      # wechat-theme-spec.md 规则汇总 + 来源
│       └── scripts/         # check_theme_spec.py 主题规范校验
├── styles/                  # 蒸馏风格产物：<id>/style.json + 基线/样本/DNA
├── corpus/                  # 蒸馏语料（gitignore）
├── references/
│   ├── writing_playbook.md  # 写作方法论（人设/节奏/开头结尾范式）
│   ├── visual_guide.md      # 配图/漫图指南
│   ├── platforms/           # 平台规范（wechat / xiaohongshu）
│   ├── styles/              # 内置风格包（JSON，数据化）
│   └── themes/              # 排版主题（JSON，数据化）
└── templates/               # article.md 模板 + preview 交互页模板
```

## 扩展一套写作风格

1. 复制 `references/styles/xiaoyue.json` 为 `<你的风格id>.json`，改 `person/rhythm/structure/tone/lexicon`；
2. 在 `references/styles/index.json` 的 `styles` 数组登记 `{id,label,description}`；
3. `python scripts/style_manager.py --validate` 校验；
4. 新建文章时 `--style <id>`，或质检时 `--style <id>` 临时验证。

> 风格包同时驱动写作约束与 `validate.py` 的 `style-*` 质检规则：阈值改一处，两端同时生效。

## 蒸馏一套写作风格（子技能）

不想手写风格包时，用 `skills/style-distiller/` 从历史文章蒸馏：

```bash
# 1) 语料放 corpus/<id>/（.md/.txt/.html，建议 ≥20 篇，命名 YYYY-MM-DD_类型_标题.md）
# 2) 一键蒸馏（出 style.json + 基线 + 样本 + DNA）
python skills/style-distiller/scripts/distill_style.py --corpus corpus/<id> --id <id> --name "作者名"
# 3) 建元数据 styles/<id>/_meta/index.md（体裁/题材/hook/原型，写作前按体裁挑样本）
# 4) 按 styles/<id>/DNA.md 的「待补清单」补齐结构原型/招牌句型/内容禁区
# 5) 用蒸馏风格写作
python scripts/new_article.py --title "标题" --style <id>
python scripts/validate.py
```

产物 `styles/<id>/`：

- `style.json`：机读风格包（人设/句长节奏/结构/语气/人味基线/禁用词），主流程直接消费；
- `baseline-report.md`：量化基线（句长 CV、短句占比、语气收尾率、高危词密度、具体度…）；
- `samples.md`：原文样本库（开头/过渡/举证/表态/金句/结尾/节奏突变 7 桶）；
- `_meta/index.md`：元数据索引（每篇的体裁/题材/hook/结构原型），写作前按体裁挑样本用；
- `DNA.md`：一页纸入口 + 数值→硬指令 + AI 味防火墙 + 自检清单 + 待补清单；
- `00-INDEX.md` 与 `01`–`06`：分层产物（六层：语言/结构/选题认知/视觉），按需落地，`DNA.md` 链接指过去。

蒸馏按**六层**推进（L1 语言 → L2 结构 → L3–L5 选题·素材·认知 → L6 视觉），
流程见 `skills/style-distiller/references/distill-guide.md`；每层都要「规律 + 基线 + 样本」三层齐全。

> 方法论与量化脚本改编自 **ahao-writing-dna-distiller**（MIT, © 2026 ahao）。
> 蒸多不等于蒸好：语料的价值是让基线与样本更准，不是把风格磨成平均值。

## 扩展一套排版主题

1. 复制 `references/themes/olive-green.json` 为 `<你的主题id>.json`；
2. 修改各键（`page/title/h2/p/or...` 均为 **CSS 声明字符串**）；
3. 在 `references/themes/index.json` 的 `themes` 数组登记 `{id,label,description}`；
4. `python scripts/theme_manager.py --validate` 校验结构 / 字段；
5. `python skills/wechat-theme-spec/scripts/check_theme_spec.py --theme <你的主题id>` **规范门禁：0 error 才通过**（规则见 `skills/wechat-theme-spec/SKILL.md`：文字背景禁渐变 / 不用 `!important` / `line-height` 不小于 `font-size` 等）；
6. 通过后即可在 `build.py --theme` 选用；重跑 `python scripts/export_site_themes.py` 同步站点主题，快照变了同步 `tests/test_markdown_themes.py` 的 `THEME_SNAPSHOTS`。

> 主题是**纯数据**，新增主题无需改任何渲染代码——这是与"模板写死在代码里"的关键区别。

## 微信排版主题规范校验（子技能）

`skills/wechat-theme-spec/` 把《微信公众平台编辑器插件开发规范》、wechatjs/verify-article-structure-spec、wechat-article-checker 与腾讯云踩坑实录收敛成可执行门禁：

```bash
python skills/wechat-theme-spec/scripts/check_theme_spec.py               # 全量主题核验
python skills/wechat-theme-spec/scripts/check_theme_spec.py --theme <id>  # 单套（新增主题必跑）
```

error 阻断（文字背景渐变、`!important`、`line-height` 小于 `font-size`、`height:0` 等），warn 为社区经验提醒。完整规则与来源见 `skills/wechat-theme-spec/references/wechat-theme-spec.md`。

## 扩展一个平台

在 `scripts/lib/platforms/` 新增适配器（继承 `PlatformAdapter`，实现 `format()`，按需实现 `publish()`），并在 `platforms/__init__.py` 注册即可；上层脚本无需改动。`xiaohongshu.py` 即为预留示例。

## 配置

复制 `config.example.json` 为 `config.json`，填入公众号 `appid/appsecret`。
⚠️ 需把运行机器公网 IP 加入公众号「设置与开发-基本配置-IP 白名单」，否则报 `40164`。
`config.json` 与 `workspace/` 已在 `.gitignore` 中，不会误提交。

## 创作规范

写作、配图/漫图、平台差异化要求见：
- `references/writing_playbook.md`（人设/句式节奏/开头结尾范式）
- `references/visual_guide.md`
- `references/platforms/wechat.md`、`references/platforms/xiaohongshu.md`
- `references/styles/*.json`（可执行的风格约束，写前选定、写后质检）

**配图/封面有两条路径**：默认 `make_assets.py --mode code` 纯代码绘制，不调用生图模型；需要生图时用 `--mode ai`，按提示词出图，全篇共用 `assets/style-lock.json` 的统一风格锁。用户明确要求出图才走 AI 路径。
