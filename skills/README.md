# skills/ 子技能索引

主流程入口在仓库根 `SKILL.md`。下面这些子技能按需加载，不会默认全部跑一遍。

| 子技能 | 一句话 | 入口 |
| :--- | :--- | :--- |
| `style-distiller/` | 从历史文章蒸馏写作风格（style.json + DNA） | `scripts/distill_style.py` |
| `title-craft/` | 标题生成与体检 | `scripts/check_title.py` |
| `lieflat-less-ai-tone/` | 成稿去 AI 味（白名单规则） | `SKILL.md` |
| `zhuque-deai-loop/` | 朱雀检测驱动的去 AI 味闭环 + 句法指纹体检（**备选，默认不用**） | `scripts/deai_scan.py` |
| `handraw-cover/` | 手绘风封面提示词 | `scripts/cover_prompt.py` |
| `section-illustration/` | AI 章节插画（计划 → 出图 → 回填） | `scripts/plan.py` / `apply.py` |
| `wechat-theme-spec/` | 排版主题开发规范门禁 | `scripts/check_theme_spec.py` |
| `opening-banner/` | 开头横幅 1246×220（纯代码 SVG） | `scripts/banner_svg.py` |
| `wechat-svg-cards/` | 公众号 SMIL 动画卡片（8 种版式） | `scripts/layout.py` |
| `repurpose-thread/` | 一稿多发·串推（即刻 / X）+ blocks 素材包 | `scripts/thread_pack.py` |
| `repurpose-xhs/` | 一稿多发·小红书图文方案 | `SKILL.md` |
| `cover-templates/` | 代码封面模板（editorial-blue） | `render.py` |

> 新增的 5 个子技能（zhuque-deai-loop / opening-banner / wechat-svg-cards / repurpose-thread / repurpose-xhs）参考了 dsh-wechat-studio 的内置技能（MIT）并按本仓库流水线做了适配。其中 `zhuque-deai-loop` 是备选能力，默认不使用。
