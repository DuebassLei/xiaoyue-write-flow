---
name: handraw-cover
description: 手绘风封面设计与提示词生成。根据文章正文、标题或选题，提炼摘要与受众，匹配手绘风格编号、主题色与 2.35:1 构图，输出中英双语生图提示词。当用户要做公众号首图、文章题图、封面、封面提示词、手绘封面、换封面、封面不好看时使用。方法论参考 handraw-style（作者 yang0），默认只出提示词，用户明确要求才调用生图。
---

# handraw-cover：手绘风封面提示词

把「封面设计」拆成可复用的步骤：提炼摘要 → 推算受众 → 选风格与主题色 → 设计隐喻 → 约束文字与比例 → 输出双语提示词。

方法论与编号体系参考 [handraw-style](https://github.com/yang0/handraw-style)（作者 yang0）。本项目只移植封面这一段，不复制其图库与商业素材；完整风格、图型、色号请查上游图鉴。

## 何时使用

- 公众号首图、文章题图、视频封面需要手绘感或插画感
- 现有纯排版封面太素，想要有隐喻、有情绪的主视觉
- 需要把文章内容压成一句主标题 + 一个画面
- 需要中英双语提示词，交给 Midjourney / GPT Image / Flux / 即梦等出图

不适用：正文内配图规划、批量插图、摄影写真。那些仍走上游完整技能。

## 核心原则

1. **先隐喻，后画面**：不要直接画文章里的名词堆叠，先找一个能承载观点的视觉隐喻。
2. **主标题唯一**：封面只允许一个主标题，字号最大；小字尽量少或没有。
3. **文字参与构图**：图文模式下，标题是画面的一部分，不是后期贴上去的横条。
4. **单一画风、单一主色**：全图锁定一个风格编号和一个主题色，避免色彩杂乱。
5. **默认只出提示词**：用户说「出图」才调生图工具；否则交付可复制的提示词。

## 工作流

### 第一步：提炼摘要（约 200 字）

输入文章或选题，提炼三件事：

- 核心论点：这篇文章到底解决了什么问题
- 情绪基调：克制 / 松弛 / 紧迫 / 温暖 / 反讽
- 认知启示：读者看完会记住哪一句话

不要复述全文，不要罗列小标题。

### 第二步：推算受众

用一句话写清楚：谁会点开、他此刻的处境是什么。受众决定画风与色彩，不决定信息量。

### 第三步：选风格与主题色

从上游图鉴选一个风格编号和一个主题色。没有偏好时按下面映射起步，再按账号气质微调：

| 文章类型 | 起步风格 | 主题色建议 | 理由 |
| :--- | :--- | :--- | :--- |
| 教程 / 工具 / 效率 | `#FA-018` Minimal Deadpan Dialogue Cartoon | 克莱因蓝 `C-01` | 克制、留白、冷幽默，适合步骤类 |
| 科技 / AI 观察 | `#FE-053` Contemporary Literati Ink Cartoon | 柿子橙 `C-26` + 普鲁士蓝 `C-03` | 水墨速写，松弛但有观点 |
| 个人经历 / 复盘 | `#FC-029` 当代水墨 | 鼠尾草绿 / 佩恩灰 | 手写感与温度 |
| 清单 / 盘点 | `#FA-018` 或 Minimal 系列 | 高对比单色 | 主体清楚，适合多元素平铺 |

以上编号只是已验证的起步样例，不是全部。更多编号查上游 `STYLES.md`、`LAYOUTS.md`、`COLORS.md`。

### 第四步：设计隐喻

用一句话写画面：谁、在做什么、画面里最反常或最有记忆点的东西是什么。

合格隐喻的标准：遮住标题，画面仍能让人猜到文章在讲什么。

### 第五步：约束文字与比例

- 公众号首图：2.35:1（本项目默认），也支持 21:9
- 主标题必须准确，不能出现错字或乱码
- 最多一行副标题；没有副标题更好
- 禁止：水印、二维码、密集小字、多人合影、无关装饰

### 第六步：输出提示词

用 [references/prompt-templates.md](references/prompt-templates.md) 的模板，中文 + 英文各一份。交付时给出：

1. 推荐组合（风格编号 + 主题色 + 理由）
2. 中文提示词
3. 英文提示词
4. 建议主标题与一行副标题（如需要）
5. 出图后检查清单

## 与本流水线集成

```bash
# 从当前文章生成封面提示词（默认写入 assets/cover-prompt.md）
python skills/handraw-cover/scripts/cover_prompt.py --dir workspace/<文章目录>

# 指定风格编号、主题色、比例
python skills/handraw-cover/scripts/cover_prompt.py --dir workspace/<文章目录> \
  --style-id "#FE-053" --style-name "Contemporary Literati Ink Cartoon" \
  --color "C-26 柿子橙" --ratio "2.35:1"
```

生成提示词后：

1. 复制到生图工具出图
2. 存为 `assets/cover.png`（或 jpg）
3. 跑 `python scripts/publish.py --dir <workspace>` 生成审阅预览（优先使用 `assets/cover.png`），确认后按提示用 `--confirm <revision>` 推送
4. `python scripts/make_cover.py` 会覆盖 `assets/cover.png`；已有 AI 封面时不要重跑，除非想换回纯排版封面

默认不自动调用生图服务。用户明确说「出图 / 直接生成」时才执行，并把结果存回 `assets/cover.png`。

## 文件

- [references/cover-formula.md](references/cover-formula.md)：封面设计流程与判断标准
- [references/style-index.md](references/style-index.md)：编号体系入口与起步映射
- [references/prompt-templates.md](references/prompt-templates.md)：中英双语模板与负向约束

## 归属

- 方法论、编号体系与封面设计模式参考 [handraw-style](https://github.com/yang0/handraw-style)，作者 yang0
- 本子技能的流程整理、脚本与流水线集成为本项目新增
- 上游要求保留作者与仓库地址，使用或二次开发时请一并保留
