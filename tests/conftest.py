import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


@pytest.fixture
def run_node():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js is needed for JavaScript parity and standalone preview tests")

    def run(script, data):
        result = subprocess.run(
            [node, "-e", script], cwd=ROOT, input=json.dumps(data),
            capture_output=True, encoding="utf-8", timeout=10,
        )
        assert result.returncode == 0, result.stderr
        return json.loads(result.stdout)

    return run


@pytest.fixture(autouse=True)
def no_http(monkeypatch):
    def unexpected_request(*args, **kwargs):
        pytest.fail("HTTP requests must be mocked in regression tests")

    monkeypatch.setattr(requests.sessions.Session, "request", unexpected_request)


@pytest.fixture(autouse=True)
def isolated_caches(tmp_path, monkeypatch):
    """微信 token 缓存与热榜缓存都指到临时目录，测试之间、测试与真实环境之间互不污染。"""
    from lib import hot, wechat_api
    monkeypatch.setattr(wechat_api, "TOKEN_CACHE_PATH", tmp_path / "wechat_token.json")
    monkeypatch.setattr(hot, "CACHE_PATH", tmp_path / "hot_topics.json")


@pytest.fixture
def article_workspace(tmp_path):
    def create(markdown, **meta):
        ws = tmp_path / "20260402-1230-示例"
        (ws / "assets").mkdir(parents=True)
        (ws / "article.md").write_text(markdown, encoding="utf-8")
        meta = {"title": "旧标题", "platform": "wechat", "theme": "olive-green", **meta}
        (ws / "meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
        return ws

    return create
