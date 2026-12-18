# -*- coding: utf-8 -*-
"""微信公众平台 API 封装（最小实现）：access_token / 正文图上传 / 封面素材 / 草稿增改。

凭证来源优先级：显式参数 > 仓库根 config.json 的 platforms.wechat。
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Optional

import requests

ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = ROOT / "config.json"
API = "https://api.weixin.qq.com/cgi-bin"
_TIMEOUT = 20

# access_token 本地缓存（含过期时间）与请求重试
TOKEN_CACHE_PATH = ROOT / ".cache" / "wechat_token.json"
TOKEN_MARGIN_SECONDS = 300  # 提前 5 分钟视为过期，避免边界失效
RETRY_ATTEMPTS = 3
RETRY_BACKOFF = 0.5
_RETRYABLE_ERRCODES = {-1, 45009, 45011}  # 系统繁忙 / 接口调用频率超限


def _request(method: str, url: str, **kwargs):
    """统一请求入口：网络抖动 / HTTP 5xx / 微信限流时退避重试。"""
    for attempt in range(RETRY_ATTEMPTS):
        try:
            resp = getattr(requests, method)(url, **kwargs)
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError):
            if attempt == RETRY_ATTEMPTS - 1:
                raise
            time.sleep(RETRY_BACKOFF * (2 ** attempt))
            continue
        status = getattr(resp, "status_code", 200)
        if isinstance(status, int) and status >= 500 and attempt < RETRY_ATTEMPTS - 1:
            time.sleep(RETRY_BACKOFF * (2 ** attempt))
            continue
        try:
            payload = resp.json()
        except ValueError:
            return resp  # 非 JSON 交给 _parse_json 报可读错误
        if isinstance(payload, dict) and payload.get("errcode") in _RETRYABLE_ERRCODES \
                and attempt < RETRY_ATTEMPTS - 1:
            time.sleep(RETRY_BACKOFF * (2 ** attempt))
            continue
        return resp
    return resp


def _parse_json(resp, what: str) -> dict:
    """微信接口响应必须是 JSON；网关返回 HTML/空体时给出可读错误。"""
    try:
        return resp.json()
    except ValueError as e:
        raise RuntimeError(
            f"{what}返回非 JSON 响应（HTTP {getattr(resp, 'status_code', '?')}）："
            f"{e}。常见原因：网络代理劫持、域名被墙、微信接口临时故障。") from e


def load_config() -> dict:
    if CONFIG_PATH.exists():
        try:
            return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except ValueError:
            return {}
    return {}


def resolve_credentials(appid: Optional[str], appsecret: Optional[str]) -> tuple[str, str]:
    """凭证优先级：命令行参数 > 环境变量 > config.json。

    环境变量 WECHAT_APPID / WECHAT_APPSECRET 适合 CI 或不想把密钥
    明文写进 config.json 的场景。
    """
    if appid and appsecret:
        return appid, appsecret
    env_id = os.environ.get("WECHAT_APPID")
    env_secret = os.environ.get("WECHAT_APPSECRET")
    if appid and not appsecret and env_secret:
        return appid, env_secret
    if appsecret and not appid and env_id:
        return env_id, appsecret
    if env_id and env_secret:
        return env_id, env_secret
    cfg = load_config()
    wx = (cfg.get("platforms") or {}).get("wechat") or cfg
    return wx.get("appid", ""), wx.get("appsecret", "")


def _read_token_cache() -> dict:
    try:
        data = json.loads(TOKEN_CACHE_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_token_cache(appid: str, token: str, expires_in: int) -> None:
    try:
        TOKEN_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        TOKEN_CACHE_PATH.write_text(json.dumps({
            "appid": appid,
            "access_token": token,
            "expires_at": time.time() + max(int(expires_in) - TOKEN_MARGIN_SECONDS, 60),
        }, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass  # 缓存写失败不影响本次发布


def get_access_token(appid: str, appsecret: str, *, use_cache: bool = True) -> str:
    if not appid or not appsecret:
        raise ValueError("缺少 appid/appsecret：请在仓库根 config.json 的 platforms.wechat 中配置")
    if use_cache:
        cache = _read_token_cache()
        if (cache.get("appid") == appid
                and cache.get("access_token")
                and cache.get("expires_at", 0) > time.time()):
            return cache["access_token"]
    r = _request(
        "get",
        f"{API}/token",
        params={"grant_type": "client_credential", "appid": appid, "secret": appsecret},
        timeout=_TIMEOUT,
    )
    data = _parse_json(r, "access_token 接口")
    if "access_token" in data:
        _write_token_cache(appid, data["access_token"], data.get("expires_in", 7200))
        return data["access_token"]
    raise RuntimeError(f"获取 access_token 失败：{json.dumps(data, ensure_ascii=False)}")


def upload_content_image(token: str, file_path: str) -> str:
    """上传正文插图，返回微信 CDN url。"""
    with open(file_path, "rb") as f:
        r = _request("post", f"{API}/media/uploadimg", params={"access_token": token},
                     files={"media": f}, timeout=60)
    data = _parse_json(r, "正文图上传接口")
    if "url" in data:
        return data["url"]
    raise RuntimeError(f"正文图上传失败({file_path})：{json.dumps(data, ensure_ascii=False)}")


def add_thumb_material(token: str, file_path: str) -> str:
    """上传封面为永久素材，返回 thumb_media_id。"""
    with open(file_path, "rb") as f:
        r = _request("post", f"{API}/material/add_material",
                     params={"access_token": token, "type": "image"},
                     files={"media": f}, timeout=60)
    data = _parse_json(r, "封面素材上传接口")
    if "media_id" in data:
        return data["media_id"]
    raise RuntimeError(f"封面素材上传失败：{json.dumps(data, ensure_ascii=False)}")


def draft_article(title: str, author: str, digest: str, content: str,
                  thumb_media_id: str, open_comment: bool) -> dict:
    article = {
        "title": title[:64],
        "author": author[:8],
        "digest": digest[:120],
        "content": content,
        "need_open_comment": 1 if open_comment else 0,
        "only_fans_can_comment": 0,
    }
    if thumb_media_id:
        article["thumb_media_id"] = thumb_media_id
    return article


def add_draft(token: str, article: dict) -> str:
    r = _request("post", f"{API}/draft/add", params={"access_token": token},
                 data=json.dumps({"articles": [article]}, ensure_ascii=False).encode("utf-8"),
                 headers={"Content-Type": "application/json; charset=utf-8"}, timeout=60)
    data = _parse_json(r, "新建草稿接口")
    if "media_id" in data:
        return data["media_id"]
    raise RuntimeError(f"新建草稿失败：{json.dumps(data, ensure_ascii=False)}")


def update_draft(token: str, media_id: str, index: int, article: dict) -> str:
    payload = {"media_id": media_id, "index": index, "articles": article}
    r = _request("post", f"{API}/draft/update", params={"access_token": token},
                 data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                 headers={"Content-Type": "application/json; charset=utf-8"}, timeout=60)
    data = _parse_json(r, "覆盖草稿接口")
    if data.get("errcode") == 0:
        return media_id
    raise RuntimeError(f"覆盖草稿失败：{json.dumps(data, ensure_ascii=False)}")
