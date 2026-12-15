# -*- coding: utf-8 -*-
import json
import sys
from unittest.mock import Mock

import pytest

import publish
from lib import theme as theme_mod, wechat_api, workspace


@pytest.fixture
def wx(monkeypatch, tmp_path):
    monkeypatch.setattr(wechat_api, "CONFIG_PATH", tmp_path / "config.json")
    monkeypatch.setattr(wechat_api, "get_access_token", Mock(return_value="token"))
    monkeypatch.setattr(wechat_api, "upload_content_image", Mock(return_value="https://example.invalid/cdn.png"))
    monkeypatch.setattr(wechat_api, "add_thumb_material", Mock(return_value="cover-id"))
    add = Mock(return_value="new-id")
    update = Mock(return_value="existing-id")
    monkeypatch.setattr(wechat_api, "add_draft", add)
    monkeypatch.setattr(wechat_api, "update_draft", update)
    return add, update


CREDS = ["--appid", "fake-id", "--appsecret", "fake-secret"]


def _review(ws, monkeypatch, *extra):
    monkeypatch.setattr(sys, "argv", ["publish.py", "--dir", str(ws), *CREDS, *extra])
    publish.main()
    return json.loads((ws / "dist" / "publish-review.json").read_text(encoding="utf-8"))


def _confirm(ws, monkeypatch, revision, *extra):
    monkeypatch.setattr(sys, "argv", [
        "publish.py", "--dir", str(ws), "--confirm", revision, *CREDS, *extra,
    ])
    publish.main()


def _ws(article_workspace, text="# 标题\n\n这是一段有效正文。\n", **meta):
    ws = article_workspace(text, **meta)
    (ws / "assets" / "cover.png").write_bytes(b"fake-cover")
    return ws


def test_publish_requires_explicit_workspace(monkeypatch, wx, capsys):
    add, update = wx
    monkeypatch.setattr(sys, "argv", ["publish.py"])
    with pytest.raises(SystemExit) as exc:
        publish.main()
    assert exc.value.code == 2
    assert "--dir" in capsys.readouterr().err
    add.assert_not_called()
    update.assert_not_called()


def test_review_preview_does_not_push_and_confirm_pushes_snapshot(article_workspace, monkeypatch, wx, capsys):
    add, update = wx
    ws = _ws(article_workspace)
    (ws / "assets" / "pic.png").write_bytes(b"fake-image")
    (ws / "article.md").write_text("# 标题\n\n这是一段有效正文。\n\n![配图](assets/pic.png)\n", encoding="utf-8")

    report = _review(ws, monkeypatch)
    out = capsys.readouterr().out
    assert "尚未推送" in out and "新建草稿" in out
    add.assert_not_called() and update.assert_not_called()
    assert report["action"] == "create" and report["theme"] == "olive-green"
    assert report["images"] == {"assets/pic.png": report["images"]["assets/pic.png"]}
    assert report["cover_sha256"]
    preview = (ws / "dist" / "publish-review.html").read_text(encoding="utf-8")
    assert "尚未推送" in preview and "新建草稿" in preview and "排版主题：olive-green" in preview

    _confirm(ws, monkeypatch, report["revision"])
    add.assert_called_once()
    _token, article = add.call_args.args
    assert article["title"] == "标题"
    assert 'src="https://example.invalid/cdn.png"' in article["content"]
    update.assert_not_called()
    meta = workspace.load_meta(ws)
    assert meta["status"] == "draft_pushed"
    assert meta["draft_media_id"] == "new-id"
    assert meta["draft_review_revision"] == report["revision"]
    assert meta["draft_push_forced"] is False


def test_confirm_rejects_stale_review_after_article_change(article_workspace, monkeypatch, wx, capsys):
    add, update = wx
    ws = _ws(article_workspace)
    report = _review(ws, monkeypatch)
    with (ws / "article.md").open("a", encoding="utf-8") as f:
        f.write("\n新增一段。\n")
    with pytest.raises(SystemExit) as exc:
        _confirm(ws, monkeypatch, report["revision"])
    assert exc.value.code == 1
    assert "审阅版本已过期" in capsys.readouterr().out
    add.assert_not_called() and update.assert_not_called()


def test_confirm_rejects_changed_image_after_review(article_workspace, monkeypatch, wx, capsys):
    add, update = wx
    ws = _ws(article_workspace, "# 标题\n\n有效正文。\n\n![配图](assets/pic.png)\n")
    (ws / "assets" / "pic.png").write_bytes(b"before")
    report = _review(ws, monkeypatch)
    (ws / "assets" / "pic.png").write_bytes(b"after")
    with pytest.raises(SystemExit) as exc:
        _confirm(ws, monkeypatch, report["revision"])
    assert exc.value.code == 1
    assert "审阅版本已过期" in capsys.readouterr().out
    add.assert_not_called() and update.assert_not_called()


def test_confirm_rejects_changed_draft_target(article_workspace, monkeypatch, wx, capsys):
    add, update = wx
    ws = _ws(article_workspace, draft_media_id="old-id")
    report = _review(ws, monkeypatch)
    assert report["action"] == "update" and report["draft_media_id"] == "old-id"
    workspace.update_meta(ws, draft_media_id="another-id")
    with pytest.raises(SystemExit) as exc:
        _confirm(ws, monkeypatch, report["revision"])
    assert exc.value.code == 1
    assert "审阅版本已过期" in capsys.readouterr().out
    add.assert_not_called() and update.assert_not_called()


def test_theme_override_is_captured_for_preview_and_push(article_workspace, monkeypatch, wx):
    add, _update = wx
    ws = _ws(article_workspace)
    alt = next(t["id"] for t in theme_mod.list_themes() if t["id"] != "olive-green")
    report = _review(ws, monkeypatch, "--theme", alt)
    assert report["theme"] == alt and report["meta_theme"] == "olive-green"
    assert f"排版主题：{alt}" in (ws / "dist" / "publish-review.html").read_text(encoding="utf-8")
    _confirm(ws, monkeypatch, report["revision"], "--theme", alt)
    add.assert_called_once()
    meta = workspace.load_meta(ws)
    assert meta["theme"] == "olive-green"  # meta 不变，推送使用审阅主题
    assert meta["draft_theme"] == alt


def test_confirm_rejects_option_conflicts_and_missing_force(article_workspace, monkeypatch, wx, capsys):
    add, update = wx
    ws = _ws(article_workspace)
    report = _review(ws, monkeypatch)
    with pytest.raises(SystemExit) as exc:
        _confirm(ws, monkeypatch, report["revision"], "--force")
    assert exc.value.code == 1
    assert "审阅时未使用 --force" in capsys.readouterr().out
    add.assert_not_called() and update.assert_not_called()


def test_confirm_rejects_appid_mismatch(article_workspace, monkeypatch, wx, capsys):
    add, update = wx
    ws = _ws(article_workspace)
    report = _review(ws, monkeypatch)
    with pytest.raises(SystemExit) as exc:
        _confirm(ws, monkeypatch, report["revision"], "--appid", "other-app")
    assert exc.value.code == 1
    assert "appid" in capsys.readouterr().out
    add.assert_not_called() and update.assert_not_called()
