# -*- coding: utf-8 -*-
import json
import sys

import intake
from lib import markdown, validators, workspace


def _codes(findings):
    return [code for _level, code, _msg in findings]


def test_only_title_is_empty_but_english_body_is_valid():
    title_only = validators.validate(markdown.parse("# 中文标题\n"))
    assert "empty" in _codes(title_only)
    english = validators.validate(markdown.parse(
        "# English title\n\nThis is a real paragraph with enough words to be an article body.\n"))
    assert "empty" not in _codes(english)


def test_code_or_image_only_is_not_a_body():
    only_code = validators.validate(markdown.parse("# 标题\n\n```python\nprint('x')\n```\n"))
    assert "empty" in _codes(only_code)
    image_only = validators.validate(markdown.parse("# 标题\n\n![配图](assets/a.png)\n"))
    assert "empty" in _codes(image_only)


def test_source_fact_checklist_must_be_reviewed(tmp_path):
    ws = tmp_path
    (ws / "sources").mkdir()
    facts = [{"quote": "2025 年增长 30%", "source": "来源 A", "status": "pending", "checked": ""}]
    (ws / "sources" / "facts.json").write_text(json.dumps({"facts": facts}, ensure_ascii=False), encoding="utf-8")
    blocks = markdown.parse("# 标题\n\n有效正文。\n")
    assert "source-fact-pending" in _codes(validators.validate(blocks, workspace=ws))

    facts[0].update(status="verified", checked="")
    (ws / "sources" / "facts.json").write_text(json.dumps({"facts": facts}, ensure_ascii=False), encoding="utf-8")
    assert "source-fact-unchecked" in _codes(validators.validate(blocks, workspace=ws))

    facts[0].update(checked="核对来源 A 原文表格第 2 行")
    (ws / "sources" / "facts.json").write_text(json.dumps({"facts": facts}, ensure_ascii=False), encoding="utf-8")
    assert not [c for c in _codes(validators.validate(blocks, workspace=ws)) if c.startswith("source-fact")]

    facts[0].update(status="dropped")
    (ws / "sources" / "facts.json").write_text(json.dumps({"facts": facts}, ensure_ascii=False), encoding="utf-8")
    assert not [c for c in _codes(validators.validate(blocks, workspace=ws)) if c.startswith("source-fact")]


def test_brief_placeholders_block_until_researched(tmp_path):
    ws = tmp_path
    (ws / "brief.md").write_text("# 素材简报\n\n- 目标读者：（待填：具体到职业/场景）\n", encoding="utf-8")
    blocks = markdown.parse("# 标题\n\n有效正文。\n")
    assert "brief-incomplete" in _codes(validators.validate(blocks, workspace=ws))
    (ws / "brief.md").write_text("# 素材简报\n\n- 目标读者：刚开始写作的运营新人\n", encoding="utf-8")
    assert "brief-incomplete" not in _codes(validators.validate(blocks, workspace=ws))
    # 原文素材里出现「待填」字样不算未填研究项
    (ws / "brief.md").write_text(
        "# 素材简报\n\n- 目标读者：运营新人\n\n## 九、素材原文\n\n原文里有（待填）字样\n",
        encoding="utf-8")
    assert "brief-incomplete" not in _codes(validators.validate(blocks, workspace=ws))


def test_source_overlap_warns_but_blockquote_counts_as_marked_quote(tmp_path):
    ws = tmp_path
    (ws / "sources").mkdir()
    long_text = "这是一段来自原素材的连续文字内容需要至少二十个字才能触发重合提示并且保留原样"
    (ws / "sources" / "01.md").write_text(long_text, encoding="utf-8")
    pasted = f"# 标题\n\n{long_text}\n"
    findings = validators.validate(markdown.parse(pasted), workspace=ws)
    assert "source-overlap" in _codes(findings)
    quoted = f"# 标题\n\n> 「{long_text}」——来源\n"
    findings = validators.validate(markdown.parse(quoted), workspace=ws)
    assert "source-overlap" not in _codes(findings)


def test_intake_downloads_available_source_images(tmp_path, monkeypatch):
    monkeypatch.setattr(workspace, "WORKSPACE_DIR", tmp_path / "workspaces")

    class Response:
        def __init__(self, content, content_type="image/png"):
            self.content = content
            self.headers = {"Content-Type": content_type}

        def raise_for_status(self):
            return None

    class Session:
        def get(self, url, headers, timeout):
            assert headers and timeout
            if url.endswith("/missing.png"):
                raise OSError("404")
            return Response(b"\x89PNG\r\n\x1a\n" + b"x" * 1200)

    monkeypatch.setattr("requests.Session", Session)
    page = tmp_path / "page.html"
    page.write_text(
        '<article><img src="https://example.com/gallery.png" alt="画廊">'
        '<img src="https://example.com/logo.png" alt="标志">'
        '<img src="https://example.com/missing.png" alt="缺失"></article>',
        encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["intake.py", "--file", str(page), "--platform", "wechat"])
    intake.main()

    ws = next((tmp_path / "workspaces").iterdir())
    images = json.loads((ws / "sources" / "images.json").read_text(encoding="utf-8"))["images"]
    assert [item["url"] for item in images] == ["https://example.com/gallery.png", "https://example.com/missing.png"]
    ok = next(item for item in images if item["ok"])
    assert (ws / ok["file"]).is_file()
    assert next(item for item in images if not item["ok"])["error"]
    brief = (ws / "brief.md").read_text(encoding="utf-8")
    assert "assets/source/" in brief and "优先用这些图" in brief


def test_intake_supports_multiple_sources_and_preserves_checked_facts(tmp_path, monkeypatch):
    monkeypatch.setattr(workspace, "WORKSPACE_DIR", tmp_path / "workspaces")
    f1 = tmp_path / "one.md"
    f2 = tmp_path / "two.html"
    f1.write_text("第一份素材提到 2025 年增长 30%。还有一段普通说明文字。", encoding="utf-8")
    f2.write_text("<article><h2>第二份标题</h2><p>第二份素材说 2024 年用户数是 100 万。其它文字。</p></article>",
                  encoding="utf-8")
    monkeypatch.setattr(sys, "argv", [
        "intake.py", "--file", str(f1), "--file", str(f2), "--platform", "wechat",
    ])
    intake.main()
    ws = next((tmp_path / "workspaces").iterdir())
    manifest = json.loads((ws / "sources" / "manifest.json").read_text(encoding="utf-8"))
    assert len(manifest["sources"]) == 2
    assert all((ws / item["file"]).is_file() for item in manifest["sources"])
    facts = json.loads((ws / "sources" / "facts.json").read_text(encoding="utf-8"))["facts"]
    assert len(facts) >= 2
    assert {f["source"] for f in facts} == {"one.md", "two.html"}
    brief = (ws / "brief.md").read_text(encoding="utf-8")
    assert "one.md" in brief and "two.html" in brief

    facts[0].update(status="verified", checked="已核对原文")
    (ws / "sources" / "facts.json").write_text(json.dumps({"facts": facts}, ensure_ascii=False), encoding="utf-8")
    old_source = (ws / manifest["sources"][0]["file"]).read_text(encoding="utf-8")
    f3 = tmp_path / "three.txt"
    f3.write_text("第三份素材给出 2023 年成本下降 12%。", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["intake.py", "--file", str(f3), "--dir", str(ws)])
    intake.main()

    merged = json.loads((ws / "sources" / "facts.json").read_text(encoding="utf-8"))["facts"]
    preserved = next(f for f in merged if f["quote"] == facts[0]["quote"])
    assert preserved["status"] == "verified" and preserved["checked"] == "已核对原文"
    assert any(f["source"] == "three.txt" and f["status"] == "pending" for f in merged)
    assert (ws / "brief.md.bak").exists()
    assert (ws / manifest["sources"][0]["file"]).read_text(encoding="utf-8") == old_source
    manifest2 = json.loads((ws / "sources" / "manifest.json").read_text(encoding="utf-8"))
    assert len(manifest2["sources"]) == 3


# ---------- 事实抽取增强（P1） ----------

def test_facts_extraction_goes_beyond_numbers():
    """数字句之外，实体主张（支持/参与/上线）也要进事实清单。"""
    material = (
        "GPT-6.3 于2025年12月发布。"
        "它支持长上下文与多模态输入。"
        "DeepSeek 参与了本次训练。"
        "普通句子没有任何事实信号。"
    )
    facts = intake._facts(material)
    types = {f["type"] for f in facts}
    assert "number" in types
    assert "claim" in types
    quotes = [f["quote"] for f in facts]
    assert any("参与了本次训练" in q for q in quotes)
    # 纯无信号句子不入选
    assert not any("普通句子" in q for q in quotes)


def test_facts_extraction_bounded_and_typed():
    """长句跳过、类型限量、结果带 type 字段。"""
    material = "。" .join([
        "产品A支持离线模式", "产品B支持云端同步", "产品C支持团队协作",
        "产品D支持多端同步", "产品E支持语音输入", "产品F支持手写识别",
        "产品G支持OCR识别", "产品H支持翻译功能", "x",  # 过短跳过
    ]) + "。"
    facts = intake._facts(material)
    assert all("type" in f for f in facts)
    assert all(len(f["quote"]) >= 8 for f in facts)
    claim_count = sum(1 for f in facts if f["type"] == "claim")
    assert claim_count <= intake._FACT_MAX_PER_TYPE


def test_intake_facts_carry_type_field(tmp_path, monkeypatch):
    """入库后 facts.json 每条带 type；merge 保留旧条目的已核验状态。"""
    monkeypatch.setattr(workspace, "WORKSPACE_DIR", tmp_path / "workspaces")
    f1 = tmp_path / "src.md"
    f1.write_text("模型A于2025年发布。它支持多模态输入。普通文字没有信号。", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["intake.py", "--file", str(f1), "--platform", "wechat"])
    intake.main()
    ws = next((tmp_path / "workspaces").iterdir())
    facts = json.loads((ws / "sources" / "facts.json").read_text(encoding="utf-8"))["facts"]
    assert facts, "至少抽到一条事实"
    assert all("type" in f for f in facts)
    assert any(f["type"] == "claim" for f in facts)
