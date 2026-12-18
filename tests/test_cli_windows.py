# -*- coding: utf-8 -*-
"""Windows 真实 CLI 测试：GBK 控制台 + 系统默认编码下，脚本不能因输出符号崩溃。

这些用例用 subprocess 起真实进程，并故意不设 PYTHONIOENCODING，
模拟 Windows 用户双击/终端直接运行时的默认环境（cp936/GBK）。
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _run(script, *args, env_extra=None):
    env = {k: v for k, v in os.environ.items() if k != "PYTHONIOENCODING"}
    if env_extra:
        env.update(env_extra)
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts" / script), *args],
        cwd=ROOT, capture_output=True, timeout=120, env=env,
    )


def _ws(tmp_path, markdown="# 标题\n\n这是一段足够长的正文。" * 20, meta_style=None):
    ws = tmp_path / "20260402-1200-win-cli"
    ws.mkdir(parents=True)
    (ws / "article.md").write_text(markdown, encoding="utf-8")
    meta = {"title": "win cli 测试", "platform": "wechat", "theme": "olive-green"}
    if meta_style:
        meta["style"] = meta_style
    (ws / "meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    return ws


@pytest.mark.skipif(sys.platform != "win32", reason="GBK 控制台问题只出现在 Windows")
def test_validate_survives_gbk_console(tmp_path):
    """有 error 发现项时（会输出 ✗），进程在 GBK 控制台也不崩，退出码语义正确。"""
    ws = tmp_path / "20260402-1201-win-err"
    ws.mkdir(parents=True)
    # 空 article.md → empty error，必然触发 ✗ 符号输出
    (ws / "article.md").write_text("# 只有标题\n", encoding="utf-8")
    (ws / "meta.json").write_text('{"title":"t","platform":"wechat"}', encoding="utf-8")
    r = _run("validate.py", "--dir", str(ws))
    assert r.returncode != 0, "应为质检未通过的退出码"
    assert "UnicodeEncodeError" not in r.stderr.decode("utf-8", "replace")
    assert b"\xe2\x9c\x97" in r.stdout or "??" in r.stdout.decode("gbk", "replace")


def test_style_missing_is_warn_not_silent(tmp_path):
    """meta 引用已删除风格时：退出码仍以阻断项为准，但输出里必须出现 style-missing。"""
    ws = _ws(tmp_path, meta_style="tech-tutorial")
    r = _run("validate.py", "--dir", str(ws))
    out = r.stdout.decode("utf-8", "replace")
    assert "style-missing" in out, "缺失风格必须显式报告"
    assert "找不到风格包" in out
    assert "实际使用默认风格" in out
    # 文章本身健康 → 通过
    assert r.returncode == 0


def test_style_missing_error_message_printable_on_gbk(tmp_path):
    """报错信息本身含 ✓/✗ 时，进程不能崩。"""
    ws = _ws(tmp_path, markdown="# 标题\n", meta_style="不存在-风格")
    r = _run("validate.py", "--dir", str(ws))
    assert "UnicodeEncodeError" not in r.stderr.decode("utf-8", "replace")


def test_build_survives_gbk_console(tmp_path):
    ws = _ws(tmp_path)
    r = _run("build.py", "--dir", str(ws))
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
    assert "UnicodeEncodeError" not in r.stderr.decode("utf-8", "replace")


def test_env_credentials_precede_config(monkeypatch):
    """环境变量凭证优先于 config.json（纯逻辑测试，无网络）。"""
    from lib import wechat_api
    monkeypatch.setattr(wechat_api, "CONFIG_PATH", Path("nonexistent-config.json"))
    monkeypatch.setenv("WECHAT_APPID", "env-id")
    monkeypatch.setenv("WECHAT_APPSECRET", "env-secret")
    assert wechat_api.resolve_credentials(None, None) == ("env-id", "env-secret")
    # 命令行优先
    assert wechat_api.resolve_credentials("cli-id", "cli-secret") == ("cli-id", "cli-secret")
    # 混合补全：命令行 id + 环境变量 secret
    assert wechat_api.resolve_credentials("cli-id", None) == ("cli-id", "env-secret")
    monkeypatch.delenv("WECHAT_APPID")
    monkeypatch.delenv("WECHAT_APPSECRET")


def test_xhs_cards_gbk_console(tmp_path):
    """xhs_cards --help 在 GBK 控制台不崩（argparse help 含中文与长破折号）。"""
    r = _run("xhs_cards.py", "--help")
    assert r.returncode == 0
    assert "UnicodeEncodeError" not in r.stderr.decode("utf-8", "replace")


def test_style_manager_validate_gbk_console():
    """style_manager --validate 输出 ✓/✗，在 GBK 控制台不崩（回归：曾真实崩溃）。"""
    r = _run("style_manager.py", "--validate")
    assert r.returncode == 0
    assert "UnicodeEncodeError" not in r.stderr.decode("utf-8", "replace")
