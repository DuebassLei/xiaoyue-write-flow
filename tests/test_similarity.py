# -*- coding: utf-8 -*-
"""一稿多平台相似度治理：归一化、Dice 相似度、派生稿打分、validators 集成与 CLI 冒烟。"""
import json
import os
import subprocess
import sys
from pathlib import Path

from lib import markdown, repurpose_sim, validators

ROOT = Path(__file__).resolve().parents[1]

_ARTICLE = (
    "# 一稿多平台改写\n\n"
    "写公众号长文的时候，先想清楚这篇文章只讲一件事。\n\n"
    "## 一、先列结构\n\n"
    "把论点拆成三个小节，每个小节配一个真实数字。\n\n"
    "## 二、再改说法\n\n"
    "同样的意思换一个角度讲，别复读原句。\n"
)

_COPY_PLAN = {
    "title": "一稿多平台改写",
    "body": "写公众号长文的时候，先想清楚这篇文章只讲一件事。把论点拆成三个小节，"
            "每个小节配一个真实数字。同样的意思换一个角度讲，别复读原句。",
    "tags": ["内容创作"],
}

_REWRITE_PLAN = {
    "title": "同一份素材，换一副面孔",
    "body": "做内容的人，先别急着敲字。这篇聊的是：同一份素材，怎么换一副面孔出现在另一个平台。"
            "步骤就三步：摆骨架、换镜头、留钩子。",
    "tags": ["内容创作"],
}


def _run(script, *args):
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    return subprocess.run(
        [sys.executable, str(ROOT / script), *args],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
        errors="replace", timeout=120, env=env,
    )


def _ws(tmp_path, plan=None):
    ws = tmp_path / "ws"
    (ws / "assets").mkdir(parents=True)
    (ws / "article.md").write_text(_ARTICLE, encoding="utf-8")
    if plan is not None:
        (ws / "assets" / "xhs-plan.json").write_text(
            json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    return ws


def test_normalize_and_similarity():
    assert repurpose_sim.normalize("你好，世界！ ABC") == "你好世界abc"
    assert repurpose_sim.similarity("同一段话", "同一段话") == 1.0
    assert repurpose_sim.similarity("", "abc") == 0.0
    assert repurpose_sim.similarity("小红书图文方案", "量子物理导论") < 0.2


def test_longest_overlap_returns_common_segment():
    seg = repurpose_sim.longest_overlap(
        "我们今天讲一稿多平台相似度治理的方法", "这篇讲的是一稿多平台相似度治理")
    assert "一稿多平台相似度治理" in seg


def test_xhs_plan_text_keeps_reader_text_only():
    plan = {
        "artDirection": {"genre": "实操教程"},
        "title": "标题",
        "body": "正文",
        "tags": ["标签"],
        "cards": [
            {"kind": "cover", "heading": "封面", "accent": "重点",
             "callout": "提示", "lines": ["亮点 | 展开"], "source": ["b_1"]},
        ],
    }
    text = repurpose_sim.xhs_plan_text(plan)
    for word in ("标题", "正文", "标签", "封面", "重点", "提示", "亮点 | 展开"):
        assert word in text
    assert "b_1" not in text and "实操教程" not in text


def test_thread_text_and_derived_documents(tmp_path):
    assert repurpose_sim.thread_text([{"text": "第一条", "source": ["b_1"]},
                                      {"text": "第二条", "source": []}]) == "第一条\n第二条"
    assert repurpose_sim.thread_text(None) == ""

    ws = tmp_path / "ws"
    (ws / "assets").mkdir(parents=True)
    (ws / "assets" / "repurpose-thread.json").write_text(
        json.dumps([{"text": "第一条", "source": ["b_1"]}], ensure_ascii=False), encoding="utf-8")
    assert repurpose_sim.derived_documents(ws) == [("串推", "第一条")]


def test_score_documents_flags_copy_and_passes_rewrite(tmp_path):
    ws = _ws(tmp_path, _COPY_PLAN)
    rows = repurpose_sim.score_documents(ws)
    assert len(rows) == 1 and rows[0]["name"] == "小红书图文方案"
    assert rows[0]["over_limit"] is True and rows[0]["similarity"] >= 0.6
    assert rows[0]["longest_overlap"]

    ws2 = _ws(tmp_path / "b", _REWRITE_PLAN)
    rows2 = repurpose_sim.score_documents(ws2)
    assert rows2[0]["over_limit"] is False and rows2[0]["similarity"] < 0.6


def test_check_reports_warn_or_info_codes(tmp_path):
    ws = _ws(tmp_path, _COPY_PLAN)
    findings = repurpose_sim.check(ws)
    assert any(level == "warn" and code == "repurpose-similarity"
               for level, code, _ in findings)

    ws2 = _ws(tmp_path / "b", _REWRITE_PLAN)
    findings2 = repurpose_sim.check(ws2)
    assert any(level == "info" and code == "repurpose-similarity-ok"
               for level, code, _ in findings2)


def test_validators_reports_repurpose_similarity_with_workspace(tmp_path):
    ws = _ws(tmp_path, _COPY_PLAN)
    blocks = markdown.parse(_ARTICLE)
    codes = {c for _, c, _ in validators.validate(blocks, workspace=ws)}
    assert "repurpose-similarity" in codes

    # 没有派生稿时不报相似度
    ws2 = _ws(tmp_path / "b")
    codes2 = {c for _, c, _ in validators.validate(blocks, workspace=ws2)}
    assert "repurpose-similarity" not in codes2


def test_cli_similarity_json_and_exit_codes(tmp_path):
    ws = _ws(tmp_path, _COPY_PLAN)
    r = _run("scripts/similarity.py", "--dir", str(ws), "--json")
    assert r.returncode == 1
    rows = json.loads(r.stdout)
    assert rows[0]["name"] == "小红书图文方案" and rows[0]["over_limit"] is True

    ws2 = _ws(tmp_path / "b", _REWRITE_PLAN)
    r2 = _run("scripts/similarity.py", "--dir", str(ws2))
    assert r2.returncode == 0, r2.stdout + r2.stderr
    assert "相似度" in r2.stdout

    ws3 = _ws(tmp_path / "c")
    r3 = _run("scripts/similarity.py", "--dir", str(ws3))
    assert r3.returncode == 0
    assert "没有可对比的派生稿" in r3.stdout


def test_derived_documents_include_generic_repurpose_files(tmp_path):
    ws = tmp_path / "ws"
    (ws / "assets").mkdir(parents=True)
    (ws / "assets" / "repurpose-weibo.json").write_text(
        json.dumps({"title": "微博标题", "body": "微博正文"}, ensure_ascii=False), encoding="utf-8")
    (ws / "assets" / "repurpose-note.md").write_text("一篇手写的派生稿", encoding="utf-8")

    docs = dict(repurpose_sim.derived_documents(ws))
    assert docs["repurpose-weibo.json"] == "微博标题\n微博正文"
    assert docs["repurpose-note.md"] == "一篇手写的派生稿"
