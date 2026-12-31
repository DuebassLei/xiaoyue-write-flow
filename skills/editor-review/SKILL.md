---
name: editor-review
description: 成稿后的编辑审稿工序。以挑剔编辑的视角给文章下判词、6 维评分、挑 3–8 个读者会退出的问题、给 3–6 条可执行修改处方与标题候选，产出 `<workspace>/review.md`；重写正文前必须备份 `article.md.bak` 并等用户确认。放在 `validate.py` 通过之后、去 AI 味之前。当用户要「编辑审稿」「审一下这篇」「像编辑一样挑毛病」「这篇能不能发」「改稿前先评估」时使用。
---

# 编辑审稿（子技能 · 成稿评估与修改处方）

> 审阅是**编辑判断**，不是机械打分。机器只负责抓明显套路（`validate.py` 的 `editor-*` 规则），
> 判词、评分、问题与处方由你读完稿子后给出。默认语气克制、具体、对事不对人，不毒舌。

## 定位

- 在 `validate.py` 通过之后、`skills/lieflat-less-ai-tone/` 去 AI 味之前跑。
- 只产出 `review.md` 与修改建议；**未经用户确认不改写 `article.md`**。
- 不照搬「一路做完不停」：本项目的门禁是「改动先审阅」，重写前必须停一次等确认。

## 工作流

1. **生成骨架**（带机器体检结果，不写正文）：
   ```bash
   python skills/editor-review/scripts/review.py --dir <workspace>
   ```
   已存在 `review.md` 时默认拒绝覆盖，确认要重来加 `--force`。
2. **读稿**：完整读 `article.md`，再读 `brief.md` 与 `meta.json`（读者、原创角度、标题、平台）。
3. **填写 `review.md`**（按下面的输出契约，把「待填」全部替换掉）。
4. **给用户看 `review.md`，等确认**：明确问是否按处方重写、标题是否换。
5. **用户确认后重写**：
   ```bash
   python skills/editor-review/scripts/review.py --dir <workspace> --backup --no-init
   ```
   备份为 `article.md.bak`（已存在则 `.2`…，不覆盖旧备份），再改 `article.md`；改完跑 `validate.py`。
6. **可选收尾**：重写后再跑 `validate.py`，确认没有引入新的 error；需要去 AI 味再走 `skills/lieflat-less-ai-tone/`（`python scripts/deai_tone.py --dir <workspace>` → 改前报告等用户回复 → 改写 → `--report` 复测）。

## 输出契约（`<workspace>/review.md`）

1. **一句话判词**：这篇稿子最致命的一个问题，40 字以内。
2. **6 维评分（标注为编辑判断）**：开篇抓力 / 信息增量 / 论证可信度 / 结构节奏 / 语言质感 / 行动牵引，各 1–5 分 + 一句依据。
3. **问题清单 3–8 个**，按严重度排序（阻断 / 严重 / 一般），每条包含：
   - 严重度
   - 原文短句（能定位即可，不改写原文）
   - 批评（为什么是问题）
   - 读者退出原因（读者会在哪一句关掉）
4. **修改处方 3–6 条**：每条「原句 → 改写 → 原因」，改写必须是可直接替换的成句。
5. **标题候选 3–6 个**：结合 `skills/title-craft/` 规则（22–26 字、含产品名与数字、前 15 字独立成立），可交 `check_title.py` 复检。
6. **末尾确认项**：是否按处方重写、标题是否更换、未采纳的处方及理由。

## 审稿原则

- **先说最致命的**：判词只讲一个问题，不面面俱到。
- **对事不对人**：批评指向文本与读者体验，不用嘲讽、羞辱式表达。
- **处方可执行**：每条处方给出可直接替换的改写句，不写「建议优化一下」。
- **不编事实**：改写不得新增无出处的事实、数字或亲测经历；需要补事实时标为「待核」。
- **保留作者声音**：风格冲突时以 `styles/<id>/DNA.md` 或用户明确偏好为准，不把文章改成编辑自己的腔调。
- **与机检互补**：`validate.py` 已报的 `editor-*` 规则（套话开头、硬求互动、无依据亲测、元信息泄漏、教程缺项、满屏粗体）在 `review.md` 末尾的机器体检表里，不要重复抄一遍，直接引用。

## 与流水线集成

```bash
python scripts/validate.py --dir <workspace>                 # 先过机检
python skills/editor-review/scripts/review.py --dir <workspace>   # 生成 review.md 骨架
# 模型填写判词/评分/问题/处方/标题候选，给用户确认
python skills/editor-review/scripts/review.py --dir <workspace> --backup --no-init  # 重写前备份
# 重写 article.md → validate.py → 可选去 AI 味 → build.py
```

`build.py` 的产物目录会归档 `review.md`（若存在），并随 `article.zip` 一起打包。
