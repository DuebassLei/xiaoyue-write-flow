# 小红书平台规范（文本草稿 + 图文卡片）

> 状态：**格式化文本草稿 + 图文卡片（HTML）已实现**；发布仍为预留通道。适配器接口在 `scripts/lib/platforms/xiaohongshu.py`，卡片渲染在 `scripts/lib/xhs_cards.py`。

## 当前能力

- `build.py --platform xiaohongshu` 生成 `dist/xiaohongshu.txt`：标题（≤20 字，超长提示并截断）+ 正文纯文本 + 话题标签待填位。
- `xhs_cards.py --dir <workspace>` 读 `assets/xhs-plan.json` → 产出 `dist/xhs/cards.html`（审阅页）+ `card-01.html`…（单页，1080×1440）+ `manifest.json`。
  - `--theme auto|editorial|notebook|techbrief|infographic|paper`：默认 `auto`，按 `artDirection.genre` 关键词匹配主题。
  - `--init` 从 `article.md` 生成 `assets/xhs-plan.json` 初稿（会自动带上 thread_pack 的 `b_i` source；仍需按 `skills/repurpose-xhs/SKILL.md` 改写）；`--force` 覆盖已有方案。
  - `--png`：可选，Playwright 截图（DPR 默认 2）；未安装则跳过，不影响 HTML 产物。
- `validate.py --dir <workspace>` 在平台为 `xiaohongshu` 时会顺带检查 `assets/xhs-plan.json`（`xhs-plan-*` 项，与 `xhs_cards.check_plan` 同一套规则）。
- `similarity.py --dir <workspace>` 对比母稿 `article.md` 与派生稿（`assets/xhs-plan.json`、`assets/repurpose-thread.json`）：字符 2-gram Dice 相似度，≥0.6 报 `repurpose-similarity`（warn）提示换角度重写；`validate.py` 有 workspace 时也会顺带跑。
- `publish.py --dir <workspace> --platform xiaohongshu` 会识别为**预留通道**并给出提示（不执行发布）。
- `dist/xiaohongshu.txt` 里图片仍只有 `[配图] alt（路径）` 占位；图文卡片走 xhs-plan 路线，不自动改写 `article.md`。

## 内容规范

- 标题 ≤20 字（含标点），不用营销号词。
- 正文 ≤1000 字（小红书硬上限），建议 300~700 字；短句 + 分隔符，口语化、真人感。
- 图片：图文卡片 3:4 = 1080×1440，5~8 张 = 1 封面 + 3~6 内容 + 1 尾页，首图为封面卡（`kind=cover`）。
- 标签：3~5 个，不带 `#`（输出时统一加）。
- 每张内容页带 `source`（thread_pack 块 id），尾页可空；行文案用 `亮点 | 一句话展开` 格式。

## 卡片主题（`scripts/lib/xhs_cards.py`）

| id | 中文 | 适合 |
| :--- | :--- | :--- |
| editorial | 编辑部画报 | 观点随笔 / 深度复盘 / 人物观察 |
| notebook | 批注手账 | 实操教程 / 避坑指南 / 工作流拆解 |
| techbrief | 技术简报 | 工具评测 / 工程架构 / 性能对比 |
| infographic | 信息图表 | 商业拆解 / 趋势报告 / 数据洞察 |
| paper | 日系暖纸 | 个人成长 / 读书笔记 / 生活体感 |

主题是纯数据（CSS 变量 token），新增主题只需往 `THEMES` 加一项。「文章题材 → 视觉方向」的对应关系见 `skills/repurpose-xhs/SKILL.md` 第 2 节。

## 开源借鉴

调研 GitHub 上的小红书图文开源项目后，落到本仓库的取舍：

| 项目 | 学到什么 | 本仓库怎么用 |
| :--- | :--- | :--- |
| [op7418/guizang-social-card-skill](https://github.com/op7418/guizang-social-card-skill) | 编辑部 × 瑞士两套视觉系统、28 种版式、10 套主题、单文件 HTML→PNG | 主题按数据组织（CSS 变量）；单文件自包含，不引外链字体/脚本 |
| [comeonzhj/Auto-Redbook-Skills](https://github.com/comeonzhj/Auto-Redbook-Skills) | 8 套主题、4 种分页模式（separator / auto-fit / auto-split / dynamic）、统一卡片结构（外背景 + 内主题层 + 内容层）、1080×1440 | 统一 `.xhs-card` 结构（top / main / foot）；分页落显式 `cards[]`（cover / content / end） |
| [vivy-yi/xiaohongshu-skills](https://github.com/vivy-yi/xiaohongshu-skills) | 139 个技能沉淀：标题框架（数字+承诺、好奇缺口、问题-方案、转变）、封面设计、图文版式 | 标题 ≤20 字硬校验；`check_plan` 检查标题/正文/标签/页数 |
| [lucasygu/redbook](https://github.com/lucasygu/redbook) | XHS CLI：卡片 1080×1440、DPR 2 截图 | `--png --scale 2`（Playwright，可选依赖） |
| [xpzouying/xiaohongshu-mcp](https://github.com/xpzouying/xiaohongshu-mcp) | MCP 发布通道（登录 / 发布 / 搜索） | 发布仍未接入，继续走预留通道 |

## 后续规划（TODO）

- [x] 图文卡片生成：把正文按屏切分为多张卡片图（统一模板/配色）。→ `scripts/xhs_cards.py`
- [x] 封面卡生成与尺寸适配（3:4）。→ 1080×1440，`kind=cover` 首屏
- [ ] 发布能力接入（账号授权 + 发布接口）。
- [x] 与公众号稿件的「一稿多平台」改写：相似度压至 0.6 以下。→ `scripts/similarity.py` + validators 的 `repurpose-similarity`

接入发布时遵循 `PlatformAdapter` 接口：`format()` / `build_assets()`（文本草稿）已就绪，补 `publish()` 并把 `publish_ready` 置为 `True`；图文卡片另走 `scripts/xhs_cards.py`。
