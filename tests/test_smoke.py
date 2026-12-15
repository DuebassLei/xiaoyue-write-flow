# -*- coding: utf-8 -*-
"""端到端冒烟：真实示例文章跑 validate → make_assets → build → publish(mock)。

CI 之前只跑单元测试，examples/demo-article 从未被真正验证；这里补上链路冒烟，
并断言配图路径命中了 CJK 字体（不会静默画方块）。
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

import publish
from lib import fonts, wechat_api, workspace

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "examples" / "demo-article"


def _run(script: str, *args: str):
    return subprocess.run(
        [sys.executable, str(ROOT / script), *args],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=180,
    )


@pytest.fixture
def demo_workspace(tmp_path):
    ws = tmp_path / "demo"
    shutil.copytree(DEMO, ws)
    meta = {
        "title": "把灵感变成一套插画：我的 AI 漫图工作流",
        "platform": "wechat",
        "theme": "olive-green",
        "style": "xiaoyue",
        "status": "draft",
    }
    (ws / "meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    return ws


def test_demo_article_full_pipeline(demo_workspace, monkeypatch, capsys):
    ws = demo_workspace

    result = _run("scripts/validate.py", "--dir", str(ws))
    assert result.returncode == 0, result.stdout + result.stderr

    result = _run("scripts/make_assets.py", "--dir", str(ws))
    assert result.returncode == 0, result.stdout + result.stderr
    assert (ws / "assets" / "cover.png").exists()
    assert list((ws / "assets" / "sections").glob("s*.png"))
    assert "assets/sections/" in (ws / "article.md").read_text(encoding="utf-8")
    # 配图真实命中 CJK 字体，而不是豆腐块
    assert fonts.find_cjk_font().is_file()

    result = _run("scripts/build.py", "--dir", str(ws))
    assert result.returncode == 0, result.stdout + result.stderr
    html = (ws / "dist" / "wechat.html").read_text(encoding="utf-8")
    assert "data:image/jpeg;base64," in html
    assert (ws / "dist" / "preview.html").exists()

    monkeypatch.setattr(wechat_api, "get_access_token", Mock(return_value="token"))
    monkeypatch.setattr(
        wechat_api, "upload_content_image",
        Mock(return_value="https://example.invalid/cdn.png"))
    monkeypatch.setattr(wechat_api, "add_thumb_material", Mock(return_value="cover-id"))
    add = Mock(return_value="media-id")
    monkeypatch.setattr(wechat_api, "add_draft", add)
    monkeypatch.setattr(sys, "argv", [
        "publish.py", "--dir", str(ws), "--appid", "fake-id", "--appsecret", "fake-secret",
    ])
    publish.main()

    add.assert_called_once()
    meta = workspace.load_meta(ws)
    assert meta["draft_media_id"] == "media-id"
    assert meta["status"] == "draft_pushed"
    assert "已新建草稿" in capsys.readouterr().out
