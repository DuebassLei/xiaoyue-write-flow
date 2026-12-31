# -*- coding: utf-8 -*-
"""把正文里的本地图片压缩后内联成 data URI。

解决的问题：
    1. 预览页用 file:// 直接打开时，相对路径取不到图；
    2. 「复制排版」粘贴到公众号时，相对路径 / 外链图片会丢。

做法：等比缩到 max_width，统一转 JPEG，再 base64 成 data URI。
JPEG 而非 PNG 是为了控制 HTML 体积（公众号编辑器对 data URI 图片兼容也更好）。
编码结果按「路径 + mtime + 尺寸 + 质量」缓存到 dist/.img-cache，重复构建不重算。
"""
from __future__ import annotations

import base64
import hashlib
import io
import sys
from pathlib import Path
from typing import Any, Dict, List

from PIL import Image

# 公众号正文图推荐宽度 1080px（手机端全宽显示清晰，又不至于文件过大）
DEFAULT_MAX_WIDTH = 1080
DEFAULT_QUALITY = 90
# 单张图目标体积上限：公众号正文图接口上限 10MB，这里控制在 800KB 内以便编辑器快速转存
DEFAULT_MAX_KB = 800
CACHE_DIR_NAME = ".img-cache"


def _is_local(src: str) -> bool:
    return not src.startswith(("http://", "https://", "data:"))


def _encode(path: Path, max_width: int, quality: int) -> str:
    img = Image.open(path)
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        canvas = Image.new("RGB", img.size, (255, 255, 255))
        canvas.paste(img, mask=img.split()[-1])
        img = canvas
    elif img.mode != "RGB":
        img = img.convert("RGB")
    if img.width > max_width:
        height = max(1, round(img.height * max_width / img.width))
        img = img.resize((max_width, height), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=quality, optimize=True, progressive=True)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def _fit_quality(path: Path, max_width: int, quality: int, max_kb: int) -> tuple[str, int, int]:
    """按 max_width 等比缩小后编码；若体积超 max_kb 自动降质量重编码（最低 65）。

    返回 (data_uri, width, height)。
    """
    uri = _encode(path, max_width, quality)
    q = quality
    limit = max(64, max_kb) * 1024
    while _uri_bytes(uri) > limit and q > 65:
        q = max(65, q - 8)
        uri = _encode(path, max_width, q)
    raw = base64.b64decode(uri.split(",", 1)[1])
    with Image.open(io.BytesIO(raw)) as im:
        w, h = im.size
    return uri, w, h


def _uri_bytes(uri: str) -> int:
    return int(len(uri.split(",", 1)[1]) * 3 / 4)


def encode_for_wechat(path: Path, max_width: int = DEFAULT_MAX_WIDTH,
                      quality: int = DEFAULT_QUALITY, max_kb: int = DEFAULT_MAX_KB) -> tuple[str, int, int]:
    """按公众号正文图规格编码单张本地图片，返回 (data_uri, 宽, 高)。"""
    return _fit_quality(Path(path), max_width, quality, max_kb)


def export_wechat_images(workspace: Path, out_dir: Path) -> List[Dict[str, Any]]:
    """把工作区正文用到的本地图片按公众号规格导出成 JPG 到 out_dir（用于手动补传/长按保存）。

    返回 [{file, src, width, height, bytes}]；外链图与 data: 图不导出（直接跳过）。
    """
    from . import markdown
    ws = Path(workspace)
    md_path = ws / "article.md"
    if not md_path.is_file():
        return []
    blocks = markdown.parse(md_path.read_text(encoding="utf-8"))
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    results: List[Dict[str, Any]] = []
    seen: Dict[str, str] = {}
    # 用 validators.image_sources 兼容块级图与行内图，并避免同一张图重复导出
    from . import validators
    for item in validators.image_sources(blocks):
        src = item.get("src") or ""
        if not _is_local(src):
            continue
        src_path = (ws / src).resolve()
        if not src_path.is_file():
            continue
        if src not in seen:
            dst_name = f"wechat-{len(seen) + 1:02d}.jpg"
            dst = out_dir / dst_name
            uri, w, h = encode_for_wechat(src_path)
            dst.write_bytes(base64.b64decode(uri.split(",", 1)[1]))
            seen[src] = f"{dst_name}|{w}|{h}"
        parts = seen[src].split("|")
        results.append({"file": f"{out_dir.name}/{parts[0]}",
                        "name": parts[0], "src": src,
                        "width": int(parts[1]), "height": int(parts[2]),
                        "bytes": (out_dir / parts[0]).stat().st_size})
    return results


def _cached(path: Path, max_width: int, quality: int, cache_dir: Path) -> str:
    st = path.stat()
    key = f"{path.resolve()}|{st.st_mtime_ns}|{max_width}|{quality}"
    digest = hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]
    cache_file = cache_dir / f"{digest}.txt"
    if cache_file.exists():
        try:
            return cache_file.read_text(encoding="utf-8")
        except OSError:
            pass
    uri, _, _ = encode_for_wechat(path, max_width, quality)
    try:
        cache_dir.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(uri, encoding="utf-8")
    except OSError:
        pass
    return uri


def _attach_dimensions(blocks: List[Dict[str, Any]], ws: Path, max_width: int, quality: int) -> List[Dict[str, Any]]:
    """给内联图补上真实像素 width/height，便于公众号编辑器识别图片比例、防止错位。"""

    def dims(src: str):
        if src.startswith("data:"):
            try:
                with Image.open(io.BytesIO(base64.b64decode(src.split(",", 1)[1]))) as im:
                    return im.size
            except Exception:  # noqa: BLE001
                return None
        return None

    def walk(items):
        out = []
        for b in items:
            t = b.get("type")
            if t == "img" and b.get("src", "").startswith("data:"):
                sz = dims(b["src"])
                out.append({**b, "w": sz[0], "h": sz[1]} if sz else b)
            elif t == "callout":
                out.append({**b, "blocks": walk(b.get("blocks") or [])})
            else:
                out.append(b)
        return out

    return walk(blocks)


def inline_images(blocks: List[Dict[str, Any]], workspace: Path,
                  max_width: int = DEFAULT_MAX_WIDTH,
                  quality: int = DEFAULT_QUALITY) -> List[Dict[str, Any]]:
    """返回新 blocks，本地图片 src 替换为 data URI。

    本地图片找不到或读不了时不再静默保留坏路径：改成一句「缺图」提示，
    并把清单打到 stderr，避免构建/预览成功但正文里其实没有图。
    """
    ws = Path(workspace)
    cache_dir = ws / "dist" / CACHE_DIR_NAME
    missing: List[str] = []

    def encode(src: str):
        path = (ws / src).resolve()
        if not path.exists():
            missing.append(src)
            return None
        try:
            return _cached(path, max_width, quality, cache_dir)
        except Exception as exc:  # noqa: BLE001 - 单张图坏了不影响整篇
            missing.append(f"{src}（{exc}）")
            return None

    def runs(items):
        out = []
        for r in items or []:
            if not r.get("image"):
                out.append(r)
                continue
            src = r["image"]
            if not _is_local(src):
                out.append(r)
                continue
            uri = encode(src)
            if uri:
                out.append({**r, "image": uri})
            else:
                out.append({"text": f"（缺图：{r.get('text') or src}）"})
        return out

    def walk(items):
        out = []
        for b in items:
            t = b["type"]
            if t == "img":
                src = b.get("src") or ""
                if not _is_local(src):
                    out.append(b)
                    continue
                uri = encode(src)
                if uri:
                    out.append({**b, "src": uri})
                else:
                    out.append({"type": "p",
                                "runs": [{"text": f"（缺图：{b.get('alt') or src}）"}]})
            elif t == "callout":
                out.append({**b, "blocks": walk(b.get("blocks") or [])})
            elif t in ("ul", "ol"):
                out.append({**b, "items": [runs(it) for it in b.get("items") or []]})
            elif b.get("runs"):
                out.append({**b, "runs": runs(b["runs"])})
            else:
                out.append(b)
        return out

    result = walk(blocks)
    result = _attach_dimensions(result, ws, max_width, quality)
    if missing:
        print("[警告] 以下图片不存在或无法读取，已用文字标注：" + "，".join(missing),
              file=sys.stderr)
    return result
