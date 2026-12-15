from lib import markdown, style as style_mod, validators


def _emphasis(findings):
    return [msg for _, code, msg in findings if code.startswith("emphasis-")]


def test_section_without_emphasis_is_reported():
    blocks = markdown.parse(
        "# 标题\n\n## 有强调\n这一节 **重点** 在这。\n\n## 没强调\n这一节只有普通句子。\n")
    messages = _emphasis(validators.validate(blocks))
    assert len(messages) == 1 and "没强调" in messages[0]


def test_bold_and_highlight_in_paragraphs_and_lists_count_as_emphasis():
    blocks = markdown.parse(
        "# 标题\n\n## 段落加粗\n这一节 **重点** 在这。\n\n"
        "## 列表加粗\n- **要点**\n- 普通项\n\n"
        "## 列表高亮\n- 普通项\n- ==提醒== 这条别忘\n")
    assert _emphasis(validators.validate(blocks)) == []


def test_code_block_does_not_satisfy_emphasis():
    blocks = markdown.parse(
        "# 标题\n\n## 代码里的粗体不算\n这里有普通句子。\n```python\nx = '**不是强调**'\n```\n")
    messages = _emphasis(validators.validate(blocks))
    assert len(messages) == 1 and "代码里的粗体不算" in messages[0]


def test_section_without_prose_is_skipped():
    blocks = markdown.parse("# 标题\n\n## 只有图\n![配图](assets/a.png)\n")
    assert _emphasis(validators.validate(blocks)) == []


def test_body_is_checked_as_a_whole_without_h2():
    plain = markdown.parse("# 标题\n\n只有普通正文，没有强调。\n")
    assert len(_emphasis(validators.validate(plain))) == 1
    bolded = markdown.parse("# 标题\n\n只有 **一句重点** 的正文。\n")
    assert _emphasis(validators.validate(bolded)) == []


def test_golden_quote_is_optional():
    blocks = markdown.parse("# 标题\n\n## 一\n**重点**在这。\n\n## 二\n==提醒== 也在这。\n")
    findings = validators.validate(blocks)
    assert _emphasis(findings) == []
    assert not any(code.startswith("golden") or "金句" in msg for _, code, msg in findings)


def test_style_emphasis_recipe_can_relax_requirement():
    blocks = markdown.parse("# 标题\n\n## 一\n只有普通句子。\n")
    assert _emphasis(validators.validate(blocks, style={"emphasis": {"per_section_min": 0}})) == []


def test_common_connectives_are_not_high_risk_and_short_text_skips_density():
    for word in ("此外", "然而", "因此", "首先", "其次", "最后", "事实上"):
        assert word not in validators.HIGH_RISK_WORDS
    # 短文本即使触发一个套话，也不按「每千字密度」报噪声
    blocks = markdown.parse("# 标题\n\n此外，这件事值得说。\n")
    findings = validators.validate(blocks, style={"texture": {"max_risk_per_1000": 0.1}})
    assert not any(code == "style-risk" for _, code, _ in findings)


def test_ai_cliche_is_not_reported_twice():
    body = "赋能" + "这是一段用于凑长度的普通正文内容。" * 12
    blocks = markdown.parse(f"# 标题\n\n{body}\n")
    findings = validators.validate(blocks, style={"texture": {"max_risk_per_1000": 0.01}})
    assert sum(1 for _, code, _ in findings if code == "ai-cliche") == 1
    assert not any("赋能" in msg and code == "style-risk" for _, code, msg in findings)


def test_builtin_styles_ship_section_emphasis_recipe():
    styles = style_mod.list_styles()
    recipes = {s["id"]: s.get("emphasis") or {} for s in styles}
    assert len(recipes) == 6
    for sid, recipe in recipes.items():
        assert recipe.get("per_section_min", 0) >= 1, sid
        assert set(recipe.get("allow") or []) == {"bold", "highlight"}, sid
        assert recipe.get("golden_quote") == "optional", sid
    assert len({recipe["note"] for recipe in recipes.values()}) == len(recipes)
