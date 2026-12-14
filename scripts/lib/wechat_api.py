# -*- coding: utf-8 -*-
"""微信公众平台 API 封装（最小实现）：access_token / 正文图上传 / 封面素材 / 草稿增改。

凭证来源优先级：显式参数 > 仓库根 config.json 的 platforms.wechat。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import requests

ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = ROOT / "config.json"
API = "https://api.weixin.qq.com/cgi-bin"
_TIMEOUT = 20


def load_config() -> dict:
    if CONFIG_PATH.exists():
        try:
            return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except ValueError:
            return {}
    return {}


def resolve_credentials(appid: Optional[str], appsecret: Optional[str]) -> tuple[str, str]:
    if appid and appsecret:
        return appid, appsecret
    cfg = load_config()
    wx = (cfg.get("platforms") or {}).get("wechat") or cfg
    return wx.get("appid", ""), wx.get("appsecret", "")


def get_access_token(appid: str, appsecret: str) -> str:
    if not appid or not appsecret:
        raise ValueError("缺少 appid/appsecret：请在仓库根 config.json 的 platforms.wechat 中配置")
    r = requests.get(
        f"{API}/token",
        params={"grant_type": "client_credential", "appid": appid, "secret": appsecret},
        timeout=_TIMEOUT,
    )
    data = r.json()
    if "access_token" in data:
        return data["access_token"]
    raise RuntimeError(f"获取 access_token 失败：{json.dumps(data, ensure_ascii=False)}")


def upload_content_image(token: str, file_path: str) -> str:
    """上传正文插图，返回微信 CDN url。"""
    with open(file_path, "rb") as f:
        r = requests.post(f"{API}/media/uploadimg", params={"access_token": token},
                          files={"media": f}, timeout=60)
    data = r.json()
    if "url" in data:
        return data["url"]
    raise RuntimeError(f"正文图上传失败({file_path})：{json.dumps(data, ensure_ascii=False)}")


def add_thumb_material(token: str, file_path: str) -> str:
    """上传封面为永久素材，返回 thumb_media_id。"""
    with open(file_path, "rb") as f:
        r = requests.post(f"{API}/material/add_material",
                          params={"access_token": token, "type": "image"},
                          files={"media": f}, timeout=60)
    data = r.json()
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
    r = requests.post(f"{API}/draft/add", params={"access_token": token},
                      data=json.dumps({"articles": [article]}, ensure_ascii=False).encode("utf-8"),
                      headers={"Content-Type": "application/json; charset=utf-8"}, timeout=60)
    data = r.json()
    if "media_id" in data:
        return data["media_id"]
    raise RuntimeError(f"新建草稿失败：{json.dumps(data, ensure_ascii=False)}")


def update_draft(token: str, media_id: str, index: int, article: dict) -> str:
    payload = {"media_id": media_id, "index": index, "articles": article}
    r = requests.post(f"{API}/draft/update", params={"access_token": token},
                      data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                      headers={"Content-Type": "application/json; charset=utf-8"}, timeout=60)
    data = r.json()
    if data.get("errcode") == 0:
        return media_id
    raise RuntimeError(f"覆盖草稿失败：{json.dumps(data, ensure_ascii=False)}")
