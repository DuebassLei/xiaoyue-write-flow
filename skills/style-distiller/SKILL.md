---
name: xiaoyue-style-distiller
description: 从某个作者/公众号的 N 篇历史文章里，蒸馏出一套可交付、可复用的写作风格：机读 style.json（人设/句长节奏/结构/语气/人味基线/禁用词）+ 量化基线报告 + 原文样本库 + AI 味防火墙 DNA。当用户要「拆解/蒸馏/提炼某个账号或作者的写作风格」「把某个号的风格拆出来」「分析这个作者怎么写的」「蒸馏语感/句式/结构/排版」，或要把某个风格接进 xiaoyue-write-flow 的写作流水线时使用。只做蒸馏，不代写文章。
---

# 写作风格蒸馏器（子技能 · 只蒸馏不写作）

> 方法论改编自 **ahao-writing-dna-distiller**（MIT License, © 2026 ahao），
> 写作前复读协议与去 AI 味工序衔接参考 **larashero3-dotcom/writing-dna-skill**（PolyForm NC），
> 按 xiaoyue-write-flow 的目录结构与 `style.json` 数据结构做了适配。
> 子技能独立放在 `skills/style-distiller/`，主流程只在 `references/styles/` 与 `styles/` 两处取用。

这个子技能只做一件事：把一位作者的 N 篇文章，蒸馏成**一套能直接驱动写作与质检的风格档案**。它不写文章。

## 什么时候用

- 用户给了一批文章 / 一个公众号，要「拆解风格」「提炼写法」「蒸一份风格给我的号用」；
- 已有文章想沉淀成可复用风格包，让后续新文章保持一致；
- 想量化判断「这篇草稿像不像原作者 / 有没有 AI 味」。

## 与主技能的关系

| 角色 | 位置 | 说明 |
| :--- | :--- | :--- |
| 蒸馏子技能 | `skills/style-distiller/` | 语料 → 风格档案（本目录，自包含） |
| 内置风格 | `references/styles/*.json` | 出厂风格，人工维护 |
| 蒸馏风格 | `styles/<id>/style.json` | 蒸馏产物，主流程 `--style <id>` 直接可用 |

主流程 `new_article.py --style <id>` / `validate.py` 会自动同时识别内置风格与蒸馏风格。
量化基线经 `style.json` 的 `texture` 字段接入质检（句长 CV、具体度、高危词密度）。

## 核心原理：蒸馏不是求平均

把 N 篇压成「平均模板」会抹平人味——风格活在**方差**里：句长起伏、一句一段、口语颗粒、带脾气的判断。
因此每条规律都必须同时给三样东西：

- **规律**：可迁移的规则，且带变化区间（「句长 20–45 字，常在长句后接 4–8 字短句」，不是「平均 30 字」）；
- **基线**：量化指纹（句长 CV、语气词收尾率、高危词密度、具体度），当尺子用；
- **样本**：原文照抄，按功能分 7 桶，补抽象规律留不住的手感。

**再加一层防火墙**：描述性的 DNA 压不住 AI 味，必须把每个数值翻成能照做的硬指令（「每 3–4 句 1 句 ≤8 字」「3000 字高危词 ≤3 个」），配禁用清单与自检。

验收标准：**没读过原文的人，只看这套档案（不看原文），写出来能被原作者读者当成「同一个号的新一篇」。**

## 产物结构

```text
styles/<id>/
├── style.json            # 机读风格包（主流程直接消费）
├── baseline-report.md    # 量化基线报告（脚本产出）
├── samples.md            # 原文样本库（7 桶）
├── _meta/index.md        # 元数据索引：每篇的体裁/题材/hook/原型（写作前按体裁挑样本用）
├── DNA.md                # 一页纸入口 + 人味基线 → 硬指令 + 防火墙 + 待补清单
└── 00-INDEX.md / 01–06   # 分层产物（按需落地，DNA.md 链接指过去）
```

脚本产出前四个；`_meta/` 与分层产物由人或模型按 `references/distill-guide.md` 补齐。
原始语料建议放 `corpus/<id>/`（已在 `.gitignore`），命名 `YYYY-MM-DD_类型_标题.md`。

> `corpus/` 不入库，所以「读原文」只在本地有效；档案交付后，语感靠 `samples.md` 与分层产物承载——这是给每桶样本标体裁的原因。

## 脚本

```bash
# 一键蒸馏：语料 → styles/<id>/（style.json + 基线 + 样本 + DNA）
python skills/style-distiller/scripts/distill_style.py --corpus corpus/xxx --id my-voice --name "作者名"

# 自动推导值不准时，用 --set 覆盖（可多次）
python skills/style-distiller/scripts/distill_style.py --corpus corpus/xxx --id my-voice \
  --set structure.h2_min=3 --set tone.max_exclamation=0

# 只跑量化基线
python skills/style-distiller/scripts/distill_metrics.py corpus/xxx --out /tmp/baseline.md

# 接进主流程写作与质检
python scripts/new_article.py --title "标题" --style my-voice
python scripts/validate.py
```

脚本负责可量化、可取材的部分（数值 + 样本 + 阈值推导）。

## 六层流水线

详见 `references/distill-guide.md`。分层口径与 writing-dna-skill 一致，逐层落到本仓库产物：

| 层 | 蒸什么 | 产物 |
| :-- | :-- | :-- |
| L1 表层语言 | 句长、标点、口头禅、修辞、节奏 | `01-language-dna.md` + `samples.md` + `style.json` |
| L2 文章结构 | 开头 hook、架构、转折、收束 | `02-structure-dna.md` + `00-INDEX.md` + `beat-sheets/` |
| L3–L5 选题·素材·认知 | 写什么、从哪切入、用什么料、底层判断 | `04-perspective-dna.md` |
| L6 视觉风格 | 配图、排版、字号层级、图文节奏 | `03-layout-dna.md` |
| 入口 | 一页纸导航 + 最关键指纹 | `DNA.md` |
| 总闸门 | 硬禁用 + 硬指令 + 反招 + 自检 | `06-ai-flavor-firewall.md` |

执行顺序：语料建库 → **建元数据 `_meta/`** → 跑基线 → L1 语言肌理 → L1.5 防火墙 → L2 结构节拍 → L6 视觉 → L3–L5 认知 → 形式/内容分离 → 整合入口。

脚本只做可量化、可取材的部分（数值 + 样本 + 阈值）；`_meta/`、招牌句型、结构原型、选题认知、内容禁区需按 `DNA.md` 的待补清单读完语料补齐。

## 语料门槛

- 建议 **≥20 篇**完整文章；不足 20 篇明确告诉用户「这是格式演示，不是可靠蒸馏」。
- 覆盖不同时期与类型（深度 / 短评 / 盘点 / 观点），原型库才完整。
- 蒸得多不等于蒸得好：语料多的价值是基线更准、样本更厚，不是把平均磨得更平。

## 用蒸馏风格写作：写作前复读协议

蒸馏产物不是「看过一次就完」的背景资料。每次用 `<id>` 风格写新文章前：

1. **重读全部分层产物**：`DNA.md`（入口 + 硬指令）→ `style.json`（阈值）→
   `00-INDEX.md`（选结构原型）→ `01`/`02`/`03`/`04`（语言 / 结构 / 视觉 / 认知）→ `05`（内容禁区）。
   分文件没落地时，就按 `DNA.md` 对应小节读。整合文档是压缩结论，具体语感只存在于样本里。
2. **按体裁找样本**：查 `_meta/index.md`，按 `article_type` + `topic_tags` 挑与本篇最接近的 3–5 篇，
   读它们在 `samples.md` 里对应的 C1–C7 原句；本地还留着 `corpus/` 时，直接通读这几篇原文效果更好。
   要校准的是文档描述不出来的东西——句子的呼吸感、段落怎么接、什么时候突然甩一个短句。
3. **冲突优先级**：用户本次明确指令 > 匹配当前体裁的结构模板 > 语言特征 > 认知框架。
   复刻的是写法，不是内容——原文观点和事实不搬进新文章。
4. 写出来不像时，对照 `DNA.md` 自检清单逐项排查后重写，不靠感觉重写。

## 写完之后：去 AI 味（最后一道工序）

蒸馏得再准，模型写出来仍常有 AI 痕迹——这是两个不同的问题：
蒸馏解决「像不像这个作者」，AI 味是「像不像机器写的」。
`skills/lieflat-less-ai-tone/` 按实测筛选的白名单规则做成稿清理（三层：脚本分级检测 → 语义层判读 → 人审区；先给改前报告，等用户回复再最小改写），与本子技能配套安装：

```bash
python scripts/deai_tone.py --dir <workspace>              # ① 脚本检测分级报告（存改前快照）
python scripts/deai_tone.py --dir <workspace> --candidates # ①.5 语义候选；判读后 --summary，再出改前报告等用户回复
python scripts/deai_tone.py --dir <workspace> --report     # ④ 改写后复测 + 前后对比报告
```

```
请用 xiaoyue-less-ai-tone 的规则，检查并改写刚才那篇文章。
先读这个作者 styles/<id>/DNA.md，冲突时以蒸馏产物为准。
```

**蒸馏产物与去 AI 味规则冲突时，以蒸馏产物为准**——那是目标作者的真实写法，不是 AI 痕迹。

## 使用红线

蒸馏是为了学习可迁移的手艺与建立档案，不是冒充特定真人，也不给洗稿供弹药。
`05-forbidden-content.md` 是给下游去重用的禁区地图；未授权的原始语料不要放进公开仓库。
