# -*- coding: utf-8 -*-
"""文章工作区管理：按『时间戳 + 标题』创建与定位目录，避免产物散落。

目录约定：
    workspace/<YYYYMMDD-HHMM>-<slug>/
        article.md      # 作者编辑的源文件（Markdown）
        meta.json       # 元信息（标题/平台/主题/状态/时间）
        assets/         # 图片等素材
        dist/           # 渲染产物（wechat.html / preview.html / *.json）
"""
from __future__ import annotations

import json
import re
import unicodedata
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKSPACE_DIR = ROOT / "workspace"
THEMES_DIR = ROOT / "references" / "themes"
TEMPLATES_DIR = ROOT / "templates"


def slugify(title: str, maxlen: int = 24) -> str:
    """把标题转为安全的目录名，保留中英文与数字。"""
    s = unicodedata.normalize("NFKC", title or "").strip()
    s = re.sub(r"[\\/:*?\"<>|\r\n\t]+", "-", s)
    s = re.sub(r"\s+", "-", s)
    s = re.sub(r"-{2,}", "-", s).strip("-.")
    if len(s) > maxlen:
        s = s[:maxlen].rstrip("-.")
    return s or "untitled"


def _write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def read_json(path: Path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def create_workspace(title: str, platform: str = "wechat", theme: str = "olive-green",
                     style: str | None = None) -> Path:
    """创建一篇文章的独立工作区，返回目录路径。"""
    now = datetime.now()
    stamp = now.strftime("%Y%m%d-%H%M")
    slug = slugify(title)
    base = WORKSPACE_DIR / f"{stamp}-{slug}"
    if base.exists():
        i = 2
        while Path(f"{base}-{i}").exists():
            i += 1
        base = Path(f"{base}-{i}")

    (base / "assets").mkdir(parents=True)
    (base / "dist").mkdir()

    # 用统一模板初始化 article.md
    tpl_path = TEMPLATES_DIR / "article.md"
    if tpl_path.exists():
        article = tpl_path.read_text(encoding="utf-8").replace("{{TITLE}}", title)
    else:
        article = f"# {title}\n\n在此开始写作……\n"
    (base / "article.md").write_text(article, encoding="utf-8")

    meta = {
        "title": title,
        "slug": slug,
        "created_at": now.strftime("%Y-%m-%d %H:%M:%S"),
        "platform": platform,
        "theme": theme,
        "status": "draft",
        "files": ["article.md", "meta.json", "assets/", "dist/"],
    }
    if style:
        meta["style"] = style
    _write_json(base / "meta.json", meta)
    return base


def load_meta(ws: Path) -> dict:
    return read_json(Path(ws) / "meta.json", default={}) or {}


def update_meta(ws: Path, **kwargs) -> dict:
    meta = load_meta(ws)
    meta.update(kwargs)
    _write_json(Path(ws) / "meta.json", meta)
    return meta


def resolve_workspace(target: str | None) -> Path:
    """解析目标工作区：支持显式目录路径，或为空时取最新一篇。"""
    if target:
        p = Path(target)
        if p.is_dir():
            return p
        # 允许传时间戳前缀或 slug
        if WORKSPACE_DIR.exists():
            dirs = sorted((d for d in WORKSPACE_DIR.iterdir() if d.is_dir()), reverse=True)
            for d in dirs:
                if d.name == target:
                    return d
            for d in dirs:
                if d.name.startswith(target) or load_meta(d).get("slug") == target:
                    return d
        raise FileNotFoundError(f"找不到工作区：{target}")

    if not WORKSPACE_DIR.exists():
        raise FileNotFoundError("workspace 目录不存在，请先运行 new_article.py 创建文章")
    dirs = sorted([d for d in WORKSPACE_DIR.iterdir() if d.is_dir()], reverse=True)
    if not dirs:
        raise FileNotFoundError("尚无任何文章工作区，请先运行 new_article.py")
    return dirs[0]
