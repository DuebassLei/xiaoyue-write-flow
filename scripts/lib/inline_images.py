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

DEFAULT_MAX_WIDTH = 1200
DEFAULT_QUALITY = 85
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
    uri = _encode(path, max_width, quality)
    try:
        cache_dir.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(uri, encoding="utf-8")
    except OSError:
        pass
    return uri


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
    if missing:
        print("[警告] 以下图片不存在或无法读取，已用文字标注：" + "，".join(missing),
              file=sys.stderr)
    return result
