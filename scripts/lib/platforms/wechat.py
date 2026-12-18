# -*- coding: utf-8 -*-
"""微信公众号平台适配器：格式化（内联 HTML）+ 推送草稿箱。"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Dict, List, Any

from .base import PlatformAdapter
from .. import renderer, validators, wechat_api


def image_problems(blocks: List[Dict[str, Any]], workspace: Path):
    """返回 (缺失的本地图, 外链图)；公众号正文只能使用已上传的 CDN 图。"""
    missing: List[str] = []
    external: List[str] = []
    for item in validators.image_sources(blocks):
        src = item.get("src") or ""
        if not src or src.startswith("data:"):
            continue
        if src.startswith(("http://", "https://")):
            external.append(src)
        elif not (Path(workspace) / src).exists():
            missing.append(src)
    return missing, external


class WechatAdapter(PlatformAdapter):
    name = "wechat"
    display_name = "微信公众号"
    publish_ready = True

    def format(self, blocks: List[Dict[str, Any]], theme: Dict, image_map: Dict[str, str] | None = None) -> str:
        # 公众号正文不支持 JS，预览专用的交互控件（如「复制提示词」按钮）不输出
        return renderer.render_article(blocks, theme, image_map, interactive=False)

    def build_assets(self, workspace: Path, theme: Dict, inline: bool = True) -> Dict[str, str]:
        """本地成品 wechat.html。

        inline=True（默认）：图片转 data URI 内联，直接复制粘贴到公众号也能带图；
        inline=False：图片路径前置 ../，仅适合在浏览器里查看。
        """
        from .. import markdown
        from ..inline_images import inline_images
        ws = Path(workspace)
        blocks = markdown.parse((ws / "article.md").read_text(encoding="utf-8"))
        missing, external = image_problems(blocks, ws)
        if missing:
            print("[警告] 正文引用了不存在的本地图片，构建产物会缺少这些图：" + "，".join(missing),
                  file=sys.stderr)
        if external:
            print("[警告] 正文含外链图片，推送到公众号会裂图；请下载到 assets/ 后改用相对路径："
                  + "，".join(external), file=sys.stderr)
        if inline:
            view_blocks = inline_images(blocks, ws)
        else:
            view_blocks = []
            for b in blocks:
                if b["type"] == "img":
                    src = b["src"]
                    if not src.startswith(("http://", "https://", "data:")):
                        src = "../" + src
                    view_blocks.append({**b, "src": src})
                else:
                    view_blocks.append(b)
        html = self.format(view_blocks, theme)
        out = ws / "dist" / "wechat.html"
        out.write_text(html, encoding="utf-8")
        return {out.name: "公众号成品（全内联样式 + 图片内联，可直接粘贴）"}

    @staticmethod
    def _upload_images(token: str, files: dict) -> dict:
        """逐张上传正文图；单张失败回退为本地路径并告警，不中断整篇。"""
        image_map: Dict[str, str] = {}
        for src, path in files.items():
            try:
                image_map[src] = wechat_api.upload_content_image(token, str(path))
            except (RuntimeError, OSError, wechat_api.requests.RequestException) as e:
                print(f"[警告] 正文图 {src} 上传失败（{e}），该图将使用本地路径推送，"
                      f"公众号端可能显示异常；建议修复后重新推送")
                image_map[src] = src
        return image_map

    def publish_reviewed(self, report, payload, credentials):
        """Send only the fields and files captured for this review."""
        blocks, theme, files, cover, existing_id = payload
        token = wechat_api.get_access_token(*credentials)
        image_map = self._upload_images(token, files)
        content = self.format(blocks, theme, image_map)
        thumb_id = wechat_api.add_thumb_material(token, str(cover))
        article = wechat_api.draft_article(report['title'], report['author'], report['digest'],
                                         content, thumb_id, report['open_comment'])
        if existing_id:
            media_id = wechat_api.update_draft(token, existing_id, 0, article)
            action = 'updated'
        else:
            media_id = wechat_api.add_draft(token, article)
            action = 'created'
        return {'media_id': media_id, 'title': report['title'], 'chars': len(content), 'action': action}

    def publish(self, workspace: Path, meta: Dict, *, appid=None, appsecret=None,
                digest: str = "", cover: str = "", open_comment: bool = True,
                new_draft: bool = False) -> Dict[str, Any]:
        """构建内容 → 上传图片 → 建/改草稿。返回 {media_id: ...}。"""
        from .. import markdown, theme as theme_mod

        ws = Path(workspace).resolve()
        blocks = markdown.parse((ws / "article.md").read_text(encoding="utf-8"))
        th = theme_mod.load_theme(meta.get("theme") or "olive-green")

        missing, external = image_problems(blocks, ws)
        if missing or external:
            problems = []
            if missing:
                problems.append("本地图片不存在：" + "，".join(missing))
            if external:
                problems.append("外链图片无法随草稿上传（会裂图）：" + "，".join(external))
            raise ValueError(
                "；".join(problems)
                + "。请把图片放到 assets/ 并用相对路径引用，或删除对应图片后重试。")

        appid, appsecret = wechat_api.resolve_credentials(appid, appsecret)
        token = wechat_api.get_access_token(appid, appsecret)

        # 上传正文图片（块级 + 行内），替换为 CDN url
        files = {}
        for item in validators.image_sources(blocks):
            src = item.get("src") or ""
            if not src or src.startswith(("data:", "http://", "https://")):
                continue
            local = ws / src
            if local.exists():
                files[src] = local
        image_map = self._upload_images(token, files)

        html = self.format(blocks, th, image_map)

        title, author, digest = draft_fields(blocks, meta, digest)

        # 没传封面时：优先用 assets/cover.png，没有就按默认模板自动生成
        if not cover:
            candidate = ws / "assets" / "cover.png"
            if not candidate.exists():
                try:
                    from .. import cover as cover_mod
                    cover_mod.generate(ws, title, th, out=candidate)
                except Exception as exc:  # noqa: BLE001 - 封面可选，但不能静默失败
                    print(f"[警告] 自动生成封面失败：{exc}", file=sys.stderr)
            if candidate.exists():
                cover = str(candidate)

        thumb_id = ""
        if cover:
            cover_path = Path(cover)
            if not cover_path.is_absolute():
                cover_path = ws / cover
            if cover_path.exists():
                thumb_id = wechat_api.add_thumb_material(token, str(cover_path))

        article = wechat_api.draft_article(title, author, digest, html, thumb_id, open_comment)
        existing_id = meta.get("draft_media_id")
        if existing_id and not new_draft:
            media_id = wechat_api.update_draft(token, existing_id, 0, article)
            action = "updated"
        else:
            media_id = wechat_api.add_draft(token, article)
            action = "created"
        return {"media_id": media_id, "title": title, "chars": len(html), "action": action}


def draft_fields(blocks, meta, digest):
    from .. import markdown

    config = wechat_api.load_config()
    wx = (config.get('platforms') or {}).get('wechat') or {}
    author = meta.get('author') or wx.get('default_author') or config.get('default_author') or '本公众号'
    return markdown.extract_title(blocks, meta.get('title') or '未命名文章'), author, digest or _auto_digest(blocks)


def _auto_digest(blocks: List[Dict[str, Any]]) -> str:
    for b in blocks:
        if b["type"] == "p":
            txt = re.sub(r"\s+", "", "".join(r.get("text", "") for r in b["runs"]))
            return txt[:100]
    return ""
