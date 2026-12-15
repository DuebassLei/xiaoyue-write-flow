import hashlib

import pytest

from lib import markdown, renderer, theme


SAMPLE = '''# 将 1 < 2 写成文章

**粗体**、*斜体*、==高亮==、++下划线++、`x < 1` 和 [参考](https://example.invalid/ref)。

## 章节一
正文第二段。

### 子标题
> 普通引用
> 下一行

> [!QUOTE] **一句话**

> [!WARN] 小心
> 再确认

::: note
这是备注。
:::

- 项目甲
+ 项目乙
* 项目丙

3. 有序甲
4. 有序乙

---

## 章节二
![配图](assets/cover.png "图注")

```python
  x = "<code>"
```

```提示词
请写一个例子。
```
'''


def test_supported_markdown_blocks_and_inline_runs():
    blocks = markdown.parse(SAMPLE)
    assert [b["type"] for b in blocks] == [
        "title", "p", "h2", "p", "h3", "quote", "golden", "callout", "callout", "ul", "ol",
        "hr", "h2", "img", "code", "code",
    ]
    assert markdown.extract_title(blocks) == "将 1 < 2 写成文章"
    assert blocks[1]["runs"] == [
        {"text": "粗体", "bold": True}, {"text": "、"}, {"text": "斜体", "italic": True},
        {"text": "、"}, {"text": "高亮", "highlight": True}, {"text": "、"},
        {"text": "下划线", "underline": True}, {"text": "、"}, {"text": "x < 1", "code": True},
        {"text": " 和 "}, {"text": "参考", "link": "https://example.invalid/ref"}, {"text": "。"},
    ]
    assert blocks[5]["runs"] == [{"text": "普通引用 下一行"}]
    assert blocks[6]["runs"] == [{"text": "一句话", "bold": True}]
    assert [(b["variant"], b["blocks"]) for b in blocks[7:9]] == [
        ("warn", [{"type": "p", "runs": [{"text": "小心 再确认"}]}]),
        ("note", [{"type": "p", "runs": [{"text": "这是备注。"}]}]),
    ]
    assert [item[0]["text"] for item in blocks[9]["items"]] == ["项目甲", "项目乙", "项目丙"]
    assert [item[0]["text"] for item in blocks[10]["items"]] == ["有序甲", "有序乙"]
    assert blocks[-3] == {"type": "img", "src": "assets/cover.png", "alt": "配图", "caption": "图注"}
    assert blocks[-2:] == [
        {"type": "code", "lang": "python", "text": '  x = "<code>"'},
        {"type": "code", "lang": "提示词", "text": "请写一个例子。"},
    ]


EDGE_CASES = [
    (" \r\n\t\r", []),
    ("甲\r\n  乙  \r丙\n\n*未闭合", [
        {"type": "p", "runs": [{"text": "甲乙丙"}]},
        {"type": "p", "runs": [{"text": "*未闭合"}]},
    ]),
    ("```c++\r\n  # 代码不是标题\r\n\r\n  ![文本](code.png)", [
        {"type": "code", "lang": "c++", "text": "  # 代码不是标题\n\n  ![文本](code.png)"},
    ]),
    ('```js title="a.js"\nconst a = 1;\n```', [
        {"type": "code", "lang": "js", "text": "const a = 1;"},
    ]),
    (":::\n  **正文**\n  第二行", [
        {"type": "callout", "variant": "tip",
         "blocks": [{"type": "p", "runs": [{"text": "正文", "bold": True}, {"text": "第二行"}]}]},
    ]),
    ("::: tip\n第一段\n\n- 甲\n- 乙\n\n第二段\n:::", [
        {"type": "callout", "variant": "tip", "blocks": [
            {"type": "p", "runs": [{"text": "第一段"}]},
            {"type": "ul", "items": [[{"text": "甲"}], [{"text": "乙"}]]},
            {"type": "p", "runs": [{"text": "第二段"}]},
        ]},
    ]),
    ("::: tip\n未闭合也不要吞掉后文\n\n## 后一节\n正文", [
        {"type": "callout", "variant": "tip",
         "blocks": [{"type": "p", "runs": [{"text": "未闭合也不要吞掉后文"}]}]},
        {"type": "h2", "text": "后一节"},
        {"type": "p", "runs": [{"text": "正文"}]},
    ]),
    ('前 ![行内图](assets/inline.png "小注") 后', [
        {"type": "p", "runs": [
            {"text": "前 "},
            {"text": "行内图", "image": "assets/inline.png", "caption": "小注"},
            {"text": " 后"},
        ]},
    ]),
    ("![](assets/no-caption.jpg)\n***\n___\n４. 项", [
        {"type": "img", "src": "assets/no-caption.jpg", "alt": "", "caption": ""},
        {"type": "hr"}, {"type": "hr"}, {"type": "ol", "items": [[{"text": "项"}]]},
    ]),
    ("> [!UNKNOWN] 原样保留", [{"type": "quote", "runs": [{"text": "[!UNKNOWN] 原样保留"}]}]),
]


@pytest.mark.parametrize("source, expected", EDGE_CASES)
def test_markdown_edge_cases(source, expected):
    assert markdown.parse(source) == expected


def test_first_h1_wins_and_headings_are_optional():
    assert markdown.extract_title(markdown.parse("## 小节\n# 第一标题\n# 第二标题")) == "第一标题"
    assert markdown.extract_title(markdown.parse("## 小节"), "备用标题") == "备用标题"


def test_blocks_round_trip_for_supported_markdown():
    blocks = markdown.parse(SAMPLE)
    assert markdown.parse(markdown.to_markdown(blocks)) == blocks


def test_python_and_shared_js_parse_the_same_blocks(run_node):
    inputs = [SAMPLE, *(source for source, _ in EDGE_CASES)]
    script = '''
        const fs = require('node:fs');
        const vm = require('node:vm');
        const window = {};
        vm.runInNewContext(fs.readFileSync('site/assets/markdown.js', 'utf8'), { window });
        const inputs = JSON.parse(fs.readFileSync(0, 'utf8'));
        process.stdout.write(JSON.stringify(inputs.map(md => window.XY_MARKDOWN.parse(md))));
    '''
    assert run_node(script, inputs) == [markdown.parse(source) for source in inputs]


THEME_SNAPSHOTS = {
    "olive-green": "09ca145bc94008691c85455fed119f9bc46d2c285db6fad992b9b9ff917bdbc8",
    "ink-minimal": "8e0144ed270ed5defe14884f235659957ef029b95f6a4fdbf5cf3769c96031dc",
    "warm-paper": "11a107c03a0f918f45c5b9f7128a3658d3992b22213298a46c6dd64b3a5df6ab",
    "handbook": "b72ac88db38fcdbb92ad8fa605af42432b1e0622664f1915d71210286a1cb910",
    "standard": "275650b51baa346475851ff48815ac2da1208ae88f99a82dd77108e544c38757",
    "magazine": "a8175b6e78104fa1907726671e5ddb6fe9307f5e199f64fe55522fa31c04e4f1",
    "minimal": "b00e91dfafbd9452fdb5b38216b8e0043d7e593c082e26d1f4f5d83853fa8e11",
    "geek": "f9c6105c873e2bb29fcd6cba6e62027b6636de56513eab9c3a505d5d22300af2",
    "neo": "22418f75a8d9d238b767680677ce61f4b06ea47721ae10179d06790906616210",
    "zen": "3c8227feb7958efc8421311e90e445576cdcece4672e8a4e11a921ca9d632ced",
    "bento": "65202475d6b57a4083ca688a9daf57c7d015f6926ff2adf8f5ceffa73c31aad3",
}


def test_theme_snapshots_cover_all_registered_themes():
    assert set(THEME_SNAPSHOTS) == {entry["id"] for entry in theme.list_themes()}


@pytest.mark.parametrize("theme_id, digest", THEME_SNAPSHOTS.items())
def test_theme_render_snapshot(theme_id, digest):
    html = renderer.render_article(markdown.parse(SAMPLE), theme.load_theme(theme_id))
    assert "将 1 &lt; 2 写成文章" in html
    assert 'src="assets/cover.png" alt="配图"' in html
    assert hashlib.sha256(html.encode("utf-8")).hexdigest() == digest


def test_prompt_copy_button_is_preview_only():
    blocks = markdown.parse(SAMPLE)
    th = theme.load_theme("olive-green")
    assert "复制提示词" in renderer.render_article(blocks, th)
    plain = renderer.render_article(blocks, th, interactive=False)
    assert "复制提示词" not in plain and "xy-copy" not in plain
    assert "提示词" in plain


def test_h2_manual_number_is_reused_instead_of_doubled():
    import re
    blocks = markdown.parse(
        "# 标题\n\n## 一｜开场\n正文 **重点**。\n\n## 普通标题\n**重点**。\n")
    html = renderer.render_article(blocks, theme.load_theme("standard"))
    h2s = re.findall(r"<h2.*?</h2>", html)
    assert ">一</span>" in h2s[0] and "01" not in h2s[0]
    assert ">02</span>" in h2s[1]


def test_callout_keeps_multiple_paragraphs_and_lists():
    blocks = markdown.parse(
        "# 标题\n\n::: tip\n第一段。\n\n- 甲\n- 乙\n\n第二段。\n:::\n")
    html = renderer.render_article(blocks, theme.load_theme("olive-green"))
    assert html.count("第一段。") == 1 and html.count("第二段。") == 1
    assert "<ul" in html and "甲" in html and "乙" in html


def test_inline_image_is_rendered_instead_of_bang_link():
    blocks = markdown.parse('# 标题\n\n前 ![行内图](assets/inline.png "小注") 后\n')
    html = renderer.render_article(blocks, theme.load_theme("olive-green"))
    assert '<img src="assets/inline.png" alt="行内图"' in html
    assert "![" not in html


def test_xiaohongshu_keeps_images_callouts_golden_and_code(capsys):
    from lib.platforms.xiaohongshu import XiaohongshuAdapter

    blocks = markdown.parse(
        "# 这是一个明显超过二十个字的小红书标题用于测试截断\n\n"
        "::: tip\n提示正文\n:::\n\n"
        "> [!QUOTE] 金句\n\n"
        "```python\nprint(1)\n```\n\n"
        "![配图](assets/a.png)\n")
    note = XiaohongshuAdapter().format(blocks, theme.load_theme("olive-green"))
    assert "【提示】提示正文" in note
    assert "「金句」" in note
    assert "print(1)" in note
    assert "[配图] 配图（assets/a.png）" in note
    assert "超过 20 字上限" in capsys.readouterr().err


def test_wechat_format_uses_non_interactive_render():
    from lib.platforms.wechat import WechatAdapter

    blocks = markdown.parse(SAMPLE)
    html = WechatAdapter().format(blocks, theme.load_theme("olive-green"))
    assert "复制提示词" not in html
    assert "提示词" in html
