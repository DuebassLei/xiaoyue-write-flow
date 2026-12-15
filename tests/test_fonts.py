# -*- coding: utf-8 -*-
"""中文字体解析：必须命中真实 CJK 字体、字号生效、缺字体时明确报错。"""
import pytest
from PIL import Image, ImageDraw

from lib import fonts


def _render(ch: str) -> bytes:
    img = Image.new("L", (72, 72), 0)
    ImageDraw.Draw(img).text((0, 0), ch, font=fonts.load_font(48), fill=255)
    return img.tobytes()


def test_cjk_font_is_found_and_size_is_honored():
    path = fonts.find_cjk_font()
    assert path.is_file()
    assert fonts.load_font(48).size == 48


def test_chinese_glyphs_are_not_tofu():
    # 若回落到 load_default()，不同汉字会渲染成同一块方块（字节完全相同）
    assert _render("中") != _render("文")


def test_missing_font_raises_instead_of_silent_fallback(monkeypatch):
    monkeypatch.setattr(fonts, "_candidates", lambda **kwargs: [])
    fonts.find_cjk_font.cache_clear()
    try:
        with pytest.raises(fonts.FontNotFoundError):
            fonts.load_font(24)
    finally:
        fonts.find_cjk_font.cache_clear()
