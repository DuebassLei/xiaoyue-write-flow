# -*- coding: utf-8 -*-
"""封面路径测试：标题拆行、内容关键词副信息、模板默认隐藏辅助文案、失败回退。"""
import subprocess
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import make_cover  # noqa: E402
from lib import cover as cover_mod  # noqa: E402

COVER_HTML = ROOT / "skills" / "cover-templates" / "editorial-blue" / "cover.html"

SAMPLE = """# GPT-6.3 Astra 新特点：它能自己加班了

## 一、声音和画面，不再先转成文字

正文。

## 二、持续模式，把试错时间也交出去

正文。

## 三、从给建议，到接走一整摊活

正文。
"""


def test_split_title_prefers_separator():
    assert cover_mod._split_title("GPT-6.3 Astra 实操：两小时交一份报告") == \
        ("GPT-6.3 Astra 实操", "两小时交一份报告")
    assert cover_mod._split_title("A｜B") == ("A", "B")


def test_split_title_short_stays_single_line():
    assert cover_mod._split_title("很短的标题") == ("很短的标题", "")


def test_generate_falls_back_to_plain_when_template_fails(tmp_path, monkeypatch):
    def boom(*args, **kwargs):
        raise OSError("no playwright")

    monkeypatch.setattr(cover_mod, "generate_template", boom)
    theme = {"page": "background-color:#F8F9FB;color:#14161A",
             "h2num": "background-color:#1B2CD6"}
    path = cover_mod.generate(tmp_path, "测试标题", theme)
    assert path.exists()
    assert path.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_extract_keywords_takes_article_content():
    assert cover_mod.extract_keywords(SAMPLE) == "声音和画面 · 持续模式 · 接走一整摊活"
    assert cover_mod.extract_keywords("# 只有标题\n\n没有小标题。") == ""


def test_default_subtitle_uses_article_keywords_not_style_label(article_workspace):
    ws = article_workspace(SAMPLE, style="human-voice")
    sub = cover_mod.default_subtitle(ws)
    assert sub == "声音和画面 · 持续模式 · 接走一整摊活"
    assert "人味写作风格" not in sub


def test_default_subtitle_prefers_meta_cover_sub(article_workspace):
    ws = article_workspace(SAMPLE, cover_sub="原生音视频 · 持续模式 · 专业交付 · 权限边界")
    assert cover_mod.default_subtitle(ws) == "原生音视频 · 持续模式 · 专业交付 · 权限边界"


def test_make_cover_defaults_to_content_keywords_and_hidden_auxiliary_copy(article_workspace, monkeypatch):
    ws = article_workspace(SAMPLE, style="human-voice")
    seen = {}

    def fake_template(workspace, title, out=None, **kwargs):
        seen.update(kwargs)
        target = Path(out) if out else Path(workspace) / "assets" / "cover.png"
        if not target.is_absolute():
            target = Path(workspace) / target
        target.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (1080, 460), "white").save(target)
        return target

    monkeypatch.setattr(cover_mod, "generate_template", fake_template)
    monkeypatch.setattr(sys, "argv", ["make_cover.py", "--dir", str(ws)])
    make_cover.main()

    assert seen["sub"] == "声音和画面 · 持续模式 · 接走一整摊活"
    assert "人味写作风格" not in seen["sub"]
    assert seen["badge"] == ""
    assert seen["kicker"] == ""
    assert seen["wm"] == ""


def test_template_has_no_generic_auxiliary_copy():
    html = COVER_HTML.read_text(encoding="utf-8")
    for legacy in ("建议收藏", "AI PROMPT COLLECTION", "豆包AI", "300条AI提示词", "20类应用场景"):
        assert legacy not in html
    assert 'id="badge" hidden' in html


def test_generate_template_passes_explicit_empty_badge_wm_kicker(tmp_path, monkeypatch):
    captured = {}

    def fake_run(cmd, **kwargs):
        captured["cmd"] = cmd
        out = Path(cmd[cmd.index("--out") + 1])
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(b"\x89PNG\r\n\x1a\n")
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(cover_mod.importlib.util, "find_spec", lambda name: object())
    monkeypatch.setattr(cover_mod.subprocess, "run", fake_run)

    path = cover_mod.generate_template(tmp_path, "主标题：副标题", sub="关键词一 · 关键词二")

    assert path is not None and path.exists()
    cmd = captured["cmd"]
    assert cmd[cmd.index("--badge") + 1] == ""
    assert cmd[cmd.index("--wm") + 1] == ""
    assert cmd[cmd.index("--kicker") + 1] == ""
    assert cmd[cmd.index("--sub") + 1] == "关键词一 · 关键词二"


def test_cover_templates_skill_doc_exists():
    doc = ROOT / "skills" / "cover-templates" / "SKILL.md"
    text = doc.read_text(encoding="utf-8")
    assert "name: xiaoyue-cover-templates" in text
    assert "editorial-blue" in text and "render.py" in text
