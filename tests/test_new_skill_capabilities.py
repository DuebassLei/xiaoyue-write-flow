# -*- coding: utf-8 -*-
"""新增子技能回归：朱雀句法指纹体检 / 开头横幅 / 动画卡片 / 串推素材包."""
import importlib.util
import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


deai_scan = _load("zhuque_deai_scan", "skills/zhuque-deai-loop/scripts/deai_scan.py")
banner_svg = _load("opening_banner_svg", "skills/opening-banner/scripts/banner_svg.py")
thread_pack = _load("repurpose_thread_pack", "skills/repurpose-thread/scripts/thread_pack.py")

SAMPLE_MD = """---
title: 老标题
---

# 测试标题：副题在这里

<!-- 注释不该进检测 -->

正文开头，这是一句话。

## 一、第一小节 | FIRST SECTION

这里有：冒号；还有「引号」。

[截图：一张图]

```svg-steps 步骤
第一步 | 说明
```

```
作者原始 Prompt 必须保留
```
"""


def test_deai_clean_detection_text_strips_markup_keeps_code():
    text = deai_scan.clean_detection_text(SAMPLE_MD)
    assert "注释不该进检测" not in text
    assert "FIRST SECTION" not in text
    assert "截图" not in text
    assert "svg-steps" not in text
    assert "作者原始 Prompt 必须保留" in text
    assert "#" not in text


def test_deai_metrics_flags_bad_fingerprint():
    m = deai_scan.compute_metrics("这是短句。" * 60 + "这也是：冒号，还有、顿号。")
    assert m["chars"] > 0
    assert m["comma_ratio"] < 2.0
    assert m["colon_per_1000"] > 1.5
    assert m["dunhao_per_1000"] > 0
    findings = deai_scan.build_findings(m)
    codes = {f["code"] for f in findings}
    assert "deai-comma-ratio" in codes and "deai-colon" in codes


def test_deai_scan_main_save_and_emit(article_workspace, capsys):
    ws = article_workspace(SAMPLE_MD)
    rc = deai_scan.main(["--dir", str(ws), "--save", "--emit-text", "assets/zhuque-text.txt"])
    assert rc == 0
    assert (ws / "assets" / "deai-report.md").exists()
    out = (ws / "assets" / "zhuque-text.txt").read_text(encoding="utf-8")
    assert "作者原始 Prompt 必须保留" in out
    assert "逗句比" in capsys.readouterr().out

    rc = deai_scan.main(["--dir", str(ws), "--json"])
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert "comma_ratio" in data["metrics"] and "findings" in data


def test_banner_auto_spec_and_svg(article_workspace, capsys):
    ws = article_workspace("# 测试标题：副题在这里\n\n## 一、第一小节\n\n正文。\n\n## 二、第二小节\n\n正文。\n")
    spec = banner_svg.auto_spec_from((ws / "article.md").read_text(encoding="utf-8"))
    assert spec["title"] == "测试标题"
    assert spec["subtitle"] == "副题在这里"
    assert spec["keywords"][:2] == ["第一小节", "第二小节"]

    rc = banner_svg.main(["--dir", str(ws)])
    assert rc == 0
    svg_path = ws / "assets" / "banner.svg"
    assert svg_path.exists() and (ws / "assets" / "banner.html").exists()
    ET.fromstring(svg_path.read_text(encoding="utf-8"))
    assert "测试标题" in svg_path.read_text(encoding="utf-8")
    assert (ws / "assets" / "banner-spec.json").exists()
    assert "开头横幅已生成" in capsys.readouterr().out


def test_banner_no_anim_and_check_spec(article_workspace):
    ws = article_workspace("# 短标题\n")
    rc = banner_svg.main(["--dir", str(ws), "--title", "很" * 30, "--no-anim"])
    assert rc == 0
    svg = (ws / "assets" / "banner.svg").read_text(encoding="utf-8")
    assert "<animate" not in svg
    assert any("24 字" in w for w in banner_svg.check_spec({"title": "x" * 30}))


def test_wechat_svg_cards_layout_runs(tmp_path):
    cards = tmp_path / "cards.md"
    cards.write_text(
        "---\noutro: false\n---\n\n# 动画卡\n\n"
        "```svg-steps 三步走\n第一步 | 打开首页\n第二步 | 引用素材\n第三步 | 直接发送\n```\n",
        encoding="utf-8",
    )
    out = tmp_path / "out"
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    r = subprocess.run(
        [sys.executable, str(ROOT / "skills/wechat-svg-cards/scripts/layout.py"),
         str(cards), "--out", str(out)],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=120, env=env,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    html = list(out.glob("*.html"))
    assert html and "<svg" in html[0].read_text(encoding="utf-8")


def test_thread_pack_has_block_ids(article_workspace, capsys):
    ws = article_workspace("# 标题\n\n## 第一节\n\n一句正文。\n")
    rc = thread_pack.main(["--dir", str(ws)])
    assert rc == 0
    pack = (ws / "assets" / "thread-pack.md").read_text(encoding="utf-8")
    assert "b_1" in pack and "一句正文" in pack
    capsys.readouterr()
    rc = thread_pack.main(["--dir", str(ws), "--json"])
    assert rc == 0
    items = json.loads(capsys.readouterr().out)
    assert items[0]["id"] == "b_1" and items[0]["type"] == "title"
