# -*- coding: utf-8 -*-
"""发布审阅：先生成不推送的本地预览，确认后按同一份快照推送。

审阅版本 revision 绑定：文章、正文图片、封面、主题、风格、draft 动作、标题/作者/摘要、
质检结果与 --force。确认时若任何输入有变化，要求重新审阅，不会悄悄推送新内容。
"""
from __future__ import annotations

import base64
import hashlib
import html
import json
import mimetypes
import shutil
from pathlib import Path

from . import cover, markdown, theme, validators, wechat_api
from .platforms.wechat import draft_fields

STAGE_NAME = ".publish-review"
REPORT_NAME = "publish-review.json"
PREVIEW_NAME = "publish-review.html"


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _sha_json(obj) -> str:
    return _sha(_canonical(obj).encode("utf-8"))


def _safe_child(stage: Path, rel: str) -> Path:
    path = (stage / rel).resolve()
    try:
        path.relative_to(stage.resolve())
    except ValueError:
        raise ValueError(f"审阅快照路径越界：{rel}")
    return path


def _collect_images(ws: Path, blocks):
    """校验正文中的图片：必须是工作区内的本地文件，返回 {src: Path}。"""
    paths = {}
    for item in validators.image_sources(blocks):
        src = item.get("src") or ""
        if not src:
            continue
        if src.startswith("data:"):
            raise ValueError("推送草稿需要可上传的本地图片，请把正文中的 data URI 保存到 assets/ 后引用")
        if src.startswith(("http://", "https://")):
            raise ValueError(f"外链图片无法随草稿上传，请下载到 assets/ 后改用相对路径：{src}")
        path = (ws / src).resolve()
        try:
            path.relative_to(ws.resolve())
        except ValueError:
            raise ValueError(f"正文图片必须位于工作区内：{src}")
        if not path.is_file():
            raise ValueError(f"本地图片不存在：{src}")
        paths[src] = path
    return paths


def _cover_path(ws: Path, args, meta, blocks, th, style) -> Path:
    cover_arg = getattr(args, "cover", "") or ""
    if cover_arg:
        path = Path(cover_arg)
        if not path.is_absolute():
            path = ws / path
        path = path.resolve()
        if not path.is_file():
            raise ValueError(f"封面不存在：{path}")
        return path
    path = ws / "assets" / "cover.png"
    if not path.is_file():
        title = markdown.extract_title(blocks, meta.get("title") or "未命名文章")
        try:
            cover.generate(ws, title, th, out=path, kicker=(style or {}).get("label", ""))
        except Exception as exc:  # noqa: BLE001
            raise ValueError(f"自动生成封面失败，请用 --cover 指定封面：{exc}")
    if not path.is_file():
        raise ValueError("封面不存在：请准备 assets/cover.png 或用 --cover 指定")
    return path.resolve()


def _payload_from_stage(stage: Path, report):
    article = _safe_child(stage, "article.md")
    theme_path = _safe_child(stage, "theme.json")
    blocks = markdown.parse(article.read_text(encoding="utf-8"))
    th = json.loads(theme_path.read_text(encoding="utf-8"))
    files = {src: _safe_child(stage, rel) for src, rel in report["image_files"].items()}
    cover_path = _safe_child(stage, report["cover_file"])
    return blocks, th, files, cover_path, report.get("draft_media_id")


def write_preview(ws: Path, adapter, report, revision, payload) -> Path:
    blocks, th, image_files, cover_path, _ = payload

    def uri(path: Path) -> str:
        mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode("ascii")

    body = adapter.format(blocks, th, {src: uri(p) for src, p in image_files.items()})
    action = (f"更新已有草稿（{report['draft_media_id']}）" if report["action"] == "update"
              else "新建草稿")
    info = "\n".join([
        f"工作区：{report['workspace']}",
        f"目标平台：{adapter.display_name}（{report['platform']}）",
        f"AppID：{report['appid'] or '（未配置）'}",
        f"推送动作：{action}",
        f"排版主题：{report['theme']}",
        f"标题：{report['title']}",
        f"作者：{report['author']}",
        f"摘要：{report['digest']}",
        f"留言：{'开启' if report['open_comment'] else '关闭'}",
        f"强制推送：{'是' if report['force'] else '否'}",
        f"审阅版本：{revision}",
    ])
    notes = "\n".join(f"[{level}] {msg}" for level, _code, msg in report["findings"])
    out = ws / "dist"
    out.mkdir(exist_ok=True)
    preview = out / PREVIEW_NAME
    preview.write_text(
        '<!doctype html><html lang="zh-CN"><meta charset="utf-8">'
        '<title>微信草稿推送审阅</title><body style="max-width:760px;margin:24px auto;padding:0 16px">'
        '<h1>微信草稿推送审阅</h1>'
        '<p style="color:#b45309">此页仅为本地审阅，尚未推送任何草稿。</p>'
        f'<pre style="white-space:pre-wrap">{html.escape(info + chr(10) + notes)}</pre>'
        f'<img alt="封面" style="max-width:100%" src="{uri(cover_path)}"><hr>{body}</body></html>',
        encoding="utf-8",
    )
    return preview


def prepare(ws, meta, args, adapter, style, findings):
    """生成审阅快照与本地预览，不调用微信接口。快照目录只覆盖本次引用到的文件。"""
    ws = Path(ws).resolve()
    theme_id = getattr(args, "theme", None) or meta.get("theme") or theme.default_theme_id()
    th = theme.load_theme(theme_id)
    source = (ws / "article.md").read_bytes()
    blocks = markdown.parse(source.decode("utf-8"))
    images = _collect_images(ws, blocks)
    cover_path = _cover_path(ws, args, meta, blocks, th, style)

    stage = ws / "dist" / STAGE_NAME
    (stage / "images").mkdir(parents=True, exist_ok=True)
    (stage / "cover").mkdir(parents=True, exist_ok=True)

    (stage / "article.md").write_bytes(source)
    (stage / "theme.json").write_text(json.dumps(th, ensure_ascii=False, indent=2), encoding="utf-8")
    image_files = {}
    image_hashes = {}
    for i, (src, path) in enumerate(sorted(images.items())):
        rel = f"images/{i:02d}{path.suffix or '.bin'}"
        target = stage / rel
        shutil.copyfile(path, target)
        image_files[src] = rel
        image_hashes[src] = _sha(path.read_bytes())
    cover_rel = f"cover/cover{cover_path.suffix or '.png'}"
    shutil.copyfile(cover_path, stage / cover_rel)

    appid, _secret = wechat_api.resolve_credentials(
        getattr(args, "appid", None), getattr(args, "appsecret", None))
    title, author, digest = draft_fields(blocks, meta, getattr(args, "digest", "") or "")
    new_draft = bool(getattr(args, "new_draft", False))
    existing_id = None if new_draft else meta.get("draft_media_id")
    report = {
        "workspace": str(ws),
        "platform": adapter.name,
        "theme": theme_id,
        "theme_sha256": _sha_json(th),
        "style_sha256": _sha_json(style or {}),
        "meta_platform": meta.get("platform"),
        "meta_theme": meta.get("theme"),
        "meta_style": meta.get("style"),
        "title": title[:64],
        "author": author[:8],
        "digest": digest[:120],
        "digest_arg": getattr(args, "digest", "") or "",
        "action": "update" if existing_id else "create",
        "draft_media_id": existing_id,
        "new_draft": new_draft,
        "open_comment": not bool(getattr(args, "no_comment", False)),
        "appid": appid,
        "article_sha256": _sha(source),
        "images": image_hashes,
        "image_files": image_files,
        "cover": str(cover_path),
        "cover_sha256": _sha(cover_path.read_bytes()),
        "cover_file": cover_rel,
        "findings": [[level, code, msg] for level, code, msg in findings],
        "force": (not validators.passed(findings)) and bool(getattr(args, "force", False)),
        "render_sha256": _sha(adapter.format(blocks, th).encode("utf-8")),
    }
    revision = _sha_json(report)
    out = ws / "dist"
    (out / REPORT_NAME).write_text(
        json.dumps({**report, "revision": revision}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    preview = write_preview(ws, adapter, report, revision, _payload_from_stage(stage, report))
    return report, revision, preview


def load_reviewed(ws: Path, revision: str):
    """校验并载入审阅快照（确认推送只使用这里的文件）。"""
    ws = Path(ws).resolve()
    report_path = ws / "dist" / REPORT_NAME
    try:
        data = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ValueError("找不到可用的审阅记录，请先运行审阅命令（不带 --confirm）")
    if data.get("revision") != revision:
        raise ValueError("审阅版本不存在或已过期，请重新运行审阅命令")
    report = {k: v for k, v in data.items() if k != "revision"}
    if _sha_json(report) != revision:
        raise ValueError("审阅记录校验失败（文件可能被修改），请重新审阅")
    if report.get("workspace") != str(ws):
        raise ValueError("工作区与审阅记录不一致，请在该工作区重新审阅")
    stage = ws / "dist" / STAGE_NAME
    try:
        article = _safe_child(stage, "article.md")
        if _sha(article.read_bytes()) != report["article_sha256"]:
            raise ValueError("审阅快照中的 article.md 已损坏")
        for src, rel in report["image_files"].items():
            path = _safe_child(stage, rel)
            if _sha(path.read_bytes()) != report["images"].get(src):
                raise ValueError(f"审阅快照中的图片已损坏：{src}")
        cover_path = _safe_child(stage, report["cover_file"])
        if _sha(cover_path.read_bytes()) != report["cover_sha256"]:
            raise ValueError("审阅快照中的封面已损坏")
        theme_path = _safe_child(stage, "theme.json")
        if _sha_json(json.loads(theme_path.read_text(encoding="utf-8"))) != report["theme_sha256"]:
            raise ValueError("审阅快照中的主题已损坏")
        payload = _payload_from_stage(stage, report)
    except (OSError, ValueError) as exc:
        raise ValueError(f"审阅快照不可用：{exc}；请重新审阅")
    return report, payload


def verify_current(ws, meta, adapter, style, findings, report):
    """确认审阅后工作区没有变化；有变化就拒绝旧版本。"""
    ws = Path(ws).resolve()
    reasons = []
    try:
        source = (ws / "article.md").read_bytes()
    except OSError as exc:
        raise ValueError(f"审阅版本已过期：无法读取 article.md（{exc}）")
    if _sha(source) != report["article_sha256"]:
        reasons.append("article.md 已修改")
    blocks = markdown.parse(source.decode("utf-8"))
    try:
        images = _collect_images(ws, blocks)
        current_images = {src: _sha(path.read_bytes()) for src, path in images.items()}
    except ValueError as exc:
        current_images = None
        reasons.append(str(exc))
    if current_images is not None and current_images != report["images"]:
        reasons.append("正文图片已增加/删除/修改")
    if meta.get("platform") != report.get("meta_platform"):
        reasons.append("meta.platform 已改变")
    if meta.get("theme") != report.get("meta_theme"):
        reasons.append("meta.theme 已改变")
    if meta.get("style") != report.get("meta_style"):
        reasons.append("meta.style 已改变")
    try:
        current_theme = theme.load_theme(report["theme"])
        if _sha_json(current_theme) != report["theme_sha256"]:
            reasons.append("主题文件已改变")
    except (OSError, ValueError, FileNotFoundError):
        reasons.append("主题不存在或不可用")
        current_theme = None
    if _sha_json(style or {}) != report["style_sha256"]:
        reasons.append("风格包已改变")
    cover_path = Path(report["cover"])
    if not cover_path.is_file() or _sha(cover_path.read_bytes()) != report["cover_sha256"]:
        reasons.append("封面已修改或消失")
    title, author, digest = draft_fields(blocks, meta, report.get("digest_arg", ""))
    if (title[:64], author[:8], digest[:120]) != (report["title"], report["author"], report["digest"]):
        reasons.append("标题/作者/摘要已改变")
    existing_id = None if report["new_draft"] else meta.get("draft_media_id")
    action = "update" if existing_id else "create"
    if action != report["action"] or existing_id != report["draft_media_id"]:
        reasons.append("草稿目标已改变（新建/更新动作或已有草稿 ID 不一致）")
    current_findings = [[level, code, msg] for level, code, msg in findings]
    if current_findings != report["findings"]:
        reasons.append("当前质检结果与审阅时不一致")
    if current_theme is not None:
        try:
            if _sha(adapter.format(blocks, current_theme).encode("utf-8")) != report["render_sha256"]:
                reasons.append("渲染结果与审阅时不一致")
        except Exception:  # noqa: BLE001
            reasons.append("当前内容无法渲染")
    if reasons:
        detail = "；".join(dict.fromkeys(reasons))
        raise ValueError(f"审阅版本已过期：{detail}。请重新运行审阅命令，确认新版本后再推送")
