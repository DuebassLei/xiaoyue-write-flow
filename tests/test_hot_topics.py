# -*- coding: utf-8 -*-
import json
from unittest.mock import Mock

import pytest

import hot_topics
from lib import hot, workspace


def payload(name, items):
    return {"code": 200, "name": name, "data": items}


def test_parse_payload_handles_heat_variants_and_bad_entries():
    data = hot.parse_payload(payload("微博", [
        {"title": "A", "hot": 51234, "url": "u1"},
        {"title": "B", "hot": "123.4万", "mobileUrl": "u2"},
        {"title": "C", "value": "98,765"},
        {"title": "D"},
        {"title": "  ", "hot": 5},
        "junk",
    ]), "weibo")
    assert [(i["title"], i["heat"], i["url"], i["platform"]) for i in data] == [
        ("A", 51234, "u1", "微博"), ("B", 1234000, "u2", "微博"),
        ("C", 98765, "", "微博"), ("D", 0, "", "微博"),
    ]
    assert hot.parse_payload({"code": 500, "data": [{"title": "x"}]}, "weibo") == []
    assert hot.parse_payload({}, "weibo") == []


def test_similarity_normalizes_punctuation_and_casing():
    assert hot.title_similarity("AI编程新工具发布！", "AI 编程 新工具发布？") == 1.0
    assert hot.title_similarity("同一件事", "完全无关话题") < hot.MERGE_THRESHOLD


def test_merge_groups_cross_platform_and_keyword_filter_keeps_all_when_empty():
    items = (hot.parse_payload(payload("微博", [{"title": "AI 编程新工具发布", "hot": 100}]), "weibo")
             + hot.parse_payload(payload("知乎", [{"title": "AI编程新工具发布！", "hot": 900}]), "zhihu")
             + hot.parse_payload(payload("百度", [{"title": "完全无关的标题", "hot": 50}]), "baidu"))
    groups = hot.merge_items(items)
    assert len(groups) == 2
    merged = next(g for g in groups if g["count"] == 2)
    assert merged["title"] == "AI 编程新工具发布" and merged["heat"] == 900
    assert merged["platforms"] == ["微博", "知乎"]

    kept = hot.keyword_filter([dict(g) for g in groups], ["AI"])
    assert [g["title"] for g in kept] == ["AI 编程新工具发布"]
    assert kept[0]["keyword_hits"] == ["ai"]
    untouched = hot.keyword_filter([dict(g) for g in groups], [])
    assert len(untouched) == 2 and untouched[0]["keyword_hits"] == []


def test_history_collisions_flag_rewrites_only():
    history = ["AI 编程新工具发布：从入门到上手", "周末咖啡探店记"]
    hits = hot.history_collisions("AI编程新工具发布来了", history)
    assert hits and "AI 编程新工具发布" in hits[0][1] and hits[0][0] >= hot.COLLISION_THRESHOLD
    assert hot.history_collisions("完全不同的话题", history) == []


def test_collect_skips_failed_platform_and_ranks_multi_platform_first(monkeypatch, capsys):
    platforms = {
        "weibo": payload("微博", [{"title": "跨平台大事件", "hot": 800}]),
        "baidu": payload("百度", [{"title": "跨平台大事件", "hot": 200}, {"title": "单平台高热", "hot": 999}]),
        "zhihu": payload("知乎", [{"title": "z", "hot": 1}]),
    }

    def get(url, timeout=10):
        pid = url.rstrip("/").rsplit("/", 1)[-1]
        if pid == "zhihu":
            raise RuntimeError("boom")
        return Mock(**{"json.return_value": platforms[pid]})

    monkeypatch.setattr(hot.requests, "get", get)
    groups = hot.collect("https://fake.example", ["weibo", "baidu", "zhihu"], [], history=["旧文标题"])
    assert "! 跳过 zhihu：boom" in capsys.readouterr().out
    assert groups[0]["title"] == "跨平台大事件" and groups[0]["count"] == 2
    assert groups[0]["collisions"] == []
    assert groups[1]["title"] == "单平台高热"


def test_load_config_reads_block_and_defaults(tmp_path, monkeypatch):
    monkeypatch.setattr(hot, "CONFIG_PATH", tmp_path / "config.json")
    assert hot.load_config() == {}
    (tmp_path / "config.json").write_text(
        json.dumps({"hot_topics": {"base_url": "https://self-hosted", "keywords": ["AI"]}},
                   ensure_ascii=False), encoding="utf-8")
    assert hot.load_config() == {"base_url": "https://self-hosted", "keywords": ["AI"]}


def test_pick_runs_intake_and_creates_workspace(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(workspace, "WORKSPACE_DIR", tmp_path)
    monkeypatch.setattr(hot, "load_config", lambda: {})
    groups = [{"title": "选中的热点标题", "heat": 10, "url": "", "platforms": ["微博"],
               "count": 1, "keyword_hits": [], "collisions": []}]
    monkeypatch.setattr(hot, "collect", lambda *args, **kwargs: groups)
    monkeypatch.setattr("sys.argv", ["hot_topics.py", "--pick", "1"])

    hot_topics.main()

    out = capsys.readouterr().out
    assert "选中的热点标题" in out
    briefs = list(tmp_path.glob("*/brief.md"))
    assert briefs and "选题：选中的热点标题" in briefs[0].read_text(encoding="utf-8")


def test_pick_zero_and_beyond_display_are_rejected(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(workspace, "WORKSPACE_DIR", tmp_path)
    monkeypatch.setattr(hot, "load_config", lambda: {})
    groups = [{"title": f"标题{i}", "heat": 10, "url": "", "platforms": ["微博"],
               "count": 1, "keyword_hits": [], "collisions": []} for i in range(3)]
    monkeypatch.setattr(hot, "collect", lambda *args, **kwargs: groups)

    monkeypatch.setattr("sys.argv", ["hot_topics.py", "--pick", "0"])
    with pytest.raises(SystemExit) as exc:
        hot_topics.main()
    assert "从 1 开始" in str(exc.value)

    monkeypatch.setattr("sys.argv", ["hot_topics.py", "--pick", "2", "--show", "1"])
    with pytest.raises(SystemExit) as exc:
        hot_topics.main()
    assert "1–1" in str(exc.value)
    assert not list(tmp_path.glob("*/brief.md"))


def test_pick_rejects_out_of_range_index(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(workspace, "WORKSPACE_DIR", tmp_path)
    monkeypatch.setattr(hot, "load_config", lambda: {})
    monkeypatch.setattr(hot, "collect", lambda *args, **kwargs: [])
    monkeypatch.setattr("sys.argv", ["hot_topics.py", "--pick", "1"])
    with pytest.raises(SystemExit) as exc:
        hot_topics.main()
    assert exc.value.code == 1
    assert "没有拉到任何热点" in capsys.readouterr().out


# ---------- 离线缓存与降级 ----------

def _write_hot_cache():
    hot.CACHE_PATH.write_text(json.dumps({
        "platforms": {"weibo": {"items": [{
            "title": "缓存热点", "platform": "微博", "pid": "weibo",
            "rank": 1, "heat": 5, "url": "",
        }], "fetched_at": 1}},
        "updated_at": 1,
    }, ensure_ascii=False), encoding="utf-8")


def test_collect_offline_reads_cache_without_network(monkeypatch, capsys):
    _write_hot_cache()
    monkeypatch.setattr(hot.requests, "get", Mock(side_effect=AssertionError("offline 不应联网")))
    groups = hot.collect("https://fake.example", ["weibo"], [], offline=True)
    assert [g["title"] for g in groups] == ["缓存热点"]
    assert "使用离线缓存" in capsys.readouterr().out


def test_collect_offline_without_cache_skips(monkeypatch, capsys):
    groups = hot.collect("https://fake.example", ["weibo"], [], offline=True)
    assert groups == []
    assert "无离线缓存" in capsys.readouterr().out


def test_collect_falls_back_to_cache_on_network_error(monkeypatch, capsys):
    _write_hot_cache()
    monkeypatch.setattr(hot.requests, "get", Mock(side_effect=RuntimeError("boom")))
    groups = hot.collect("https://fake.example", ["weibo"], [])
    assert [g["title"] for g in groups] == ["缓存热点"]
    assert "改用离线缓存" in capsys.readouterr().out


def test_collect_saves_fresh_cache(monkeypatch):
    monkeypatch.setattr(hot.requests, "get",
                        lambda url, timeout=10: Mock(**{"json.return_value": payload(
                            "微博", [{"title": "新热点", "hot": 1}])}))
    hot.collect("https://fake.example", ["weibo"], [])
    cache = json.loads(hot.CACHE_PATH.read_text(encoding="utf-8"))
    assert cache["platforms"]["weibo"]["items"][0]["title"] == "新热点"
    assert cache["platforms"]["weibo"]["fetched_at"] > 0 and cache["updated_at"] > 0


def test_cli_offline_flag_passed_to_collect(monkeypatch):
    captured = {}
    monkeypatch.setattr(hot, "load_config", lambda: {})
    monkeypatch.setattr(hot, "collect",
                        lambda *a, **k: captured.update(k) or [])
    monkeypatch.setattr("sys.argv", ["hot_topics.py", "--offline"])
    with pytest.raises(SystemExit):
        hot_topics.main()
    assert captured.get("offline") is True
