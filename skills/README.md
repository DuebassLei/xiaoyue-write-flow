# skills/ 子技能索引

主流程入口在仓库根 `SKILL.md`。下面这些子技能按需加载，不会默认全部跑一遍。

| 子技能 | 一句话 | 入口 |
| :--- | :--- | :--- |
| `style-distiller/` | 从历史文章蒸馏写作风格（style.json + DNA） | `scripts/distill_style.py` |
| `title-craft/` | 标题生成与体检（`--dir` 联动正文核对数字/专名） | `scripts/check_title.py` |
| `editor-review/` | 成稿编辑审稿：判词 / 6 维评分 / 问题 / 处方 / 标题候选 → `review.md`（重写前备份+确认） | `scripts/review.py` |
| `lieflat-less-ai-tone/` | 成稿去 AI 味（三层 v2：脚本分级检测 + 语义层判据 + 人审区；先改前报告，等回复后白名单最小改写，复测对比） | 工作区入口 `scripts/deai_tone.py`（`--candidates` / `--summary` / `--report`），规则见 `SKILL.md`，上游脚本 `scripts/detect.py` / `report.py` |
| `zhuque-deai-loop/` | 朱雀检测驱动的去 AI 味闭环 + 句法指纹体检（**备选，默认不用**） | `scripts/deai_scan.py` |
| `handraw-cover/` | 手绘风封面提示词 | `scripts/cover_prompt.py` |
| `section-illustration/` | AI 章节插画（默认无字插画 + 本地叠字；计划 → 出图 → 回填） | `scripts/plan.py` / `apply.py` |
| `wechat-theme-spec/` | 排版主题开发规范门禁 | `scripts/check_theme_spec.py` |
| `opening-banner/` | 开头横幅 1246×220（纯代码 SVG） | `scripts/banner_svg.py` |
| `wechat-svg-cards/` | 公众号 SMIL 动画卡片（8 种版式） | `scripts/layout.py` |
| `repurpose-thread/` | 一稿多发·串推（即刻 / X）+ blocks 素材包 | `scripts/thread_pack.py` |
| `repurpose-xhs/` | 一稿多发·小红书图文方案 | `SKILL.md` |
| `cover-templates/` | 代码封面模板（editorial-blue；中央 1:1 安全区） | `render.py` |

> 新增的 5 个子技能（zhuque-deai-loop / opening-banner / wechat-svg-cards / repurpose-thread / repurpose-xhs）参考了 dsh-wechat-studio 的内置技能（MIT）并按本仓库流水线做了适配。其中 `zhuque-deai-loop` 是备选能力，默认不使用；常规模板是 `scripts/deai_tone.py`（`validate.py` 的 `deai-*` 预检 + 一行 A 级 `[提示]`）与 `lieflat-less-ai-tone` 三层去 AI 味，两者口径冲突时以风格档案与用户要求为准。
>
> `lieflat-less-ai-tone/` 的规则、脚本（`detect.py`/`report.py`）、实测数据（`RESEARCH.md`/`DETECT.md`）、语义判据与案例来自 [larashero3-dotcom/lieflat-less-ai-tone](https://github.com/larashero3-dotcom/lieflat-less-ai-tone)（**CC BY-NC 4.0**，© 2026 shiujan，见其 `LICENSE`），只做了工作区入口与 Windows 控制台兜底；**限非商业用途**，商业使用需另行取得授权（[lieflat.work 授权页](https://lieflat.work/skills/less-ai-tone/#pricing)）。
