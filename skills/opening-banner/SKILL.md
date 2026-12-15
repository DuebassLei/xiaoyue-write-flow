---
name: xiaoyue-opening-banner
description: 给公众号文章生成 1246×220 的开头动画横幅（纯代码 SVG，不调用生图模型）。从文章标题与二级标题自动提炼文案，产出可预览、可复制的 assets/banner.html 与 assets/banner.svg。当用户说「开头横幅」「文首横幅」「顶部横幅」「给文章做个头图」「开头加个横幅」时使用。只生成横幅，不替代封面（2.35:1 封面走 make_cover.py）。
---

# 开头横幅（公众号文首 1246×220）

给文章最上面加一条「开头横幅」：左边标题与副题，右边 3 个关键词标签。
文案默认从文章 `# 标题` 的「主标题：副题」和二级标题自动提炼；要换词就显式传参。

## 用法

```bash
# 最省事：自动从文章提炼（写 assets/banner.svg + assets/banner.html）
python skills/opening-banner/scripts/banner_svg.py --dir <workspace>

# 手动改词（都可以和 --dir 同时用）
python skills/opening-banner/scripts/banner_svg.py --dir <workspace> \
  --title "GPT-6.3 Astra 新特点" --subtitle "它能自己加班了" \
  --keyword "自动加班" --keyword "新特点" --keyword "实测" --palette olive

# 或者整份 spec.json（字段同下）
python skills/opening-banner/scripts/banner_svg.py --dir <workspace> --spec assets/banner-spec.json
```

spec.json 字段（都可省略，省略时走自动提炼）：

```json
{
  "eyebrow": "小钥写作工作流",
  "title": "GPT-6.3 Astra 新特点",
  "subtitle": "它能自己加班了",
  "keywords": ["自动加班", "新特点", "实测"],
  "palette": "olive"
}
```

配色 `--palette`：`olive`（默认，墨绿）/ `ink`（墨黑）/ `blue`（科技蓝）/ `warm`（暖纸）。
产物：`assets/banner.svg`（可单独用）、`assets/banner.html`（浏览器打开，点按钮复制 SVG）、`assets/banner-spec.json`（留档，重生成用）。

脚本会打印自查：标题 > 24 字、关键词 > 12 字或数量不在 1–5 个会提示，先改词再重跑。

## 文案规则

- **标题**：取文章主标题（`：` 前半段），24 字以内；不写「震惊」这类标题党词。
- **副题**：冒号后的半句，或文章第一句金句，≤ 20 字。
- **关键词**：3 个左右（最多 5 个），每个 ≤ 12 字，必须是文章里真出现过的词，不编。
- **不堆 emoji**：横幅上一律不放。
- 全部文案 100% 来自原文。

## 与流水线

- 生成的 `assets/banner.svg` 是独立文件，不自动改写 `article.md`；要放进正文可在首段前写一行图片引用：
  `![开头横幅](assets/banner.svg)`（预览/公众号粘贴时下图为矢量图）。
- 封面是另一条路：`python scripts/make_cover.py --dir <workspace>`（2.35:1），两者互不替代。
- `build.py` 的 `dist/prompts.md` 不汇总横幅；如果定了文案，把 `assets/banner-spec.json` 一并归档即可。

> 参考 dsh-wechat-studio 的「开头横幅」内置技能（MIT），按本仓库的纯 Python 零依赖路线重写为可离线运行的 SVG 版本。
