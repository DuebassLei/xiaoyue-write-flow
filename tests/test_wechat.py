import json
import sys
from pathlib import Path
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


# ---------- 失败路径与恢复（P1） ----------

@pytest.mark.parametrize("exc", [
    wechat_api.requests.exceptions.Timeout("timed out"),
    wechat_api.requests.exceptions.ConnectionError("connection refused"),
])
def test_wechat_token_network_errors_propagate(monkeypatch, exc):
    """access_token 请求超时/断连：应抛原始网络异常，而不是吞掉或误报。"""
    monkeypatch.setattr(wechat_api.requests, "get", Mock(side_effect=exc))
    monkeypatch.setattr(wechat_api.time, "sleep", lambda _: None)
    with pytest.raises(type(exc)):
        wechat_api.get_access_token("id", "secret")


def test_wechat_token_non_json_response(monkeypatch):
    """网关返回 HTML/空体（.json() 抛 ValueError）：转成可读的 RuntimeError。"""
    resp = Mock()
    resp.json = Mock(side_effect=ValueError("Expecting value: line 1 column 1 (char 0)"))
    monkeypatch.setattr(wechat_api.requests, "get", Mock(return_value=resp))
    with pytest.raises(RuntimeError, match="access_token|非 JSON|响应"):
        wechat_api.get_access_token("id", "secret")


@pytest.mark.parametrize("func, call", [
    (wechat_api.add_draft, ("token", {"title": "草稿"})),
    (wechat_api.update_draft, ("token", "mid", 0, {"title": "草稿"})),
])
def test_wechat_draft_non_json_response(monkeypatch, func, call):
    """草稿接口返回非 JSON：同样转 RuntimeError，不裸抛 ValueError。"""
    resp = Mock()
    resp.json = Mock(side_effect=ValueError("no json"))
    monkeypatch.setattr(wechat_api.requests, "post", Mock(return_value=resp))
    with pytest.raises(RuntimeError):
        func(*call)


def test_wechat_upload_partial_failure_continues(monkeypatch, article_workspace, capsys):
    """正文图上传单张失败：回退本地路径并告警，不中断整篇发布。"""
    from lib.platforms.wechat import WechatAdapter

    def flaky_upload(token, path):
        if Path(path).name == "a.png":
            raise RuntimeError("正文图上传失败：boom")
        return "https://example.invalid/cdn.png"

    ws = article_workspace("# 标题\n\n正文。", style="xiaoyue")
    (ws / "assets" / "a.png").write_bytes(b"a")
    (ws / "assets" / "b.png").write_bytes(b"b")

    monkeypatch.setattr(wechat_api, "upload_content_image", flaky_upload)
    image_map = WechatAdapter._upload_images("token", {
        "assets/a.png": ws / "assets" / "a.png",
        "assets/b.png": ws / "assets" / "b.png",
    })
    out = capsys.readouterr().out
    assert image_map["assets/b.png"] == "https://example.invalid/cdn.png"
    assert image_map["assets/a.png"] == "assets/a.png"  # 失败回退本地路径
    assert "上传失败" in out and "a.png" in out


# ---------- access_token 缓存 + 请求重试 ----------

def test_access_token_cached_across_calls(monkeypatch):
    calls = []

    def get(url, **kwargs):
        calls.append(url)
        return Mock(**{"json.return_value": {"access_token": "tok-1", "expires_in": 7200}})

    monkeypatch.setattr(wechat_api.requests, "get", get)
    assert wechat_api.get_access_token("app-1", "secret") == "tok-1"
    assert wechat_api.get_access_token("app-1", "secret") == "tok-1"
    assert len(calls) == 1
    cache = json.loads(wechat_api.TOKEN_CACHE_PATH.read_text(encoding="utf-8"))
    assert cache["appid"] == "app-1" and cache["access_token"] == "tok-1"
    assert cache["expires_at"] > 0
    # 换 appid 不命中旧缓存
    assert wechat_api.get_access_token("app-2", "secret") == "tok-1"
    assert len(calls) == 2


def test_expired_token_cache_is_refetched(monkeypatch):
    wechat_api.TOKEN_CACHE_PATH.write_text(json.dumps(
        {"appid": "app-1", "access_token": "old", "expires_at": 0}), encoding="utf-8")
    monkeypatch.setattr(wechat_api.requests, "get",
                        Mock(return_value=Mock(**{"json.return_value": {"access_token": "new", "expires_in": 7200}})))
    assert wechat_api.get_access_token("app-1", "secret") == "new"


def test_request_retries_transient_network_error(monkeypatch):
    attempts = {"n": 0}

    def get(url, **kwargs):
        attempts["n"] += 1
        if attempts["n"] < 3:
            raise wechat_api.requests.exceptions.ConnectionError("boom")
        return Mock(**{"json.return_value": {"access_token": "tok-retry", "expires_in": 7200}})

    monkeypatch.setattr(wechat_api.requests, "get", get)
    monkeypatch.setattr(wechat_api.time, "sleep", lambda _: None)
    assert wechat_api.get_access_token("app-retry", "secret") == "tok-retry"
    assert attempts["n"] == 3


def test_request_retries_retryable_errcode(monkeypatch):
    responses = [Mock(**{"json.return_value": {"errcode": 45011, "errmsg": "rate limit"}}),
                 Mock(**{"json.return_value": {"media_id": "mid-ok"}})]
    calls = []

    def post(*args, **kwargs):
        calls.append(args)
        return responses[len(calls) - 1]

    monkeypatch.setattr(wechat_api.requests, "post", post)
    monkeypatch.setattr(wechat_api.time, "sleep", lambda _: None)
    assert wechat_api.add_draft("token", {"title": "t"}) == "mid-ok"
    assert len(calls) == 2