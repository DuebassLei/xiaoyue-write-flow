import json
import re
import sys
from html.parser import HTMLParser

import pytest
from PIL import Image

import build
import validate
from lib import workspace


@pytest.mark.parametrize("inline", [True, False])
def test_preview_uses_h1_and_has_no_external_runtime(article_workspace, monkeypatch, inline, run_node):
    title = '预览 & "中文" __XY_THEMES__'
    ws = article_workspace(
        f"# {title}\n\n正文保留 __XY_THEMES__。\n\n![图片](assets/photo.png)\n", draft_media_id="existing",
    )
    Image.new("RGB", (2, 2), "black").save(ws / "assets" / "photo.png")
    flags = [] if inline else ["--no-inline-images"]
    monkeypatch.setattr(sys, "argv", ["build.py", "--dir", str(ws), *flags])
    build.main()

    dist = ws / "dist"
    preview = (dist / "preview.html").read_text(encoding="utf-8")
    meta = workspace.load_meta(ws)
    assert meta["title"] == title and meta["status"] == "draft_pushed"
    assert json.loads(re.search(r"\bconst TITLE\s*=\s*(.+?);", preview)[1]) == title
    assert set(re.findall(r"__XY_[A-Z_]+__", preview)) == {"__XY_THEMES__"}

    class OfflineAssets(HTMLParser):
        def __init__(self):
            super().__init__()
            self.scripts = []
            self.in_script = False

        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            assert tag != "link" or attrs.get("rel") != "stylesheet" or not attrs.get("href")
            if tag == "script":
                assert not attrs.get("src")
                self.in_script = True

        def handle_data(self, data):
            if self.in_script:
                self.scripts.append(data)

        def handle_endtag(self, tag):
            if tag == "script":
                self.in_script = False

    assets = OfflineAssets()
    assets.feed(preview)
    result = run_node('''
        const fs = require('node:fs');
        const vm = require('node:vm');
        const nodes = new Map();
        const document = {
            getElementById(id) {
                if (!nodes.has(id)) nodes.set(id, { appendChild() {}, addEventListener() {} });
                return nodes.get(id);
            },
            createElement() { return {}; },
            addEventListener() {},
        };
        const context = vm.createContext({ window: {}, document, URL });
        for (const script of JSON.parse(fs.readFileSync(0, 'utf8'))) {
            vm.runInContext(script, context);
        }
        process.stdout.write(JSON.stringify({
            title: document.title,
            heading: nodes.get('pageTitle').textContent,
            article: nodes.get('paper').innerHTML,
        }));
    ''', assets.scripts)
    src = "data:image/jpeg;base64," if inline else "../assets/photo.png"
    assert result["title"] == f"{title} · 预览" and result["heading"] == title
    assert "正文保留 __XY_THEMES__。" in result["article"]
    assert f'src="{src}' in result["article"]
    assert src in (dist / "wechat.html").read_text(encoding="utf-8")
    blocks = json.loads((dist / "blocks.json").read_text(encoding="utf-8"))
    assert blocks[-1]["src"] == "assets/photo.png"


def test_preview_falls_back_to_meta_title_without_h1(article_workspace, monkeypatch):
    ws = article_workspace("只有正文。\n", title="原有标题")
    monkeypatch.setattr(sys, "argv", ["build.py", "--dir", str(ws)])
    build.main()
    preview = (ws / "dist" / "preview.html").read_text(encoding="utf-8")
    assert json.loads(re.search(r"\bconst TITLE\s*=\s*(.+?);", preview)[1]) == "原有标题"
    assert workspace.load_meta(ws)["title"] == "原有标题"


def test_build_one_off_theme_and_platform_do_not_persist(article_workspace, monkeypatch):
    ws = article_workspace("# 标题\n\n正文。\n", platform="wechat", theme="olive-green")
    monkeypatch.setattr(sys, "argv", [
        "build.py", "--dir", str(ws), "--platform", "xiaohongshu", "--theme", "ink-minimal",
    ])
    build.main()
    meta = workspace.load_meta(ws)
    assert meta["platform"] == "wechat" and meta["theme"] == "olive-green"
    assert (ws / "dist" / "xiaohongshu.txt").exists()


def test_build_packs_titles_and_prompts_into_dist(article_workspace, monkeypatch):
    ws = article_workspace("# 标题\n\n正文。\n")
    (ws / "assets" / "title-candidates.md").write_text("# 备选标题\n\n1. 候选A\n", encoding="utf-8")
    (ws / "assets" / "cover-prompt.md").write_text("# 封面提示词\n\n```text\ncover prompt\n```\n", encoding="utf-8")
    (ws / "assets" / "fig-plan.md").write_text("# 章节插画计划\n\n```text\nfig prompt\n```\n", encoding="utf-8")

    monkeypatch.setattr(sys, "argv", ["build.py", "--dir", str(ws)])
    build.main()

    packed = (ws / "dist" / "prompts.md").read_text(encoding="utf-8")
    assert "## 备选标题" in packed and "候选A" in packed
    assert "## 封面提示词" in packed and "cover prompt" in packed
    assert "## 配图提示词" in packed and "fig prompt" in packed


def test_build_marks_missing_prompt_materials(article_workspace, monkeypatch):
    ws = article_workspace("# 标题\n\n正文。\n")
    (ws / "assets" / "cover-prompt.md").write_text("# 封面提示词\n\n封面正文\n", encoding="utf-8")

    monkeypatch.setattr(sys, "argv", ["build.py", "--dir", str(ws)])
    build.main()

    packed = (ws / "dist" / "prompts.md").read_text(encoding="utf-8")
    assert "封面正文" in packed
    assert "未生成" in packed  # 备选标题 / 配图提示词缺失时给出生成命令


def test_fix_cli_uses_meta_style_or_override_and_preserves_dry_run(article_workspace, monkeypatch, capsys):
    original = (
        "# 标题\n\n先看！再看！真好——我记下。  \n\n"
        "包含 `print('!——')` 和 [页面](https://example.invalid/a!b)。\n\n"
        "![](assets/cover_art.png)\n\n```text\n保留！——  \n```\n"
    )
    ws = article_workspace(original, style="human-voice")
    article = ws / "article.md"
    argv = ["validate.py", "--dir", str(ws), "--fix"]

    def run(*flags):
        monkeypatch.setattr(sys, "argv", [*argv, *flags])
        with pytest.raises(SystemExit):
            validate.main()
        return capsys.readouterr().out

    output = run("--dry-run")
    assert "+先看！再看。真好，我记下。" in output
    assert article.read_text(encoding="utf-8") == original
    assert not (ws / "article.md.bak").exists()

    overridden = run("--style", "xiaoyue", "--dry-run")
    assert "+先看！再看！真好——我记下。" in overridden
    run()
    fixed = article.read_text(encoding="utf-8")
    assert fixed == original.replace("再看！真好——我记下。  ", "再看。真好，我记下。").replace("![](", "![cover art](")
    assert (ws / "article.md.bak").read_text(encoding="utf-8") == original


def test_fix_splits_paragraphs_by_style_limit_without_changing_words():
    sentence = "这是一条有完整结尾的句子。"
    source = sentence * 3 + "\n"
    length = len(sentence)
    fixed, changes = validate._apply_fixes(source, {"rhythm": {"max_para_chars": length * 2}})
    assert fixed == sentence * 2 + "\n\n" + sentence + "\n"
    assert changes["拆分超长段"] == 1
    assert validate._apply_fixes(source, {"rhythm": {"max_para_chars": length * 3}})[0] == source
