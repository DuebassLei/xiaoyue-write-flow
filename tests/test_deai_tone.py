# -*- coding: utf-8 -*-
"""三层去 AI 味（skills/lieflat-less-ai-tone + scripts/deai_tone.py）回归。

覆盖：检测前清洗、脚本层分级命中、改前快照、语义候选与汇总口径、合并回填、
前后对比报告（md/html）、过短拒绝、validate 轻提示、build 打包、Windows GBK 控制台。
"""
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

PARA = ("小钥工作台把灵感、写作、配图放在一处。它不是又一个写作软件，而是把从灵感到成稿的路串起来的工具。"
        "每天记一条灵感，周末整理成选题，写作时直接调用，确实省心。")


def _article(n=8, para=PARA):
    return "# 小钥工作台\n\n" + "\n\n".join([para] * n) + "\n"


def _load(name, rel):
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


deai_tone = _load("deai_tone_cli_under_test", "scripts/deai_tone.py")
lib_deai = _load("deai_tone_lib_under_test", "scripts/lib/deai_tone.py")


def _ws(tmp_path, markdown):
    ws = tmp_path / "20261231-1200-deai-test"
    (ws / "assets").mkdir(parents=True)
    (ws / "article.md").write_text(markdown, encoding="utf-8")
    (ws / "meta.json").write_text(json.dumps(
        {"title": "去 AI 味测试", "platform": "wechat", "theme": "olive-green"},
        ensure_ascii=False), encoding="utf-8")
    return ws


def _run_cli(*args, env_extra=None):
    env = {k: v for k, v in os.environ.items() if k != "PYTHONIOENCODING"}
    if env_extra:
        env.update(env_extra)
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "deai_tone.py"), *args],
        cwd=ROOT, capture_output=True, timeout=120, env=env)


# ---------- 单元：清洗 / 度量 ----------

def test_clean_for_detection_blanks_layout_lines_keeping_line_numbers():
    src = "# 标题\n\n![截图](assets/source/a.png)\n\n---\n\n::: tip\n正文一段。\n<!-- 注释 -->\n"
    out = lib_deai.clean_for_detection(src)
    lines = out.splitlines()
    assert len(lines) == len(src.splitlines())
    assert lines[2] == "" and lines[4] == "" and lines[6] == "" and lines[8] == ""
    assert lines[7] == "正文一段。"
    assert "![" not in out and ":::" not in out


def test_measure_grades_a_b_and_structure_metrics():
    r = lib_deai.measure(_article())
    assert not lib_deai.too_short(r)
    assert r["meta"]["篇数"] == 1 and r["meta"]["段数"] == 8
    counts = lib_deai.level_counts(r)
    assert counts["A"] == 8 and counts["B"] == 8  # 每段 1 处翻案腔 + 1 处顿号并列≥3
    text = lib_deai.title(r, 2)
    assert "去AI味检测报告" in text and "翻案腔" in text and "顿号并列≥3" in text
    assert "C" in text and "结构" in text


def test_measure_skips_image_lines_from_prose_stats():
    plain = lib_deai.measure(_article())
    with_img = lib_deai.measure(_article().replace("小钥工作台把", "![图](assets/a.png)\n\n小钥工作台把", 1))
    assert with_img["meta"]["段数"] == plain["meta"]["段数"]
    assert with_img["meta"]["万汉字"] == plain["meta"]["万汉字"]


def test_too_short_below_500_hanzi():
    assert lib_deai.too_short(lib_deai.measure("# 标题\n\n十来字的短文。\n"))
    assert not lib_deai.too_short(lib_deai.measure(_article()))


def test_quick_hint_only_when_a_hits_and_readable_length():
    assert lib_deai.quick_hint("# 标题\n\n十来字的短文。\n") is None
    clean = "# 标题\n\n" + "\n\n".join(
        ["今天把稿子从头看了一遍，改了两处事实，又把结尾那段重写成更短的句子，读着顺了不少。"] * 12)
    assert lib_deai.quick_hint(clean) is None
    hint = lib_deai.quick_hint(_article(), "ws-x")
    assert hint and "去 AI 味 A 级候选" in hint and "翻案腔 8 处" in hint
    assert "python scripts/deai_tone.py --dir ws-x" in hint


# ---------- CLI：第一步检测 + 快照 ----------

def test_cli_first_step_saves_before_snapshot(tmp_path, capsys):
    ws = _ws(tmp_path, _article())
    assert deai_tone.main(["--dir", str(ws)]) == 0
    out = capsys.readouterr().out
    assert "去AI味检测报告" in out and "改前快照" in out and "A 级原始命中 8 处" in out
    folder = ws / "assets" / "deai-tone"
    assert (folder / "before.md").read_text(encoding="utf-8") == _article()
    before = json.loads((folder / "before.json").read_text(encoding="utf-8"))
    assert len(before["hits"]["翻案腔"]) == 8
    assert before["structure"]["句长CV"] >= 0


def test_cli_no_save_and_json(tmp_path, capsys):
    ws = _ws(tmp_path, _article())
    assert deai_tone.main(["--dir", str(ws), "--no-save", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["meta"]["篇数"] == 1 and "hits" in data
    assert not (ws / "assets" / "deai-tone").exists()


def test_cli_too_short_refuses_without_snapshot(tmp_path, capsys):
    ws = _ws(tmp_path, "# 标题\n\n太短了。\n")
    assert deai_tone.main(["--dir", str(ws)]) == 1
    assert "汉字过少" in capsys.readouterr().out
    assert not (ws / "assets" / "deai-tone").exists()


def test_cli_missing_article(tmp_path, capsys):
    ws = tmp_path / "20261231-1201-empty"
    ws.mkdir()
    assert deai_tone.main(["--dir", str(ws)]) == 1
    assert "缺少文章源文件" in capsys.readouterr().out


# ---------- CLI：语义候选 / 汇总 / 合并 ----------

def test_cli_candidates_written(tmp_path, capsys):
    ws = _ws(tmp_path, _article())
    assert deai_tone.main(["--dir", str(ws), "--candidates"]) == 0
    out = capsys.readouterr().out
    assert "语义层候选" in out and "rename 8" in out and "cohesion 7" in out
    cand = json.loads((ws / "assets" / "deai-tone" / "candidates.json").read_text(encoding="utf-8"))
    assert set(cand) >= {"meta", "rename", "cohesion", "colon", "iso3"}
    assert cand["meta"]["n_candidates"] == 15
    assert all("label" not in c for c in cand["rename"])


def test_summarize_semantic_flags(monkeypatch):
    sem = {
        "rename": [{"line": 3, "label": "2组"}, {"line": 5, "label": "1组"},
                   {"line": 7, "label": "0组"}, {"line": 9, "label": "3组及以上"}],
        "cohesion": [{"line": i, "label": "明确承接"} for i in range(6)]
                    + [{"line": 99, "label": "主题跳转缺少说明"}]
                    + [{"line": 100 + i, "label": "明确承接"} for i in range(2)],
        "colon": [{"line": 11, "label": "结论提示"}, {"line": 12, "label": "定义或解释"},
                  {"line": 13, "label": "引语或人物发言"}],
        "iso3": [{"line": 21, "label": "高度同构"}, {"line": 25, "label": "部分同构"},
                 {"line": 31, "label": "高度同构"}],
    }
    s = lib_deai.summarize_semantic(sem)
    # 重命名：4 段共 2+1+0+3=6 组 → 1.5 次/段；重灾段 2/4 = 50%
    assert s["rename"]["groups"] == 6 and s["rename"]["per_para"] == 1.5
    assert s["rename"]["severe"] == 2 and s["rename"]["severe_ratio"] == 0.5 and s["rename"]["flag"]
    assert s["rename"]["lines"] == [3, 9]
    assert s["cohesion"]["longest"] == 6 and s["cohesion"]["flag"]
    assert s["cohesion"]["lines"] == [0, 1, 2, 3, 4, 5]
    assert s["colon"]["body_colons"] == 2 and s["colon"]["conclusion"] == 1 and s["colon"]["flag"]
    assert s["iso3"]["high"] == 2 and s["iso3"]["flag"] and s["iso3"]["lines"] == [21, 31]

    table = lib_deai.format_summary(s)
    assert "同义重命名" in table and "衔接连环" in table and "结论提示冒号" in table and "高度同构三连" in table
    assert table.count("⚠ 达到报告门槛") == 4
    assert "第 11 行" in table and "第 21 行、第 31 行" in table

    # 阴性：都不达门槛
    quiet = lib_deai.summarize_semantic({
        "rename": [{"line": 3, "label": "1组"}, {"line": 5, "label": "0组"},
                   {"line": 7, "label": "0组"}],
        "cohesion": [{"line": 3, "label": "主题跳转缺少说明"}],
        "colon": [{"line": 3, "label": "空转提示"}],
        "iso3": [{"line": 3, "label": "部分同构"}],
    })
    assert not any(quiet[k]["flag"] for k in ("rename", "cohesion", "colon", "iso3"))


def test_cli_summary_and_candidates_merge_semantic(tmp_path, capsys):
    ws = _ws(tmp_path, _article())
    folder = ws / "assets" / "deai-tone"
    folder.mkdir(parents=True, exist_ok=True)
    assert deai_tone.main(["--dir", str(ws), "--candidates", "--no-save"]) == 0
    cand = lib_deai.extract_candidates(_article())
    for c in cand["rename"]:
        c.update(label="1组", confidence="中", reason="同义链一次")
    for c in cand["cohesion"]:
        c.update(label="明确承接", confidence="高", reason="同类继续")
    cand["colon"].append({"type": "colon", "file": "article.md", "line": 11, "colon_before": "结论",
                          "colon_after": "展开", "sentence": "结论：展开", "label": "结论提示",
                          "confidence": "中", "reason": "结论先行"})
    cand["iso3"].append({"type": "iso3", "file": "article.md", "line": 31, "sents": ["a", "b", "c"],
                         "label": "高度同构", "confidence": "中", "reason": "骨架复用"})
    (folder / "semantic.json").write_text(json.dumps(cand, ensure_ascii=False), encoding="utf-8")
    capsys.readouterr()

    # 只抽缺判读的候选：已有判读被合并进来
    assert deai_tone.main(["--dir", str(ws), "--candidates",
                           "--semantic", "assets/deai-tone/semantic.json"]) == 0
    out = capsys.readouterr().out
    merged = json.loads((folder / "candidates.json").read_text(encoding="utf-8"))
    assert all(c.get("label") == "1组" for c in merged["rename"])
    assert all(c.get("label") == "明确承接" for c in merged["cohesion"])
    assert "语义层汇总" in out and "⚠ 达到报告门槛" in out
    assert (folder / "semantic-summary.md").exists()
    saved = json.loads((folder / "semantic.json").read_text(encoding="utf-8"))
    assert saved["iso3"][-1]["label"] == "高度同构"

    # --summary 单跑：打印汇总表（JSON 模式给结构）
    assert deai_tone.main(["--dir", str(ws), "--summary", "--json",
                           "--semantic", "assets/deai-tone/semantic.json", "--no-save"]) == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["cohesion"]["longest"] == 7 and summary["cohesion"]["flag"]
    assert summary["iso3"]["flag"] is False


def test_cli_summary_requires_semantic(tmp_path, capsys):
    ws = _ws(tmp_path, _article())
    assert deai_tone.main(["--dir", str(ws), "--summary"]) == 1
    assert "需要 --semantic" in capsys.readouterr().out
    assert deai_tone.main(["--dir", str(ws), "--summary", "--semantic", "不存在.json"]) == 1
    assert "需要 --semantic" in capsys.readouterr().out


# ---------- CLI：复测 + 对比报告 ----------

def test_cli_report_requires_snapshot(tmp_path, capsys):
    ws = _ws(tmp_path, _article())
    assert deai_tone.main(["--dir", str(ws), "--report"]) == 1
    assert "还没有改前检测快照" in capsys.readouterr().out


def test_cli_report_md_and_html_after_edit(tmp_path, capsys):
    ws = _ws(tmp_path, _article())
    folder = ws / "assets" / "deai-tone"
    assert deai_tone.main(["--dir", str(ws)]) == 0
    # 模拟按建议改写：去掉翻案腔与顿号并列
    fixed_para = ("小钥工作台把灵感、写作和配图放在一处。它是把从灵感到成稿的路串起来的工具。"
                  "每天记一条灵感，周末整理成选题，写作时直接调用，确实省心。")
    fixed = _article(para=fixed_para)
    (ws / "article.md").write_text(fixed, encoding="utf-8")
    capsys.readouterr()

    assert deai_tone.main(["--dir", str(ws), "--report"]) == 0
    out = capsys.readouterr().out
    assert "复测完成" in out and "A 级命中 8 → 0" in out
    report = (folder / "report.md").read_text(encoding="utf-8")
    assert "前后对比报告" in report and "<del>" in report and "article.md（改前）" in report
    after = json.loads((folder / "after.json").read_text(encoding="utf-8"))
    assert len(after["hits"]["翻案腔"]) == 0
    # 改前快照保持不变
    assert (folder / "before.md").read_text(encoding="utf-8") == _article()

    assert deai_tone.main(["--dir", str(ws), "--report", "--format", "html"]) == 0
    html = (folder / "report.html").read_text(encoding="utf-8")
    assert html.startswith("<!DOCTYPE html>") and "前后对比报告" in html
    assert "复测完成" in capsys.readouterr().out


def test_cli_report_carries_semantic_summary(tmp_path, capsys):
    ws = _ws(tmp_path, _article())
    folder = ws / "assets" / "deai-tone"
    assert deai_tone.main(["--dir", str(ws)]) == 0
    sem = {"rename": [{"line": 3, "label": "2组", "confidence": "中", "reason": "同义轮换",
                       "para": "示例段"}],
           "cohesion": [], "colon": [], "iso3": []}
    (folder / "semantic.json").write_text(json.dumps(sem, ensure_ascii=False), encoding="utf-8")
    capsys.readouterr()
    assert deai_tone.main(["--dir", str(ws), "--report", "--semantic", "assets/deai-tone/semantic.json"]) == 0
    report = (folder / "report.md").read_text(encoding="utf-8")
    assert "语义层判读" in report and "同义重命名" in report
    # 显式指定不存在的语义文件 → 拒绝
    assert deai_tone.main(["--dir", str(ws), "--report", "--semantic", "nope.json"]) == 1
    assert "找不到语义判读文件" in capsys.readouterr().out


def test_build_zip_includes_deai_report_when_present(tmp_path, monkeypatch):
    import build as build_mod
    if not hasattr(build_mod, "_export_zip"):
        pytest.skip("article.zip 导出不在当前检出版本（属于工作区并行改动，合入后自动生效）")
    from lib import validators  # noqa: F401  (加载包)
    ws = _ws(tmp_path, _article())
    folder = ws / "assets" / "deai-tone"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "report.md").write_text("# 报告\n", encoding="utf-8")
    (folder / "semantic-summary.md").write_text("| 指标 |\n", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["build.py", "--dir", str(ws), "--force"])
    build_mod.main()
    with zipfile.ZipFile(ws / "dist" / "article.zip") as zf:
        names = set(zf.namelist())
    assert {"deai-tone-report.md", "deai-tone-semantic-summary.md"} <= names


def test_validate_prints_deai_hint_without_changing_result(article_workspace, monkeypatch, capsys):
    import validate as validate_mod
    ws = article_workspace(_article())
    monkeypatch.setattr(validate_mod.validators, "validate", lambda *a, **k: [])
    monkeypatch.setattr(sys, "argv", ["validate.py", "--dir", str(ws)])
    with pytest.raises(SystemExit) as exc:
        validate_mod.main()
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "[提示] 去 AI 味 A 级候选" in out and "翻案腔 8 处" in out
    assert "error=0 warn=0 info=0" in out  # 提示不计入 findings


@pytest.mark.skipif(sys.platform != "win32", reason="GBK 控制台问题只出现在 Windows")
def test_deai_tone_survives_gbk_console(tmp_path):
    ws = _ws(tmp_path, _article())
    r = _run_cli("--dir", str(ws), "--no-save")
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
    stderr = r.stderr.decode("gbk", "replace")
    assert "UnicodeEncodeError" not in stderr
    r2 = _run_cli("--help")
    assert r2.returncode == 0
    assert "UnicodeEncodeError" not in r2.stderr.decode("gbk", "replace")
