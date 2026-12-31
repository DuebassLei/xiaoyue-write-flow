<div align="center">

# xiaoyue-write-flow

**小钥写作工作流** · 面向**自媒体图文创作**的写作与排版流水线技能

把「灵感 → 成稿 → 排版 → 预览 → 发布」串成一条稳定、可扩展、可被其他智能体安装复用的链路。

[![License: MIT](https://img.shields.io/badge/license-MIT-2ea44f?style=flat-square)](LICENSE)
[![Node.js 18+](https://img.shields.io/badge/node-%E2%89%A518-339933?style=flat-square&logo=nodedotjs&logoColor=white)](package.json)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![npm v0.2.1](https://img.shields.io/badge/npm-v0.2.1-CB3837?style=flat-square&logo=npm&logoColor=white)](https://www.npmjs.com/package/xiaoyue-write-flow)

[官网](https://duebasslei.github.io/xiaoyue-write-flow/) · [个人小站](https://xiaoyueai.site/) · [GitHub](https://github.com/DuebassLei/xiaoyue-write-flow) · [在线 MD 排版工具](https://duebasslei.github.io/xiaoyue-write-flow/md-tool.html) · [作者公众号](#作者公众号)

</div>

## 目录

- [特性](#特性)
- [安装（供其他智能体 / 本地使用）](#安装供其他智能体--本地使用)
  - [通过 npm](#通过-npm)
  - [手动安装](#手动安装)
- [新手上手指南：直接复制提示词](#新手上手指南直接复制提示词)
- [快速开始](#快速开始)
- [效果预览](#效果预览)
- [目录结构](#目录结构)
- [内置主题](#内置主题)
- [主题扩展](#主题扩展)
- [风格蒸馏（子技能）](#风格蒸馏子技能)
- [风格扩展](#风格扩展)
- [平台扩展](#平台扩展)
- [本地测试](#本地测试)
- [落地页与部署](#落地页与部署)
- [说明](#说明)
- [作者公众号](#作者公众号)
- [License](#license)

## 效果预览

<table>
  <tr>
    <td align="center"><img src="site/assets/md-tool.png" alt="在线 MD 排版工具" width="420"><br><sub>在线 MD 排版工具 · Markdown 直接套主题</sub></td>
    <td align="center"><img src="landing/shots/v2/olive-green.jpg" alt="橄榄手记主题预览" width="420"><br><sub>成品预览 · olive-green 主题</sub></td>
  </tr>
</table>

## 特性

- **内容与样式解耦**：文章用 Markdown 写，排版由主题数据驱动。
- **多套可扩展主题**：内置 **11 套**排版主题（橄榄手记 / 墨白极简 / 暖纸书卷 / 手账便签 / 标准 / 杂志 / 极简 / 极客 / 质感 / 雅致 / 卡片），新增主题只需加一个 JSON（需过 `skills/wechat-theme-spec/` 规范校验门禁）；`python scripts/theme_manager.py --list` 可查看全部。
- **写作风格可约束**：内置 5 套风格包，按平台分：公众号——小钥本人写作风格 / 公众号信息型写作风格 / 人味写作风格 / 唠嗑体写作风格；小红书——小红书口语笔记写作风格。定义人设、句长、节奏、结构、语气及词表，随文章归档，`validate.py` 按风格质检并提示 `style-*` 偏离项。
- **风格可蒸馏**：给一批历史文章，子技能 `skills/style-distiller/` 按六层（语言 / 结构 / 选题素材认知 / 视觉）蒸馏出机读 `style.json` + 量化基线 + 原文样本 + 元数据索引 + AI 味防火墙 DNA。
- **成稿可去 AI 味（三层）**：子技能 `skills/lieflat-less-ai-tone/`（规则/脚本/实测来自上游 lieflat-less-ai-tone，CC BY-NC 4.0）分三层——脚本层出分级报告（A 机械改 / B 建议改 / C 只报告 / H 人审 / X 已否决 / F 指纹），语义层按封闭判据判同义重命名 / 衔接连环 / 结论冒号 / 同构三连，人审区留给比喻与拟人；先出改前报告、**等用户回复再按白名单最小改写**，改完复测出前后对比报告。入口 `python scripts/deai_tone.py --dir <workspace>`；规则外的句子逐字保留，与蒸馏产物冲突时以蒸馏档案为准。
- **朱雀流程（备选，默认不用）**：子技能 `skills/zhuque-deai-loop/` 拿到朱雀检测结果后按标红片段逐段改写（句法四刀 + 四分支停手状态机）；配套 `skills/zhuque-deai-loop/scripts/deai_scan.py` 做本地句法指纹体检（逗句比 / 冒号密度 / 直角引号 / 顿号 / 短句急停）并导出统一口径的检测纯文本。逐段改写闭环默认不加载、不调用，只在用户明确要求或贴出检测报告时使用；同一套指纹的轻量预检已并入 `validate.py`（`deai-*`），写作阶段就拦截碎短句急停、叙述冒号和顿号清单。
- **开头横幅**：子技能 `skills/opening-banner/` 用纯代码 SVG 生成 1246×220 文首横幅（自动从标题与二级标题提炼主副题和关键词），产出 `assets/banner.svg` / `banner.html` / `banner-spec.json`，不调用生图模型。
- **公众号动画卡片**：子技能 `skills/wechat-svg-cards/` 产出可直接粘贴公众号的 SMIL 动画 SVG 卡片（概念 / 步骤 / 拆解 / 对比 / 表格 / 柱状 / 时间线 / 手机演示 8 种），`layout.py cards.md --out out` 一条命令出复制页。
- **一稿多发**：`skills/repurpose-thread/` 把母稿拆成即刻 / X 串推（带 blocks 来源 id 的 `thread_pack.py` 素材包）；`skills/repurpose-xhs/` 给小红书图文的视觉方向与 5–8 页卡片方案，`scripts/xhs_cards.py` 把 `assets/xhs-plan.json` 渲染成 1080×1440 图文卡片（5 套主题）；`scripts/similarity.py` 对比母稿与派生稿相似度（≥0.6 提示改写）。
- **预览即成品**：`build.py` 生成浏览器交互预览，支持实时切主题、明暗模式、设备宽度、**复制富文本**（直接粘进公众号编辑器保留格式）与**复制 Markdown 原文**。
- **素材入库与核验**：`intake.py` 支持多个 `--url` / `--file`，每个来源独立存档到 `sources/` 并生成 `manifest.json`；事实抽成 `sources/facts.json` 逐条核验（`verified` 需 `checked` 依据、`dropped` 表示不采用），`brief.md` 未填完或事实待核会阻断质检；未放入引用块的连续 20 字原文重合会提示 `source-overlap`。
- **封面与配图两条路**：`make_assets.py` 默认 `--mode code` 纯代码绘制（不调用生图模型：editorial-blue 模板封面 + 蓝图线稿风章节插画方案（每节一张：左侧节号/标题/≤3 条短要点，右侧按章节关键词画主题线稿，不是整张文字卡）；封面副信息取文章关键词，角标/眉标/水印默认隐藏）；配图先生成方案与审阅预览，不改写正文，确认后 `illustrate.py --apply <REVISION>` 才写入并先备份原稿；正文改动后旧图会提示 `img-stale`。`--mode ai` 只生成提示词计划（封面与全部章节共用 `assets/style-lock.json` 同一把风格锁），出图并 `apply.py` 回填后才算配图完成，回填同样先备份。封面已存在不覆盖；未装可选依赖 `playwright` 或模板渲染失败时打印原因并回退纯色版；代码配图找不到中文字体会报错退出，不会静默画方块。
- **公众号草稿箱两段式推送**：`publish.py --dir <工作区>` 先生成本地审阅预览/快照（不调用微信 API），确认目标、主题、新建或更新动作后，`--confirm <revision>` 只推送审阅过的同一版本；输入变化会拒绝并提示重新审阅，不自动群发。
- **小红书：文本草稿 + 图文卡片**：`build.py --platform xiaohongshu` 出格式化草稿（图片仅占位、话题待填）；`scripts/xhs_cards.py` 按 `assets/xhs-plan.json` 出 1080×1440 图文卡片（`dist/xhs/cards.html`，5 套主题，可选 `--png`）；发布仍为预留通道。
- **按『时间 + 标题』归档**：每篇文章独立目录，素材与产物不混乱。
- **工作流状态可追溯**：`meta.workflow_state` 记录文章所处阶段（created → material_collected → brief_ready → draft_written → validated → assets_planned → assets_applied → built → reviewed → published），`state_history` 留最近 20 条；状态只是提示不是锁，前置不足可加 `--force` 跳过；`history.py --style/--platform/--state --limit` 可筛选历史。
- **工程化分层**：平台 = 适配器，主题 = 数据，渲染 = 单一渲染器，易维护、易扩展。

## 安装（供其他智能体 / 本地使用）

### 通过 npm

```bash
npx xiaoyue-write-flow install                    # 默认装到 ~/.agents/skills
npx xiaoyue-write-flow install --target trae      # trae / claude / codex / cursor
npx xiaoyue-write-flow install --dir <目录>       # 自定义目录
npx xiaoyue-write-flow install --dry-run          # 只看安装位置
npx xiaoyue-write-flow doctor                     # 检查 Python 与依赖
```

各目标目录：`agents` → `~/.agents/skills`（默认），`trae` → `~/.trae-cn/skills`，`claude` → `~/.claude/skills`，`codex` → `~/.codex/skills`，`cursor` → `~/.cursor/skills`。优先级为 `--dir` > `--target` > `AGENT_SKILLS_DIR` > 默认 `agents`。

安装后按提示执行 `pip install -r <技能目录>/requirements.txt`，再把 `config.example.json` 复制为 `config.json`。

可选增强依赖（不装也能用，editorial-blue 模板封面会回退纯色版）：

```bash
pip install -r requirements-optional.txt        # playwright
python -m playwright install chromium           # 本机已有 Chrome/Chromium 时可跳过
```

代码配图需要系统中文字体；Linux 建议 `sudo apt-get install -y fonts-noto-cjk`（macOS/Windows 一般自带苹方/雅黑）。找不到时封面与章节配图会报错退出，而不是输出方块图。

### 手动安装

1. 将本仓库目录整体放入目标智能体的 skills 目录（如 Codex/Claude Code 的 `skills/xiaoyue-write-flow`）。
2. 安装依赖：
   ```bash
   pip install -r requirements.txt
   ```
3. 复制配置并填写公众号凭证：
   ```bash
   copy config.example.json config.json   # Windows
   # cp config.example.json config.json   # macOS/Linux
   ```
4. 运行环境：Python 3.9+。微信署名优先取文章的 `author`，其次是 `platforms.wechat.default_author`、全局 `default_author`。

技能入口为 `SKILL.md`，智能体据此识别触发条件与工作流。

## 新手上手指南：直接复制提示词

不会写代码也可以使用。先选择适合自己的入口：

- **只想给现成文章排版**：打开[在线 MD 排版工具](https://duebasslei.github.io/xiaoyue-write-flow/md-tool.html)，无需安装技能。粘贴 Markdown → 选择主题 → 查看预览 → 点击「复制排版」→ 粘贴到公众号编辑器。图片请使用可公开访问的链接；粘贴后检查图片和格式。
- **想让 AI 帮忙写作、质检或生成预览**：先按上面的[安装说明](#安装供其他智能体--本地使用)安装到你使用的智能体，并完成 Python 依赖安装。然后在支持该技能的智能体对话中发送下面的提示词。首次使用时可明确说「请使用 xiaoyue-write-flow 技能」，并让智能体先确认技能和依赖可用。

> **先认清几个词**：Markdown 是用 `#`、`**` 等符号标记标题和重点的纯文本；**写作风格**决定语气和表达，**排版主题**决定文章的视觉样式；**预览**用于检查，不等于发布；**草稿箱**也不是公开发表。

### 场景一：只有一个选题，写一篇公众号文章

把方括号中的内容替换成自己的要求，再发给已安装技能的智能体：

```text
请使用 xiaoyue-write-flow 技能，帮我完成一篇公众号文章。

选题：[例如：普通人如何用 AI 整理会议记录]
目标读者：[例如：没有技术背景的职场新人]
文章目的：[例如：让读者学会一个能马上使用的方法]
写作风格：[例如：human-voice，通俗自然，少用术语]
排版主题：[例如：olive-green 橄榄手记]
篇幅：[例如：1500 字左右]
已知素材：[粘贴笔记；没有就写“暂无”]

请先确认读者和文章角度；涉及事实、数据或产品功能时核对来源，不确定的内容请标明，不要编造。
先给我至少 5 个经过标题检查的候选标题，等我选择后再确定文章标题。
写完后按所选风格质检，生成可打开的排版预览，并告诉我文章目录和预览文件位置。
封面和章节配图先给方案，不要擅自调用生图服务；不要推送或发布。
```

收到预览后，打开智能体给出的 `workspace/<文章目录>/dist/preview.html`，检查正文、主题和图片，再点击「复制排版」粘贴到公众号后台。文件中的 `<文章目录>` 是占位符，实际目录以智能体返回的路径为准。

### 场景二：已有文章，只想排版

```text
请使用 xiaoyue-write-flow 技能，把我提供的文章排版成公众号图文。

文章来源：[粘贴全文，或提供本地文件路径]
排版主题：ink-minimal（墨白极简）
写作风格：xiaoyue

请保留原文观点和事实，不要擅自改写；如发现错别字或表达问题，先列出来让我决定。
完成后生成预览，告诉我预览文件路径，并说明如何复制排版。不要推送或发布。
```

只需要快速粘贴排版时，也可以直接使用上面的在线工具，不必安装技能。

### 场景三：根据链接或资料整理原创文章

```text
请使用 xiaoyue-write-flow 技能，根据以下资料整理一篇公众号文章。

参考资料：[粘贴链接，或填写本地文件路径]
目标读者：[读者是谁]
我的角度：[想解决什么问题、想表达什么观点]
写作风格：human-voice
排版主题：warm-paper（暖纸书卷）

请先整理素材与来源，核实关键事实，打不开的链接或无法确认的信息明确告诉我。
不要逐句改写原文；请结合我的角度重新组织内容，引用和事实注明来源。
给我至少 5 个经过标题检查的候选标题，等我选择；完成正文后做风格质检并生成预览。
不要编造事实，不要直接推送或发布。
```

### 场景四：换主题或调整文章

```text
请使用 xiaoyue-write-flow 技能，继续处理这篇文章：[文章工作区路径]。
请把排版主题改为 magazine（杂志），保留正文内容，重新构建预览，并告诉我新的预览路径。
如果正文或图片发生变化，请提示我重新检查配图和预览；不要推送或发布。
```

### 场景五：生成封面和章节配图方案

```text
请使用 xiaoyue-write-flow 技能，为这篇文章准备封面和章节配图：[文章工作区路径]。

优先使用纯代码方案，先生成配图方案和审阅预览，不要直接修改正文，也不要覆盖已有人工配图。
请告诉我审阅文件路径，以及确认后如何应用同一版本。不要调用 AI 生图服务，除非我另行明确要求。
```

如需 AI 图片，可另行要求「先生成统一风格的封面和章节配图提示词」，确认效果后再明确要求出图。能否出图取决于当前智能体是否接入相应能力；提示词计划不等于图片已经生成。

### 场景六：确认后推送到公众号草稿箱

推送前需在本机完成公众号凭证配置，并把运行机器的公网 IP 加入公众号后台白名单。**不要把 AppSecret 或配置文件内容发到对话、截图或公开仓库。**

```text
请使用 xiaoyue-write-flow 技能，为这篇文章准备公众号草稿箱推送：[文章工作区路径]。
请先执行质检并生成本地发布审阅预览，告诉我目标公众号、主题、是新建还是更新草稿，以及审阅文件位置。
不要调用微信接口或推送；等我明确确认审阅版本后再继续。
```

检查审阅页面、文章、封面和目标账号无误后，再回复：

```text
我已审阅并确认以上目标和内容。请使用审阅版本 [填写 revision] 推送到公众号草稿箱，不要群发。
```

如果审阅后内容或配置发生变化，需要重新生成并确认审阅版本。推送成功后仍需到公众号后台检查并手动发布；遇到质检阻断，先查看并处理问题，不建议直接强制推送。

**不知道怎么选？** 第一次可以从场景一开始；只有现成文章时选场景二。小红书支持文本格式化草稿与 1080×1440 图文卡片（`scripts/xhs_cards.py`），发布尚未接入。

## 快速开始

装好技能后，不用记命令，直接说一句普通描述就能用。例如：

- 「帮我写一篇关于 AI 写作工具的公众号文章，用橄榄手记主题，写完给我看预览。」
- 「把 https://example.com/article 的内容整理成一篇公众号推文。」
- 「把 workspace/<文章目录> 的排版换成墨白极简，重新生成预览。」

智能体会读取 `SKILL.md` 选择对应路径（只排版 / 写新稿 / 生成物料 / 推草稿）。以下是手动执行命令的完整流程：

```bash
# 0)（可选）蒸馏一套风格：语料放 corpus/<id>/，产物在 styles/<id>/
python skills/style-distiller/scripts/distill_style.py --corpus corpus/xxx --id my-voice --name "作者名"

# 0b)（可选）看看当下的热点，挑一个再入库
python scripts/hot_topics.py                  # 多平台热榜 → 跨平台合并 + 历史撞题提示
python scripts/hot_topics.py --keywords "AI,公众号" --pick 3   # 过滤后把第 3 条直接入库
# 结果自动缓存 .cache/hot_topics.json；断网或接口不可用时加 --offline 读缓存
# 数据源为 DailyHotApi（默认公共实例）；不可用时自建并把地址填到 config.json 的 hot_topics.base_url

# 1) 素材入库（四选一；--url 与 --file 可重复传多个来源）
python scripts/intake.py --topic "选题"        # 或 --text "..."、--url https://... --url ...、--file x.md --file y.html
# 自动抓正文、推荐风格、生成 brief.md、sources/、sources/manifest.json、sources/facts.json
# 素材中可获取的图片下载到 assets/source/，清单见 sources/images.json；配图时优先使用
# 写作前补全 brief.md（读者/原创角度），并在 facts.json 逐条标 verified(填 checked)/dropped

# 1b) 或直接新建文章（标题与素材已确定）
python scripts/new_article.py --title "把灵感变成一套插画" --platform wechat --theme warm-paper

# 2) 编辑 workspace/<时间-标题>/article.md 后：质检（可自动修复）
python scripts/validate.py
python scripts/validate.py --fix        # 按风格修复超限标点、空 alt 与超长段，并备份原文

# 2b) 标题候选与体检（可选，子技能 skills/title-craft）
python skills/title-craft/scripts/check_title.py --dir workspace/<文章目录>

# 3) 开发时可用监听模式：保存即质检 + 构建
python scripts/watch.py

# 4) 生成封面与章节配图：两条路（已有配图/封面默认跳过）
python scripts/make_assets.py              # 默认 --mode code：纯代码绘制；只出封面+配图方案/审阅页，不改写 article.md
#    打开 <workspace>/assets/figure-review/review.html 审阅，再应用同一版本（写入前备份原稿）：
python scripts/illustrate.py --dir <workspace> --apply <REVISION>
#    --force-sections 生成重建方案；人工配图不会覆盖；正文改动后旧图提示 img-stale

python scripts/make_assets.py --mode ai    # 只生成提示词计划：cover-prompt.md + fig-plan.md（统一风格锁）
#    meta.asset_status=ai_planned 只表示计划，不是配图完成；按 assets/fig-plan.md 逐节出图存为 assets/figs/sNN-raw.png
#    再运行 python skills/section-illustration/scripts/apply.py --dir <workspace> 本地叠字并插入正文（会先备份原稿）
#    默认 text_mode=overlay：无字插画 + 本地 annotate 叠字；可选 --text-mode inline 让模型连文字一起生成 → apply.py --no-annotate
#    两种模式都会记入 meta.asset_mode，下次省略 --mode 时沿用

# 5) 构建预览与成品
python scripts/build.py

# 5b) 可选：手绘风封面提示词（子技能 skills/handraw-cover），出图后存为 assets/cover.png
python skills/handraw-cover/scripts/cover_prompt.py --dir workspace/<文章目录>

# 6) 推送到公众号草稿箱：先审阅，再确认（--dir 必填；审阅不调用微信 API）
python scripts/publish.py --dir workspace/<文章目录>
#    查看 dist/publish-review.html 与 dist/publish-review.json，确认目标/主题/新建或更新动作
python scripts/publish.py --dir workspace/<文章目录> --confirm <REVISION>
#    质检有 error 时审阅和确认都要加 --force；审阅后内容/图片/封面/主题/目标有变化会拒绝旧版本

# 7) 查看历史文章与发布状态（可按 --style/--platform/--state 筛选，--limit 控制条数）
python scripts/history.py
python scripts/history.py --state built --style human-voice
```

构建和推送均以正文 H1 为标题，并同步到文章元数据；没有 H1 时才使用原有标题。`build.py --theme/--platform` 只对本次构建做一次性覆盖，不会写回 `meta.json`，不会改变后续发布目标。推送时可用 `publish.py --theme <id>` 指定本次审阅/推送主题（不写回 meta）；同一篇文章再次推送默认更新原草稿，`--new-draft` 另建。确认推送只使用审阅快照；审阅后任何输入变化都会提示「审阅版本已过期」，不能悄悄推送新内容。草稿推送不会自动群发；用 `--force` 绕过质检会在历史记录标记。

构建后打开 `workspace/<时间-标题>/dist/preview.html`：右上角可切主题、切明暗、切设备宽度，点「复制排版」把带格式正文粘进公众号编辑器，点「复制 MD」复制 article.md 的原始 Markdown。

最终产物里还有 `dist/prompts.md`：把 `assets/title-candidates.md`（备选标题 5 条以上）、`assets/cover-prompt.md`（封面提示词）、`assets/fig-plan.md`（配图提示词）汇总成一份，换标题或重出图时直接看它，不用回 `assets/` 翻。哪份缺失会标注对应的生成命令。

有 `sources/` 素材时 `build.py` 还会生成 `dist/sources.md`（逐条事实原文/出处/核验依据/查询日期，未核实与已丢弃单列，GitHub 类补 Star/最近提交/许可证/可商用），并导出 `dist/article.zip`（`article.md`、`article.html`、`image-prompts.md`、`sources.md`、`review.md`、配图；有去 AI 味对比报告时附 `deai-tone-report.md`、`deai-tone-semantic-summary.md`）。

可选编辑审稿（`validate.py` 通过后、去 AI 味前）：`python skills/editor-review/scripts/review.py --dir <workspace>` 生成 `review.md` 骨架（一句话判词、6 维编辑评分、3–8 个问题、3–6 条修改处方、标题候选）；模型填完后由你确认是否重写，确认后先 `review.py --dir <workspace> --backup --no-init` 备份 `article.md.bak` 再改。

可选三层去 AI 味（编辑审稿之后、构建之前；只读 `article.md`，不自动改稿）：

```bash
python scripts/deai_tone.py --dir <workspace>                 # ① 脚本检测分级报告，存 assets/deai-tone/before.md + before.json（改前快照）
python scripts/deai_tone.py --dir <workspace> --candidates   # ①.5 抽语义层候选 → candidates.json（rename/cohesion/colon/iso3）
#    模型按 skills/lieflat-less-ai-tone/references/semantic-criteria.md 逐条写回 label/confidence/reason → semantic.json
python scripts/deai_tone.py --dir <workspace> --summary --semantic assets/deai-tone/semantic.json   # 四项汇总表
# ② 改前报告（指标表/例句/改法/排除项）→ 等用户回复「按建议改」→ ③ 按白名单规则最小改写
python scripts/deai_tone.py --dir <workspace> --report [--format html]   # ④ 复测 + 前后对比报告 → report.md|report.html
```

`validate.py` 末尾也会给一行 `[提示] 去 AI 味 A 级候选…`（只提示，不影响通过与否）；`npm` 包装命令为 `xiaoyue-write-flow deai ...`。三层流程与白名单规则见 `skills/lieflat-less-ai-tone/SKILL.md`。

备选标题用 `python skills/title-craft/scripts/check_title.py --dir <workspace> --save --title "候选A" --title "候选B" …` 留档，至少给 5 条。

配图默认内联成 data URI（宽 1200 的 JPEG，缓存在 `dist/.img-cache/`），因此直接双击 html 也能看到图，复制排版时图片会一起进剪贴板，不依赖本地路径或外链。需要相对路径的旧行为时加 `--no-inline-images`。

## 目录结构

```
xiaoyue-write-flow/
├── SKILL.md                # 技能入口（智能体读取）
├── config.example.json     # 配置样例
├── requirements.txt
├── scripts/
│   ├── new_article.py  intake.py  build.py  validate.py  watch.py  make_cover.py  illustrate.py  make_assets.py  publish.py  history.py  xhs_cards.py  similarity.py  deai_tone.py
│   ├── theme_manager.py  style_manager.py
│   └── lib/            # 核心库：workspace / markdown / renderer / theme / style / validators / cover / wechat_api
│                       # 及 publish_review（审阅快照）/ research（素材核验）/ figures（配图指纹）/ xhs_cards（小红书图文卡片）/ repurpose_sim（一稿多平台相似度）/ deai_tone（三层去 AI 味适配）
│       └── platforms/  # 平台适配器：base / wechat / xiaohongshu(文本草稿；发布预留)
├── skills/
│   ├── style-distiller/        # 子技能：写作风格蒸馏（自包含）
│   │   ├── SKILL.md
│   │   ├── references/         # 六层蒸馏 / 人味指纹 / 防火墙 / 节拍 / 排版
│   │   ├── templates/dna/      # 风格档案模板
│   │   └── scripts/            # distill_metrics.py / distill_style.py
│   ├── title-craft/            # 子技能：标题生成与体检（改编自 lengyi-title，MIT）
│   │   ├── SKILL.md
│   │   ├── references/         # lexicon.md / corpus.md
│   │   └── scripts/            # check_title.py
│   ├── lieflat-less-ai-tone/   # 子技能：三层去 AI 味 v2（脚本检测 / 语义判读 / 人审区；上游 lieflat-less-ai-tone，CC BY-NC 4.0）
│   │   ├── SKILL.md  DETECT.md  RESEARCH.md  LICENSE
│   │   ├── references/semantic-criteria.md   # 语义层四项封闭判据 + 汇总口径
│   │   ├── scripts/detect.py  report.py      # 脚本层检测 / 前后对比报告
│   │   └── examples/agent-memory-case/       # 上游完整案例（改前报告 → 改后全文 → 对照 → 复测）
│   ├── zhuque-deai-loop/       # 子技能（备选，默认不用）：朱雀检测驱动的去 AI 味闭环 + deai_scan.py 句法指纹体检
│   │   ├── SKILL.md
│   │   └── scripts/deai_scan.py
│   ├── opening-banner/         # 子技能：开头横幅（1246×220 纯代码 SVG）
│   │   ├── SKILL.md
│   │   └── scripts/banner_svg.py
│   ├── wechat-svg-cards/       # 子技能：公众号 SMIL 动画卡片（8 种版式）
│   │   ├── SKILL.md
│   │   ├── examples/cards.md
│   │   └── scripts/layout.py
│   ├── repurpose-thread/       # 子技能：一稿多发·串推（即刻 / X Thread）
│   │   ├── SKILL.md
│   │   └── scripts/thread_pack.py
│   ├── repurpose-xhs/          # 子技能：一稿多发·小红书图文方案
│   │   └── SKILL.md
│   ├── handraw-cover/          # 子技能：手绘风封面提示词（参考 handraw-style）
│   │   ├── SKILL.md
│   │   ├── references/         # 封面流程 / 风格色号 / 双语模板
│   │   └── scripts/            # cover_prompt.py
│   ├── cover-templates/        # 子技能：代码封面模板（editorial-blue 模板 + render.py）
│   ├── section-illustration/   # 子技能：章节插画（AI 提示词连文字一起生成；中文差时叠字回退）
│   │   ├── SKILL.md
│   │   ├── references/         # 提示词配方与隐喻库
│   │   └── scripts/            # plan.py / annotate.py / apply.py
│   └── wechat-theme-spec/      # 子技能：微信排版主题开发规范校验（新增主题门禁）
│       ├── SKILL.md
│       ├── references/         # wechat-theme-spec.md 规则汇总 + 来源
│       └── scripts/            # check_theme_spec.py
├── styles/                     # 蒸馏产物：<id>/style.json + 基线/样本/DNA + _meta/
├── corpus/                     # 蒸馏语料（gitignore）
├── references/
│   ├── workflow.md             # 详细工作流参考（按需读取）
│   ├── writing_playbook.md     # 写作方法论
│   ├── visual_guide.md         # 配图/漫图指南
│   ├── platforms/              # 平台规范
│   ├── styles/                 # 内置风格包（JSON 数据）
│   └── themes/                 # 排版主题（JSON 数据）
├── templates/                  # article.md 模板 + preview 交互页
└── examples/demo-article/      # 示例文章
```

## 内置主题

共 11 套，`python scripts/theme_manager.py --list` 为权威清单。按风格大致分三组：

| 分组 | 主题 id | 说明 |
| :--- | :--- | :--- |
| 沉稳内刊 | `olive-green` / `ink-minimal` / `warm-paper` / `handbook` | 墨绿、黑白正红、暖纸棕红、手账便签，适合长文随笔与内刊 |
| 通用规范 | `standard` / `magazine` / `minimal` | 彩色编号荧光、衬线居中、纯黑白极简，覆盖日常到正式 |
| 现代设计 | `geek` / `neo` / `zen` / `bento` | 等宽极客、大编号阴影、印章雅致、大圆角卡片 |

## 主题扩展

1. 参照 `references/themes/olive-green.json` 新建 `<id>.json`（各键为 CSS 声明字符串）；
2. 在 `references/themes/index.json` 登记；
3. `python scripts/theme_manager.py --validate` 校验；
4. `python skills/wechat-theme-spec/scripts/check_theme_spec.py --theme <id>` 规范门禁（0 error 才通过，规则见 `skills/wechat-theme-spec/SKILL.md`）；
5. `python scripts/build.py --theme <id>` 使用。

未在 `index.json` 登记的主题不会被 `theme.load_theme()` 加载，门禁脚本也会把它报成 error；CI 会在跑测试前执行一次全量主题规范检查。

## 风格蒸馏（子技能）

1. 语料放 `corpus/<id>/`（`.md/.txt/.html`，建议 ≥20 篇，命名 `YYYY-MM-DD_类型_标题.md`）；
2. 一键蒸馏：
   ```bash
   python skills/style-distiller/scripts/distill_style.py --corpus corpus/<id> --id <id> --name "作者名"
   ```
3. 产物 `styles/<id>/`：`style.json`（机读风格包）、`baseline-report.md`（量化基线）、`samples.md`（7 桶原文样本）、`DNA.md`（硬指令 + 防火墙 + 待补清单）；
4. 建元数据 `styles/<id>/_meta/index.md`（每篇的体裁/题材/hook/结构原型），供写作前按体裁挑样本；
5. 按 `DNA.md` 待补清单补齐结构原型/招牌句型/内容禁区，需要时落地分层产物 `00-INDEX.md` 与 `01`–`06`；
6. `new_article.py --style <id>` 即可用这套风格写作，`validate.py` 会按 `style.json` 的节奏/人味基线质检。

蒸馏按**六层**推进：L1 表层语言 → L2 文章结构 → L3–L5 选题·素材·认知 → L6 视觉风格，
每层都要「规律 + 基线 + 样本」三层齐全；分层口径与 writing-dna-skill 一致。

> 蒸馏方法论与量化脚本改编自开源项目 **ahao-writing-dna-distiller**（MIT, © 2026 ahao）；
> 写作前复读协议与分层口径参考 **larashero3-dotcom/writing-dna-skill**。

## 风格扩展

1. 参照 `references/styles/xiaoyue.json` 新建 `<id>.json`，改 `person`（人称/称呼）、`rhythm`（句长/段长/短句占比）、`structure`（小节数/开头/结尾）、`tone`（emoji 上限）、`lexicon`（禁用表达）；
2. 在 `references/styles/index.json` 登记；
3. `python scripts/style_manager.py --validate` 校验；
4. 新建文章 `--style <id>`，质检 `python scripts/validate.py --style <id>`。

## 平台扩展

在 `scripts/lib/platforms/` 新增适配器（继承 `PlatformAdapter`）并在 `__init__.py` 注册。
`publish_ready=False` 的平台在 `publish.py` 中会被识别为预留通道并给出提示。

## 本地测试

安装 Node.js 后，运行 `python -m pip install -r requirements.txt "pytest>=8,<9"` 和 `python -m pytest -q`。测试中的微信接口均使用模拟响应，不需要公众号凭证。CI 覆盖 Python 3.9/3.13（Ubuntu）以及 Windows（Python 3.13）；Windows 子进程测试统一用 UTF-8 输出。

## 落地页与部署

- 正式发布版本在 `site/`，纯静态、无外网依赖，本地直接双击 `site/index.html` 即可查看。
- `landing/` 是设计过程留档：`spec.md`（内容输入）、`directions.md`（六个方向卡）、`design-demos/`（三版初稿）、`direction-approved.md`、`polish-log.md`。
- `.github/workflows/deploy-pages.yml` 在 `main` 分支的 `site/**` 变更后，把 `site/` 发布到 GitHub Pages（也可在 Actions 页手动触发）。
- 首次使用需在仓库 Settings → Pages 把 Source 选为 **GitHub Actions**，之后推送即自动发布。


## 说明

- `workspace/`、`corpus/`、`styles/`、`config.json`、`__pycache__` 已在 `.gitignore`，不会提交（`styles/` 是蒸馏产物，含原文样本，默认不入库）。
- 微信公众号接口要求运行机公网 IP 在白名单，否则报 `40164`；`access_token` 自动缓存在 `.cache/wechat_token.json`（过期前复用），网络超时/5xx 与可重试错误自动重试 3 次。
- 配图/封面两条路：默认 `make_assets.py --mode code` 纯代码绘制方案（审阅后 `illustrate.py --apply` 应用并备份）；`--mode ai` 只出提示词计划，出图后 `apply.py` 本地叠字并回填、备份（默认 `text_mode=overlay`，无字插画 + 本地叠字；`--text-mode inline` 才让模型连文字一起生成），全篇共用 `assets/style-lock.json` 统一风格锁。详见 `references/visual_guide.md` 与 `references/workflow.md`。
- 新增的 `zhuque-deai-loop` / `opening-banner` / `wechat-svg-cards` / `repurpose-thread` / `repurpose-xhs` 子技能参考 dsh-wechat-studio 的内置技能（MIT）并按本仓库的 blocks / 主题 / 风格体系适配。
- `skills/lieflat-less-ai-tone/` 的规则、脚本（`detect.py` / `report.py`）、实测数据（`RESEARCH.md` / `DETECT.md`）、语义判据与案例来自 [larashero3-dotcom/lieflat-less-ai-tone](https://github.com/larashero3-dotcom/lieflat-less-ai-tone)（**CC BY-NC 4.0**，© 2026 shiujan，见该目录 `LICENSE`）；本仓库只加了工作区入口 `scripts/deai_tone.py` 与 Windows 控制台兜底，规则与统计口径未改。**该子技能及其衍生使用限非商业用途**，商业写作 / 客户交付 / 产品集成需到 [lieflat.work 授权页](https://lieflat.work/skills/less-ai-tone/#pricing) 另行取得授权；本仓库整体 MIT 许可不覆盖这部分内容。

<!-- 作者个人公众号二维码：assets/wechat-qrcode.png -->

## 作者公众号

关注作者的个人公众号，第一时间获取写作方法、排版主题与工具更新；也欢迎逛逛作者的个人小站：[小钥的小站 · xiaoyueai.site](https://xiaoyueai.site/)。

<p align="center">
  <img src="assets/wechat-qrcode.png" alt="作者个人公众号二维码" width="200" height="200">
  <br>
  <sub>扫码关注 · 作者个人公众号</sub>
</p>

## License

MIT

---

<p align="center"><sub>如果这个项目对你有帮助，欢迎到 <a href="https://github.com/DuebassLei/xiaoyue-write-flow">GitHub</a> 点一个 Star。</sub></p>
