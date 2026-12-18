# -*- coding: utf-8 -*-
"""热点榜单接入：拉取 DailyHotApi 多平台热榜 → 合并/过滤/撞题 → 选题候选。

数据源：https://github.com/imsyy/DailyHotApi（默认公共实例，可在 config.json 换成自建地址）。
只负责「发现与筛选」，不写正文；选题入库仍走 intake.py。
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = ROOT / "config.json"
CACHE_PATH = ROOT / ".cache" / "hot_topics.json"
DEFAULT_BASE_URL = "https://api-hot.imsyy.top"
DEFAULT_PLATFORMS = ["weibo", "zhihu", "baidu", "bilibili", "toutiao"]
TIMEOUT = 10
# 合并判定：标题归一化后互为包含，或二元 shingle Jaccard >= 该阈值
MERGE_THRESHOLD = 0.45
# 与历史文章撞题的判定阈值（短文本，较合并更严格）
COLLISION_THRESHOLD = 0.35


def load_config() -> dict:
    if CONFIG_PATH.exists():
        try:
            cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except ValueError:
            cfg = {}
        return cfg.get("hot_topics") or {}
    return {}


def heat_of(item: dict) -> int:
    """DailyHotApi 各源热度字段不统一：int/float 直接用；『123.4万』等字符串解析数值。"""
    for key in ("hot", "value"):
        v = item.get(key)
        if isinstance(v, bool):
            continue
        if isinstance(v, (int, float)):
            return int(v)
        if isinstance(v, str):
            wan = re.search(r"([\d.]+)\s*万", v)
            if wan:
                return int(float(wan.group(1)) * 10000)
            digits = re.sub(r"[^\d]", "", v)
            if digits:
                return int(digits)
    return 0


def parse_payload(payload: dict, pid: str) -> list[dict]:
    """解析单平台响应。data 内字段因源而异，title 缺失的条目跳过。"""
    if not isinstance(payload, dict) or payload.get("code") not in (200, 0):
        return []
    label = str(payload.get("name") or pid)
    items = payload.get("data") or []
    out = []
    for rank, item in enumerate(items, 1):
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()
        if not title:
            continue
        out.append({
            "title": title,
            "platform": label,
            "pid": pid,
            "rank": rank,
            "heat": heat_of(item),
            "url": str(item.get("url") or item.get("mobileUrl") or item.get("link") or ""),
        })
    return out


def fetch_platform(base_url: str, pid: str, timeout: int = TIMEOUT) -> list[dict]:
    resp = requests.get(f"{base_url.rstrip('/')}/{pid}/", timeout=timeout)
    resp.raise_for_status()
    return parse_payload(resp.json(), pid)


def normalize_title(text: str) -> str:
    return re.sub(r"[^\da-zA-Z\u4e00-\u9fff]+", "", text).lower()


def title_similarity(a: str, b: str) -> float:
    na, nb = normalize_title(a), normalize_title(b)
    if not na or not nb:
        return 0.0
    if na == nb or na in nb or nb in na:
        return 1.0
    sa = {na[i:i + 2] for i in range(len(na) - 1)}
    sb = {nb[i:i + 2] for i in range(len(nb) - 1)}
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def merge_items(items: list[dict]) -> list[dict]:
    """跨平台合并近似标题：多平台同现的条目排在前面。"""
    groups = []
    for it in items:
        for g in groups:
            if title_similarity(it["title"], g["title"]) >= MERGE_THRESHOLD:
                g["items"].append(it)
                g["heat"] = max(g["heat"], it["heat"])
                if it["platform"] not in g["platforms"]:
                    g["platforms"].append(it["platform"])
                break
        else:
            groups.append({"title": it["title"], "heat": it["heat"], "url": it["url"],
                           "platforms": [it["platform"]], "items": [it]})
    for g in groups:
        g["count"] = len(g["platforms"])
    return groups


def keyword_filter(groups: list[dict], keywords) -> list[dict]:
    """keywords 为空则不过滤；命中时记录 hit 词，便于展示。"""
    kws = [k.strip().lower() for k in (keywords or []) if str(k).strip()]
    out = []
    for g in groups:
        hits = [k for k in kws if k in normalize_title(g["title"])]
        g["keyword_hits"] = hits
        if not kws or hits:
            out.append(g)
    return out


def history_collisions(title: str, history: list[str]) -> list[tuple[float, str]]:
    """history 为历史文章标题列表；返回 [(相似度, 标题)]，按相似度降序。"""
    hits = []
    for t in history:
        sim = title_similarity(title, t)
        if sim >= COLLISION_THRESHOLD:
            hits.append((sim, t))
    return sorted(hits, reverse=True)


def load_cache() -> dict:
    try:
        data = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_cache(cache: dict) -> None:
    try:
        CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass  # 缓存写失败不影响本次查询


def collect(base_url: str, platforms, keywords, limit: int = 30, timeout: int = TIMEOUT,
            history=None, verbose: bool = True, offline: bool = False) -> list[dict]:
    """拉取多平台热榜并合并。离线/网络失败时回退本地缓存（.cache/hot_topics.json）。"""
    cache = load_cache()
    cached = cache.get("platforms") if isinstance(cache.get("platforms"), dict) else {}
    fresh = {}
    items = []
    for pid in platforms:
        entry = cached.get(pid) if isinstance(cached.get(pid), dict) else None
        if offline:
            if entry and entry.get("items"):
                items += entry["items"]
                if verbose:
                    print(f"· {pid} 使用离线缓存（{len(entry['items'])} 条）")
            elif verbose:
                print(f"! 跳过 {pid}：无离线缓存")
            continue
        try:
            got = fetch_platform(base_url, pid, timeout)
            fresh[pid] = {"items": got, "fetched_at": time.time()}
            items += got
        except Exception as e:  # noqa: BLE001
            if entry and entry.get("items"):
                items += entry["items"]
                if verbose:
                    print(f"! {pid} 拉取失败（{e}），改用离线缓存")
            elif verbose:
                print(f"! 跳过 {pid}：{e}")
        items = items[:limit * max(1, len(platforms))]

    if fresh:
        cached.update(fresh)
        cache["platforms"] = cached
        cache["updated_at"] = time.time()
        save_cache(cache)

    groups = merge_items(items)
    groups = keyword_filter(groups, keywords)
    history = [h for h in (history or []) if str(h).strip()]
    for g in groups:
        g["collisions"] = history_collisions(g["title"], history)[:1]
    groups.sort(key=lambda g: (-g["count"], -g["heat"]))
    return groups
