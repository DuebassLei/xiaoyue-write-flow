---
name: wechat-theme-spec
description: 微信排版主题开发规范校验。新增或修改 references/themes/*.json 排版主题时，按《微信公众平台编辑器插件开发规范》与 verify-article-structure-spec 的规则做静态体检，0 error 才能登记。触发词：新增排版主题、校验排版主题、主题规范、主题合规、主题体检、wechat theme spec。
---

# 微信排版主题开发规范校验

## 定位

排版主题是**纯 CSS 声明字符串**（`references/themes/<id>.json`）。官方规范针对真实 HTML，
本子技能把它收敛成**能在主题 JSON 层静态检查**的那部分规则，并给出可执行的门禁脚本：

- 完整规则与出处：[references/wechat-theme-spec.md](references/wechat-theme-spec.md)
- 门禁脚本：`scripts/check_theme_spec.py`

**新增主题必须先过这一关：`error = 0` 才算通过。**

## 何时使用

- 新增一套排版主题（改 `references/themes/<id>.json`）前/后
- 修改现有主题的 CSS 字符串后
- 审查主题改动、排查公众号粘贴后的排版异常

## 用法

```bash
python skills/wechat-theme-spec/scripts/check_theme_spec.py                    # 全量 11 套
python skills/wechat-theme-spec/scripts/check_theme_spec.py --theme handbook   # 单套
python skills/wechat-theme-spec/scripts/check_theme_spec.py --json             # 机读
python skills/wechat-theme-spec/scripts/check_theme_spec.py --verbose          # 展开 warn 明细
```

退出码：`0` 无 error｜`1` 有 error（阻断）｜`2` 参数/读取错误。

门禁会扫描 `references/themes/*.json` 全部文件：磁盘上存在但未登记 `index.json` 的主题会报
`unregistered-theme` error，且 `scripts/lib/theme.py` 也不会加载它。CI（`.github/workflows/tests.yml`）
在跑 pytest 前会执行一次全量门禁。

## 规则速查（error 必改，warn 只是提醒）

| rule id | 级别 | 触发 | 依据 |
| :--- | :--- | :--- | :--- |
| `no-text-bg-gradient` | **error** | 文字元素上出现 `linear/radial/conic-gradient(`（`hr`/`img` 无文字装饰除外，4.1.3） | 官方 4.1.2 / `darkmode-no-gradient` |
| `no-important` | **error** | `!important` | 官方 4.5.2 |
| `line-height-overlap` | **error** | `line-height` < `font-size` | 官方 1.3 |
| `height-zero` | **error** | `height:0` | 官方 1.5.1 |
| `opacity-zero` | **error** | `opacity:0` | 官方 1.1 |
| `text-align-start-end` | **error** | `text-align:start` / `end` | 官方 1.6 |
| `font-family` `fixed-width` `display-flex-grid` `rgba-color` `background-image` `position-transform` `page-bg` `p-bg` | warn | 见参考第 5 节 | 官方/腾讯踩坑（社区经验） |

### 三条最常踩的坑

1. **文字背景不要渐变**：`background:linear-gradient(transparent 62%, #F7E3D5 62%)` 会命中
   `darkmode-no-gradient`（暗色模式把渐变 mix 成纯色，带透明度更不可控）。
   改成纯色：`background-color:#F7E3D5;` → 官方 4.1.2。
2. **不要 `!important`**：会让平台公共样式和 Dark Mode 覆盖失效 → 官方 4.5.2。
3. **line-height 不能小于 font-size**：多行文字会重叠 → 官方 1.3。

## 官方还有一半规则需要真浏览器

`darkmode-low-contrast`（对比度）、`width` 实测、`height-nodisplay`、`line-height-overlapping` 实测、
`nest-level`、`span-leaf`、`node-leaf`、`pre` —— 这些要靠官方 CLI 对**构建后的 HTML** 跑：

```bash
python scripts/build.py --dir workspace/<文章目录>
# 官方：https://github.com/wechatjs/verify-article-structure-spec
cd verify-article-structure-spec/cli && npm install
npm run check <abs>/workspace/<文章目录>/dist/wechat.html --json
# 退出码 0 通过 / 1 有违规 / 2 执行异常；也可用 npm 的 wechat-article-checker 在浏览器里自检
```

## 豁免与边界

- 官方豁免：节点加 `data-ignore-dm="low-contrast text-bg-gradient"`（空格分隔、只对本节点生效）、
  `data-ignore-width`、`data-no-dark`。
- **主题 JSON 只有 CSS 字符串，没有属性通道** → 主题层不能写这些属性；出现 error 就改 CSS，不要想豁免。
- 主题是数据，新增无需改渲染代码；改完要重跑 `python scripts/export_site_themes.py`，
  必要时更新 `tests/test_markdown_themes.py` 的 `THEME_SNAPSHOTS`。

## 与主流程的接力

新增排版主题的四步流程里，必须在 `theme_manager.py --validate` 之后跑本门禁：

```bash
python scripts/theme_manager.py --validate                       # 结构/字段
python skills/wechat-theme-spec/scripts/check_theme_spec.py --theme <id>   # 规范（0 error 才过）
```

## 来源

- 微信公众平台编辑器插件开发规范：https://developers.weixin.qq.com/doc/service/guide/product/plugin_spec.html
- 微信公众平台编辑器插件开发规范（Markdown）：https://developers.weixin.qq.com/doc/service/guide/product/plugin_spec.md
- wechatjs/verify-article-structure-spec：https://github.com/wechatjs/verify-article-structure-spec
- wechat-article-checker：https://www.npmjs.com/package/wechat-article-checker
- 腾讯云开发者社区：微信公众号排版系统踩坑实录：https://developer.cloud.tencent.com/article/2723731?policyId=1004
