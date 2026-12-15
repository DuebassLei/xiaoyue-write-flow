# -*- coding: utf-8 -*-
"""封面模板路径测试：标题拆行 + 模板失败回退纯色版。"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from lib import cover as cover_mod  # noqa: E402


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
