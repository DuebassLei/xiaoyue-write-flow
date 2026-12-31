import base64
import io
import os
from datetime import datetime
from unittest.mock import Mock

import pytest
from PIL import Image

from lib import inline_images as images, workspace


def test_same_minute_workspace_collisions_preserve_articles(tmp_path, monkeypatch):
    class FixedDateTime(datetime):
        @classmethod
        def now(cls):
            return cls(2026, 4, 2, 12, 30)

    monkeypatch.setattr(workspace, "WORKSPACE_DIR", tmp_path)
    monkeypatch.setattr(workspace, "datetime", FixedDateTime)
    first = workspace.create_workspace("Ａ／中文", style="human-voice")
    (first / "article.md").write_text("不可覆盖的原稿", encoding="utf-8")
    second = workspace.create_workspace("A/中文")
    third = workspace.create_workspace("A/中文")

    assert [ws.name for ws in (first, second, third)] == [
        "20260402-1230-A-中文", "20260402-1230-A-中文-2", "20260402-1230-A-中文-3",
    ]
    assert (first / "article.md").read_text(encoding="utf-8") == "不可覆盖的原稿"
    assert workspace.load_meta(first)["style"] == "human-voice"
    assert (third / "assets").is_dir() and (third / "dist").is_dir()


def test_workspace_resolves_explicit_path_name_slug_and_latest(tmp_path, monkeypatch):
    root = tmp_path / "workspaces"
    root.mkdir()
    monkeypatch.setattr(workspace, "WORKSPACE_DIR", root)
    with pytest.raises(FileNotFoundError):
        workspace.resolve_workspace(None)

    older = root / "20260401-1200-同题"
    latest = root / "20260402-1200-同题"
    for ws in (older, latest):
        ws.mkdir()
        (ws / "article.md").touch()
        (ws / "meta.json").write_text('{"slug":"同题"}', encoding="utf-8")
    (root / "20260403-1200-not-a-directory").touch()
    explicit = tmp_path / "显式路径"
    explicit.mkdir()
    (explicit / "article.md").touch()
    (explicit / "meta.json").write_text("{}", encoding="utf-8")

    assert workspace.resolve_workspace(str(explicit)).resolve() == explicit
    assert workspace.resolve_workspace(older.name).resolve() == older
    assert workspace.resolve_workspace("20260401").resolve() == older
    assert workspace.resolve_workspace("同题").resolve() == latest
    assert workspace.resolve_workspace(None).resolve() == latest
    with pytest.raises(FileNotFoundError):
        workspace.resolve_workspace("unknown")


def decode_jpeg(src):
    prefix, data = src.split(",", 1)
    assert prefix == "data:image/jpeg;base64"
    return Image.open(io.BytesIO(base64.b64decode(data, validate=True)))


def test_image_cache_width_quality_and_file_changes(tmp_path, monkeypatch):
    path = tmp_path / "transparent.png"
    Image.new("RGBA", (40, 20), (255, 0, 0, 0)).save(path)
    blocks = [{"type": "img", "src": path.name, "alt": "原图"}]
    encode = Mock(wraps=images._encode)
    monkeypatch.setattr(images, "_encode", encode)

    first = images.inline_images(blocks, tmp_path, max_width=20, quality=85)
    with decode_jpeg(first[0]["src"]) as jpeg:
        assert jpeg.format == "JPEG" and jpeg.mode == "RGB"
        assert jpeg.size == (20, 10)
        assert jpeg.getpixel((0, 0)) == (255, 255, 255)
    assert first[0]["alt"] == "原图" and blocks[0]["src"] == path.name
    assert images.inline_images(blocks, tmp_path, max_width=20, quality=85) == first
    assert encode.call_count == 1

    wider = images.inline_images(blocks, tmp_path, max_width=80, quality=85)
    with decode_jpeg(wider[0]["src"]) as jpeg:
        assert jpeg.size == (40, 20)
    images.inline_images(blocks, tmp_path, max_width=20, quality=60)
    assert encode.call_count == 3

    original_mtime = path.stat().st_mtime_ns
    Image.new("RGB", (40, 20), "black").save(path)
    os.utime(path, ns=(original_mtime, original_mtime + 2_000_000_000))
    modified = images.inline_images(blocks, tmp_path, max_width=20, quality=85)
    with decode_jpeg(modified[0]["src"]) as jpeg:
        assert jpeg.getpixel((0, 0)) == (0, 0, 0)
    assert encode.call_count == 4


def test_missing_image_becomes_visible_note_and_external_is_untouched(tmp_path, capsys):
    blocks = [{"type": "img", "src": src, "alt": "说明"} for src in (
        "missing.png", "https://example.invalid/example.png", "data:image/png;base64,AA==",
    )]
    result = images.inline_images(blocks, tmp_path)
    # 不存在的本地图不再静默保留坏路径：变成可见的缺图提示
    assert result[0] == {"type": "p", "runs": [{"text": "（缺图：说明）"}]}
    # 外链与已内联图片保持原样
    assert result[1:] == blocks[1:]
    assert "missing.png" in capsys.readouterr().err
    assert not (tmp_path / "dist").exists()


def test_wechat_image_spec_and_export(tmp_path):
    """公众号配图：宽≤1080、不放大原图、img 带 width/height、导出 JPG 文件。"""
    import lib.markdown as md
    from lib.renderer import render_article
    from lib.theme import load_theme

    big = tmp_path / "big.png"
    Image.new("RGB", (2400, 1300), (30, 80, 60)).save(big)
    small = tmp_path / "small.png"
    Image.new("RGB", (600, 400), (200, 200, 200)).save(small)
    (tmp_path / "article.md").write_text(
        "# 标题\n\n![大图](big.png)\n\n![小图](small.png)\n", encoding="utf-8")

    blocks = md.parse((tmp_path / "article.md").read_text(encoding="utf-8"))
    inlined = images.inline_images(blocks, tmp_path)
    with decode_jpeg(inlined[1]["src"]) as im:
        assert im.size == (1080, 585)  # 大图缩到 1080 等比
    assert inlined[1]["w"] == 1080 and inlined[1]["h"] == 585
    assert inlined[2]["w"] == 600 and inlined[2]["h"] == 400  # 小图不放大

    html = render_article(inlined, load_theme("warm-paper"))
    assert 'width="1080"' in html and 'height="585"' in html
    assert 'width="600"' in html and 'height="400"' in html

    out = images.export_wechat_images(tmp_path, tmp_path / "dist" / "wechat-images")
    assert len(out) == 2
    for item in out:
        p = tmp_path / "dist" / item["file"]
        assert p.is_file() and p.suffix == ".jpg"
        assert item["bytes"] <= images.DEFAULT_MAX_KB * 1024
        assert item["width"] <= images.DEFAULT_MAX_WIDTH
