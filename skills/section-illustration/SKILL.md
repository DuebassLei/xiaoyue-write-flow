---
name: section-illustration
description: 为公众号文章生成章节插画。默认「无字 AI 插画 + 本地叠字」（提示词禁止文字，中文标题/小注由本地 annotate 叠加，不会乱码）；仅显式 --text-mode inline 才让生图模型连文字一起生成。触发词：章节配图、文章插画、每节一张图、配图带文字。
---

# 章节插画

## 定位

每篇文章的每个 `##` 章节配一张插画：**画面负责隐喻，文字负责点题**。

默认（`text_mode=overlay`）：提示词是**无字插画**（明确要求 No text），出图后由 `annotate.py` 本地叠字（节号、短标题、一行小注），中文不会乱码。
仅当显式指定 `--text-mode inline` 时，才把节号、短标题、小注写进英文提示词，让生图模型**连文字一起生成**。

## 硬规则

- 每节一张，16:9，1600×900 输出
- 叠字只放三样：节号（可选）、标题 ≤10 字、小注 ≤12 字（本地 annotate 绘制）
- 提示词要求画面内**不要有任何文字、字母、数字、水印**；AI 插画内禁止出现文字，中文一律本地叠加（仅显式 inline 例外）
- 小注是判断或动作，不是正文摘要
- 已有人工配图的章节跳过，不覆盖
- 统一画风：白纸背景、克莱因蓝 + 黑色细线、大量留白、冷幽默

## 流程

本技能是 `make_assets.py --mode ai` 的章节插画路径；默认的 `--mode code` 走 `scripts/illustrate.py` 的纯代码蓝图线稿插画（左侧少量要点，右侧主题线稿），不调用生图模型。注意：**提示词计划 ≠ 配图完成**；`assets/fig-plan.md` 只表示计划（`meta.asset_status=ai_planned`），必须出图并运行 `apply.py` 回填后才算完成（`ai_applied`，有缺图则 `ai_partial`）。

1. **出计划**：`python skills/section-illustration/scripts/plan.py --dir <workspace>`
   解析章节，推荐隐喻、标题、小注，写入 `assets/fig-plan.md`（+ 机读 `fig-plan.json`）；同时生成 `assets/style-lock.json` 统一风格锁（封面与全部章节共用），每条提示词末尾已追加同一段 `prompt_suffix`，不要逐条改画风。默认 `--text-mode overlay`：提示词是无字图。
2. **生成画面**：按计划里的英文提示词逐节出无字插画，存为 `assets/figs/sNN-raw.png`。
3. **插入正文（回填 + 本地叠字）**：
   ```bash
   python skills/section-illustration/scripts/apply.py --dir <workspace>
   ```
   自动找 `assets/figs/sNN-raw.png` → `annotate.py` 本地叠字成 `assets/figs/sNN.png` → 在对应章节末尾插入 `![标题 插画](assets/figs/sNN.png)`；已有图片引用则跳过。写前备份 `article.md.bak`（已有则 `article.md.bak.2`…）。默认即叠字。
4. **校验**：`python scripts/validate.py` 与 `python scripts/build.py`，确认图片 alt 不为空、预览正常。

### 可选：让模型连文字一起生成（仅显式）

仅当确认生图模型中文支持好、且明确想要画面自带文字时：

1. `python skills/section-illustration/scripts/plan.py --dir <workspace> --text-mode inline` 生成带字提示词
2. 按提示词出图，存 `assets/figs/sNN-raw.png`
3. `python skills/section-illustration/scripts/apply.py --dir <workspace> --no-annotate` → 直接回填不叠字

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

- `make_assets.py --mode ai` 生成封面提示词 + 本技能的章节插画计划（`--mode code` 默认走 `illustrate.py` 的纯代码蓝图线稿插画，不调用生图模型）
- 统一风格锁：`assets/style-lock.json`，封面（`skills/handraw-cover`）与章节插画共用同一把蓝线风格锁
- `apply.py` 默认本地叠字（配 `plan.py` 默认的无字提示词）；`--no-annotate` 仅在显式 `--text-mode inline` 时用于直接回填
- 需要离线/无生图模型时：`python scripts/illustrate.py --dir <workspace>` 生成纯代码配图方案，审阅后 `--apply <REVISION>` 应用（也是 `--mode code` 的默认章节配图）
