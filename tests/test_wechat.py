import json
import sys
from unittest.mock import Mock

import pytest

import history
import publish
from lib import wechat_api, workspace
from lib.platforms.wechat import WechatAdapter


def test_wechat_draft_http_preserves_utf8_and_payload_shapes(monkeypatch):
    post = Mock(side_effect=[Mock(**{"json.return_value": {"media_id": "new"}}),
                            Mock(**{"json.return_value": {"errcode": 0}})])
    monkeypatch.setattr(wechat_api.requests, "post", post)
    article = wechat_api.draft_article("标题", "作者", "摘要", "<p>正文</p>", "thumb", False)

    assert wechat_api.add_draft("token", article) == "new"
    assert wechat_api.update_draft("token", "existing", 3, article) == "existing"
    for call, endpoint, expected in (
        (post.call_args_list[0], "add", {"articles": [article]}),
        (post.call_args_list[1], "update", {"media_id": "existing", "index": 3, "articles": article}),
    ):
        assert call.args[0] == f"{wechat_api.API}/draft/{endpoint}"
        assert call.kwargs["params"] == {"access_token": "token"}
        assert call.kwargs["headers"]["Content-Type"].lower() == "application/json; charset=utf-8"
        assert "标题".encode("utf-8") in call.kwargs["data"]
        assert json.loads(call.kwargs["data"]) == expected
    assert article == {
        "title": "标题", "author": "作者", "digest": "摘要", "content": "<p>正文</p>",
        "thumb_media_id": "thumb", "need_open_comment": 0, "only_fans_can_comment": 0,
    }


def test_wechat_token_and_upload_http_are_mocked(tmp_path, monkeypatch):
    def get(url, *, params, timeout):
        assert url == f"{wechat_api.API}/token"
        assert params == {"grant_type": "client_credential", "appid": "fake-id", "secret": "fake-secret"}
        return Mock(**{"json.return_value": {"access_token": "token"}})

    def post(url, *, params, files, timeout):
        assert files["media"].read() == b"local substitute"
        if url == f"{wechat_api.API}/media/uploadimg":
            assert params == {"access_token": "token"}
            return Mock(**{"json.return_value": {"url": "https://example.invalid/image.jpg"}})
        assert url == f"{wechat_api.API}/material/add_material"
        assert params == {"access_token": "token", "type": "image"}
        return Mock(**{"json.return_value": {"media_id": "cover-id"}})

    monkeypatch.setattr(wechat_api.requests, "get", get)
    monkeypatch.setattr(wechat_api.requests, "post", post)
    image = tmp_path / "image.jpg"
    image.write_bytes(b"local substitute")
    assert wechat_api.get_access_token("fake-id", "fake-secret") == "token"
    assert wechat_api.upload_content_image("token", str(image)) == "https://example.invalid/image.jpg"
    assert wechat_api.add_thumb_material("token", str(image)) == "cover-id"


@pytest.mark.parametrize("api, args", [
    (wechat_api.add_draft, ("token", {"title": "草稿"})),
    (wechat_api.update_draft, ("token", "old", 0, {"title": "草稿"})),
])
def test_wechat_drafts_surface_api_errors(monkeypatch, api, args):
    response = Mock(**{"json.return_value": {"errcode": 40001, "errmsg": "invalid credential"}})
    monkeypatch.setattr(wechat_api.requests, "post", Mock(return_value=response))
    with pytest.raises(RuntimeError, match="40001"):
        api(*args)


@pytest.fixture
def mocked_wechat(monkeypatch, tmp_path):
    config_path = tmp_path / "config.json"
    monkeypatch.setattr(wechat_api, "CONFIG_PATH", config_path)
    monkeypatch.setattr(wechat_api, "get_access_token", Mock(return_value="token"))
    monkeypatch.setattr(wechat_api, "add_thumb_material", Mock(return_value="cover-id"))
    monkeypatch.setattr(wechat_api, "upload_content_image", Mock(return_value="https://example.invalid/cdn.png"))
    add = Mock(return_value="new-id")
    update = Mock(return_value="existing-id")
    monkeypatch.setattr(wechat_api, "add_draft", add)
    monkeypatch.setattr(wechat_api, "update_draft", update)
    return config_path, add, update


@pytest.mark.parametrize("author, default_author, nested_author, expected", [
    ("文章署名", "全局署名", "微信署名", "文章署名"),
    (None, "全局署名", "微信署名", "微信署名"),
    (None, "全局署名", None, "全局署名"),
    (None, None, None, "本公众号"),
])
def test_wechat_adapter_submits_h1_and_resolves_author(article_workspace, mocked_wechat,
                                                       author, default_author, nested_author, expected):
    config_path, add, update = mocked_wechat
    config = {"default_author": default_author, "platforms": {"wechat": {"default_author": nested_author}}}
    config_path.write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
    ws = article_workspace("# 正文标题\n\n第一段 **摘要**。\n\n![配图](assets/image.png)\n", author=author)
    (ws / "assets" / "image.png").touch()
    (ws / "assets" / "cover.png").touch()

    result = WechatAdapter().publish(ws, workspace.load_meta(ws), appid="fake-id", appsecret="fake-secret")

    add.assert_called_once()
    token, article = add.call_args.args
    assert token == "token"
    assert article["title"] == result["title"] == "正文标题"
    assert article["author"] == expected
    assert article["digest"] == "第一段摘要。"
    assert article["thumb_media_id"] == "cover-id"
    assert 'src="https://example.invalid/cdn.png"' in article["content"]
    assert result["action"] == "created" and result["media_id"] == "new-id"
    update.assert_not_called()


@pytest.mark.parametrize("src, keyword", [
    ("https://example.invalid/a.png", "外链图片"),
    ("assets/missing.png", "本地图片不存在"),
])
def test_wechat_publish_rejects_broken_images(article_workspace, src, keyword):
    ws = article_workspace(f"# 标题\n\n正文。\n\n![配图]({src})\n")
    with pytest.raises(ValueError, match=keyword):
        WechatAdapter().publish(ws, workspace.load_meta(ws), appid="fake-id", appsecret="fake-secret")


@pytest.mark.parametrize("new_draft", [False, True])
def test_publish_new_draft_flag_and_force_history(article_workspace, mocked_wechat,
                                                 monkeypatch, capsys, new_draft):
    _, add, update = mocked_wechat
    ws = article_workspace("# 新标题\n\n正文\n", draft_media_id="existing-id")
    (ws / "assets" / "cover.png").touch()
    monkeypatch.setattr(workspace, "WORKSPACE_DIR", ws.parent)
    monkeypatch.setattr(publish.validators, "validate", Mock(return_value=[("error", "test", "模拟质检失败")]))
    flags = ["--new-draft"] if new_draft else []
    creds = ["--appid", "fake-id", "--appsecret", "fake-secret"]
    base = ["publish.py", "--dir", str(ws), *flags, *creds]
    monkeypatch.setattr(sys, "argv", base)
    with pytest.raises(SystemExit) as blocked:
        publish.main()
    assert blocked.value.code == 1
    add.assert_not_called()
    update.assert_not_called()
    assert "draft_push_forced" not in workspace.load_meta(ws)

    # 第一步：带 --force 只生成强制审阅预览，不推送
    monkeypatch.setattr(sys, "argv", [*base, "--force"])
    publish.main()
    assert "强制推送" in capsys.readouterr().out
    add.assert_not_called()
    update.assert_not_called()
    review = json.loads((ws / "dist" / "publish-review.json").read_text(encoding="utf-8"))
    assert review["force"] is True

    # 第二步：确认同一版本，且仍需带 --force
    confirm = [*base, "--force", "--confirm", review["revision"]]
    monkeypatch.setattr(sys, "argv", confirm)
    publish.main()
    assert "强制推送" in capsys.readouterr().out
    if new_draft:
        add.assert_called_once()
        token, article = add.call_args.args
        assert token == "token" and article["title"] == "新标题"
        update.assert_not_called()
    else:
        update.assert_called_once()
        token, media_id, index, article = update.call_args.args
        assert (token, media_id, index) == ("token", "existing-id", 0)
        assert article["title"] == "新标题"
        add.assert_not_called()
    meta = workspace.load_meta(ws)
    assert meta["draft_media_id"] == ("new-id" if new_draft else "existing-id")
    assert meta["title"] == "新标题" and meta["draft_push_forced"] is True
    assert meta["draft_review_revision"] == review["revision"]

    monkeypatch.setattr(sys, "argv", ["history.py"])
    history.main()
    history_row = next(line for line in capsys.readouterr().out.splitlines() if "新标题" in line)
    assert "draft_pushed" in history_row and "强制推送" in history_row

    # 质检恢复通过后重新审阅 + 确认，强制标记应清除
    publish.validators.validate.return_value = []
    monkeypatch.setattr(sys, "argv", base)
    publish.main()
    add.reset_mock()
    update.reset_mock()
    review2 = json.loads((ws / "dist" / "publish-review.json").read_text(encoding="utf-8"))
    assert review2["force"] is False
    monkeypatch.setattr(sys, "argv", [*base, "--confirm", review2["revision"]])
    publish.main()
    assert workspace.load_meta(ws)["draft_push_forced"] is False
