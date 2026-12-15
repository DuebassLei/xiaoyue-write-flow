# 微信排版主题开发规范 · 参考

本文件把五个来源的规则收敛成「能落到 `references/themes/*.json` 这一层」的检查清单。
原文口径冲突时以官方文档和 `verify-article-structure-spec` 为准；社区文章只作 warn 提醒。

| # | 来源 | 地址 |
| :-- | :--- | :--- |
| 1 | 微信公众平台编辑器插件开发规范 | https://developers.weixin.qq.com/doc/service/guide/product/plugin_spec.html |
| 2 | 微信公众平台编辑器插件开发规范（Markdown） | https://developers.weixin.qq.com/doc/service/guide/product/plugin_spec.md |
| 3 | wechatjs/verify-article-structure-spec（官方校验实现） | https://github.com/wechatjs/verify-article-structure-spec |
| 4 | wechat-article-checker - npm（官方规则前端实现） | https://www.npmjs.com/package/wechat-article-checker |
| 5 | 腾讯云开发者社区：微信公众号排版系统踩坑实录 | https://developer.cloud.tencent.com/article/2723731?policyId=1004 |

---

## 1. 《微信公众平台编辑器插件开发规范》要点

官方规范分四块：**CSS 属性** → **文章结构** → **字体** → **Dark Mode**。
前两块大部分针对真实 HTML；主题 JSON 只产出**内联 style 声明串**，能落到主题层的是下面标 ★ 的条目。

### 1.1 CSS 属性（1.x）

| 条款 | 规则 | 对主题 JSON 的影响 |
| :--- | :--- | :--- |
| 1.1 opacity | `img` 的 `opacity:0` + 叠 SVG 背景图，发布后无法改图 | ★ 检查 `opacity:0` |
| 1.2 caret-color | 光标颜色完全透明 | 主题不设 caret-color（主题层不适用） |
| 1.3 line-height | 容器 `line-height` 小于 `font-size`，多行文字重叠；**纯图片容器 / 单行文字不算违规** | ★ 检查 `line-height < font-size` |
| 1.4 width | 固定 px 宽度 → 居中不一致 / 溢出 / 宽度差异；豁免 `data-ignore-width` | ★ 提示 `width:Npx`（warn） |
| 1.5.1 height:0 | 容器 `height:0` → 移动端内容不可见 | ★ 检查 `height:0` |
| 1.5.2 内容溢出容器 | 实际高度超出容器 height | 需真实布局测量 → 官方 CLI |
| 1.6 text-align | `text-align:start/end` 与外层不一致 | ★ 检查 `text-align:start\|end` |
| 1.7 begin | 动画 begin 只有 touchstart 没 click | 主题不含动画 |
| 1.8 pre | pre 内容超宽又没开横向滚动 | 主题层不适用（代码块样式只设样式） |

### 1.2 文章结构（2.x）

- 2.1 嵌套层级限制 → `nest-level` 规则；主题 JSON 无法静态判断 → 官方 CLI
- 2.2 `span[leaf]` 节点规范 → `span-leaf` 规则（只能放行内元素）
- 2.3 `section[nodeleaf]` 节点规范 → `node-leaf` 规则（只允许指定组件 / img）

### 1.3 字体使用规范（3）

**核心原则：不建议设置任何字体族。** 移动端可能没预装 → 预览效果与真机不一致。
→ 主题层检查 `font-family`，级别 **warn**（官方是「不建议」，不是硬禁；现有 11 套都用了系统字体栈）。

### 1.4 Dark Mode（4.x）——重点

- **4.1.1 使用对比度适中的颜色** → 规则 `darkmode-low-contrast`；要算真实文字/背景色对比，主题层静态判不了 → 官方 CLI
- **4.1.2 如非必要，文字背景尽量不要使用渐变** → 规则 `darkmode-no-gradient`
  - 原文：渐变只对起止两色做转换，无法保证中间色在暗色模式可读；算法会先对渐变做 **mix 混合算成纯色**再转换
  - 官方提示文案：`文字背景尽量不要使用渐变（参考文档#4.1.2如非必要，文字背景尽量不要使用渐变）`
  - → 主题层出现 `linear-gradient(` / `radial-gradient(` / `conic-gradient(` = **error**（必改）
- **4.1.3 纯背景可以使用渐变**：渐变上方无文字时算法不动它 → 用渐变做纯装饰背景可以（但主题 JSON 的每个字段都挂文字，不适用）
- **4.2.1** 多段文字共享背景时，建议「背景容器 + 多文本节点」，不要逐文本设同样背景
- **4.2.2 保持正确的嵌套关系**：严禁绝对定位 / 变形破坏视觉与结构顺序 → 主题层 check `position:absolute` / `transform`（warn）
- **4.3.3 背景图片的补色机制**：背景图在暗色模式下会补色 → `background-image` 提示（warn）
- **4.4 SVG**：不要用图片承载纯文本
- **4.5.1 指定节点跳过算法转换**：节点可标 `data-no-dark`
- **4.5.2 不要使用 `!important`**：会使平台公共样式失效 → 主题层 **error**
- **4.6 豁免机制 `data-ignore-dm`**：节点加 `data-ignore-dm="规则名 规则名"`（空格分隔）
  - 可跳过：`low-contrast`、`text-bg-gradient`
  - 只对该节点生效，后代照常检测

> 主题 JSON 是**纯 CSS 字符串**，没有属性通道 → 无法在主题里写 `data-ignore-dm` / `data-ignore-width`。
> 主题层不留豁免：出现 error 就改 CSS（例如把渐变改成纯色 `background-color`）。

---

## 2. verify-article-structure-spec 的规则 id（官方实现）

官方仓库自带 CLI，基于 puppeteer 真浏览器测量，覆盖全部规则：

```bash
cd verify-article-structure-spec/cli
npm install
npm run check ./article.html          # 人读明细
npm run check ./article.html --json   # 机读 JSON
npm run dedupe ./article.html --out=./cleaned.html
# 退出码：0 通过 / 1 有违规 / 2 执行异常 → 可接 CI
```

规则 id（来自仓库 `cli/engine/rules-text.ts`）：

- **CSS**：`font-family`、`opacity`、`caret-color`、`line-height`、`text-align`、`height`、`width`、`animate-begin`、`height-nodisplay`、`line-height-overlapping`
- **结构**：`nest-level`、`node-leaf`、`span-leaf`
- **代码块**：`pre`
- **Dark Mode**：`darkmode-low-contrast`、`darkmode-no-gradient`
- **预留**：`redundant-node`

关键文案（与官方一致，直接搜这个锚点）：
`darkmode-no-gradient` → `文字背景尽量不要使用渐变（参考文档#4.1.2如非必要，文字背景尽量不要使用渐变）`
`darkmode-low-contrast` → `文字与背景色对比度太低（参考文档#4.1.1使用对比度适中的颜色）`

豁免属性：`data-ignore-dm`（低对比度 / 文字背景渐变）、`data-ignore-width`（宽度）。

---

## 3. wechat-article-checker（npm）

- 官方规则的独立前端实现，在浏览器里复现「结构异常」弹窗；
- 用法：把生成的 HTML 粘进它的页面，即可在**粘贴公众号之前**看到同样的告警；
- 定位：轻量自检 / 复现；严格门禁仍以官方 `verify-article-structure-spec` CLI 为准。

---

## 4. 腾讯云开发者社区《微信公众号排版系统踩坑实录》7 坑

社区经验，非官方规范。方向与官方一致时取官方；只在主题层作为 **warn** 提示。

| 坑 | 说法 | 处理 |
| :--- | :--- | :--- |
| 1 | 微信只认内联样式，`<style>` / class / id 全被过滤 | 主题 JSON 本来就输出内联 style，别新增 `<style>` |
| 2 | 微信会剥掉**最外层容器**的 background-color | 双层 `<section>` 包裹兜底（内层还在） |
| 3 | 微信会剥掉 `<p>` 标签的 background-color，`<span>` 保留 | 给带背景的 `<p>` 内容包一层 `<span>` |
| 4 | `linear-gradient`、`radial-gradient` 全部失效 | 取渐变第一个颜色当纯色 `background-color` |
| 5 | `rgba()` 半透明被过滤，只认 `#rrggbb` / `rgb(r,g,b)` | 把 rgba 与白底混成等效纯色 |
| 6 | `display:flex` / `display:grid` 被过滤 | 强制 `display:block` |
| 7 | 有 CSS 属性白名单，白名单外静默丢弃 | 只写白名单属性 |

---

## 5. 落到 theme JSON 的检查矩阵（`check_theme_spec.py`）

| rule id | 级别 | 触发（对 CSS 声明串） | 依据 |
| :--- | :--- | :--- | :--- |
| `no-important` | **error** | 出现 `!important` | 官方 4.5.2 |
| `no-text-bg-gradient` | **error** | 文字元素上出现 `linear/radial/conic-gradient(`（`hr`/`img` 无文字装饰除外，4.1.3） | 官方 4.1.2 / `darkmode-no-gradient` |
| `line-height-overlap` | **error** | `line-height` < `font-size`（px / %<100 / 无单位<1） | 官方 1.3 |
| `height-zero` | **error** | `height:0` | 官方 1.5.1 |
| `opacity-zero` | **error** | `opacity:0` | 官方 1.1 |
| `text-align-start-end` | **error** | `text-align:start` / `end` | 官方 1.6 |
| `font-family` | warn | 出现 `font-family` | 官方 3（不建议） |
| `fixed-width` | warn | `width:Npx` 固定宽度 | 官方 1.4 |
| `display-flex-grid` | warn | `display:flex` / `display:grid` | 腾讯坑 6 |
| `rgba-color` | warn | 颜色类属性里有 `rgba()`（`box-shadow` 不算） | 腾讯坑 5 |
| `background-image` | warn | 出现 `background-image:` | 官方 4.3.3 |
| `position-transform` | warn | `position:absolute` / `transform` | 官方 4.2.2 |
| `page-bg` | warn | `page` 字段带 background | 腾讯坑 2（外层会被剥） |
| `p-bg` | warn | `p` 字段带 background | 腾讯坑 3 |

**不静态检查（交给官方 CLI）**：`darkmode-low-contrast`、`width` 实测、`height-nodisplay`、`line-height-overlapping` 实测、
`nest-level`、`span-leaf`、`node-leaf`、`pre`。

```bash
# 主题层门禁（新增/改主题必跑）
python skills/wechat-theme-spec/scripts/check_theme_spec.py --theme <你的主题id>

# 构建后的成品再用官方 CLI 过一遍 DOM 级规则
python scripts/build.py --dir workspace/<文章目录>
git clone https://github.com/wechatjs/verify-article-structure-spec
cd verify-article-structure-spec/cli && npm install
npm run check <abs>/workspace/<文章目录>/dist/wechat.html --json
```

---

## 6. 新增排版主题的过关清单

1. 复制 `references/themes/olive-green.json` 为 `<主题id>.json`，改 CSS 声明串
2. 在 `references/themes/index.json` 的 `themes` 数组登记 `{id,label,description}`
3. `python scripts/theme_manager.py --validate` → 结构与字段校验
4. `python skills/wechat-theme-spec/scripts/check_theme_spec.py --theme <主题id>` → **0 error 才通过**
5. `python scripts/build.py` 构建后，用官方 `verify-article-structure-spec` CLI 抽检一次
6. 改了主题内容 → 重跑 `python scripts/export_site_themes.py`；如主题快照哈希变了，更新 `tests/test_markdown_themes.py` 的 `THEME_SNAPSHOTS`

> 修渐变的正解（参考已修的 handbook / standard）：`background:linear-gradient(transparent 62%,#F7E3D5 62%)`
> → `background-color:#F7E3D5;`。不要用 `data-ignore-dm` 给主题层开豁免（主题 JSON 没这个通道）。
