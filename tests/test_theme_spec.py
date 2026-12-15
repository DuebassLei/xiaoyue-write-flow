import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "wechat-theme-spec" / "scripts" / "check_theme_spec.py"


def _load():
    spec = importlib.util.spec_from_file_location("check_theme_spec", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_current_themes_have_no_errors():
    mod = _load()
    themes_dir = ROOT / "references" / "themes"
    index = json.loads((themes_dir / "index.json").read_text(encoding="utf-8"))
    for entry in index["themes"]:
        theme = json.loads((themes_dir / f"{entry['id']}.json").read_text(encoding="utf-8"))
        errors = [i for i in mod.scan_theme(theme) if i["level"] == "error"]
        assert errors == [], f"{entry['id']} 有 error: {errors}"


def test_unregistered_theme_is_rejected_by_loader_and_gate(tmp_path, monkeypatch):
    import pytest

    from lib import theme as theme_mod

    themes = tmp_path / "themes"
    themes.mkdir()
    (themes / "index.json").write_text(
        json.dumps({"themes": [{"id": "ok", "label": "OK"}]}), encoding="utf-8")
    (themes / "ok.json").write_text(json.dumps({"id": "ok", "label": "OK"}), encoding="utf-8")
    (themes / "rogue.json").write_text(json.dumps({"id": "rogue", "label": "Rogue"}), encoding="utf-8")

    monkeypatch.setattr(theme_mod, "THEMES_DIR", themes)
    assert [t["id"] for t in theme_mod.list_themes()] == ["ok"]
    with pytest.raises(ValueError, match="未在 index.json 登记"):
        theme_mod.load_theme("rogue")

    mod = _load()
    assert mod.main(["--themes-dir", str(themes)]) == 1


def test_gradient_and_important_are_blocked():
    mod = _load()
    theme = {
        "id": "x",
        "label": "x",
        "description": "",
        "swatch": [],
        "p": "color:#111;background:linear-gradient(transparent 62%,#F7E3D5 62%);",
        "strong": "color:#111!important;",
    }
    rules = {i["rule"] for i in mod.scan_theme(theme) if i["level"] == "error"}
    assert "no-text-bg-gradient" in rules
    assert "no-important" in rules


def test_line_height_and_height_zero_blocked():
    mod = _load()
    theme = {
        "id": "x",
        "label": "x",
        "description": "",
        "swatch": [],
        "p": "font-size:16px;line-height:10px;",
        "h2": "height:0;",
    }
    rules = {i["rule"] for i in mod.scan_theme(theme) if i["level"] == "error"}
    assert "line-height-overlap" in rules
    assert "height-zero" in rules
