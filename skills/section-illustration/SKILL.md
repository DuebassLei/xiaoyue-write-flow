---
name: section-illustration
description: 为公众号文章生成章节插画。默认流程是「无字 AI 插画 + 本地叠中文标题」，保证画面是插画而不是正文文字卡。触发词：章节配图、文章插画、每节一张图、配图带文字。
---

# 章节插画

## 定位

每篇文章的每个 `##` 章节配一张插画：**画面负责隐喻，文字负责点题**。

不把正文要点堆进图里，也不让生图模型直接写中文（容易乱码）。标准做法是两步：

1. AI 生成**不含任何文字**的蓝线手绘插画
2. 本地用行楷叠加节号、短标题、一行小注

## 硬规则

- 每节一张，16:9，1600×900 输出
- AI 画面内**不允许出现文字、字母、数字、水印**
- 叠字只放三样：节号（可选）、标题 ≤10 字、小注 ≤12 字
- 小注是判断或动作，不是正文摘要
- 已有人工配图的章节跳过，不覆盖
- 统一画风：白纸背景、克莱因蓝 + 黑色细线、大量留白、冷幽默

## 流程

1. **出计划**：`python skills/section-illustration/scripts/plan.py --dir <workspace>`
   解析章节，推荐隐喻、标题、小注，写入 `assets/fig-plan.md`；已有配图的章节自动跳过。
2. **生成画面**：按计划里的英文提示词逐节出图，存为 `assets/figs/sNN-raw`（无文字）。
3. **叠字**：
   ```bash
   python skills/section-illustration/scripts/annotate.py \
     --image assets/figs/s01-raw.png --out assets/figs/s01.png \
     --number "" --title "看点" --subtitle "五个问题，先看值不值"
   ```
4. **插入正文**：在对应章节末尾加 `![标题 插画](assets/figs/sNN.png)`；已有图片引用则跳过。
5. **校验**：`python scripts/validate.py` 与 `python scripts/build.py`，确认图片 alt 不为空、预览正常。

## 隐喻选择

| 章节在讲什么 | 建议画面 |
| :--- | :--- |
| 判断、筛选、值不值 | 胶片卷成漏斗，播放键落入，少量卡片漏出 |
| 转写、时间戳、定位 | 声波变成带刻度的纸带，旁边一支笔 |
| 提示词、AI 处理 | 打字机/印章把长稿压成三张短卡 |
| 截图、证据、帧 | 长胶片，一格被圈出，剪刀在旁 |
| 模板、复用、归档 | 散乱便签嵌入网格写字板 |
| 结尾、行动 | 合上的笔记本、书签、勾选框 |

完整提示词见 [prompt-recipes.md](references/prompt-recipes.md)。

## 与其他脚本的关系

- `make_assets.py` 默认生成封面 + 本技能的计划，不再自动生成文字卡
- 需要离线兜底时：`python scripts/illustrate.py` 生成占位卡
- 封面仍走 `skills/handraw-cover`，与本技能共用蓝线风格
