# -*- coding: utf-8 -*-
"""跨平台中文字体解析：给封面、章节配图等 PIL 绘制路径提供可靠的 CJK 字体。

解析顺序：
    1. 环境变量 ``XY_FONT_PATH`` / ``XY_FONT_PATH_BOLD``（显式指定，优先级最高）
    2. 各平台常见字体文件（Windows 雅黑/黑体、macOS 苹方/冬青、Linux Noto/思源/文泉驿）
    3. fontconfig（``fc-match`` / ``fc-list``）按语言匹配中文字体

找不到中文字体时抛 ``FontNotFoundError``，由调用方报错退出——
绝不静默回退 ``ImageFont.load_default()``（那会让中文全部渲染成方块，字号也会失效）。
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from functools import lru_cache
from pathlib import Path
from typing import Iterable, List, Optional


class FontNotFoundError(RuntimeError):
    """没有找到可用的中文字体。"""


_INSTALL_HINT = (
    "未找到可用的中文字体（CJK），配图/封面无法正确渲染中文。\n"
    "请安装任一中文字体后重试：\n"
    "  Linux : sudo apt-get install -y fonts-noto-cjk（Debian/Ubuntu）\n"
    "          或安装 wqy-zenhei / Source Han Sans\n"
    "  macOS : 系统自带 PingFang；如缺失请安装「思源黑体」\n"
    "  Windows: 安装微软雅黑（msyh）或黑体（simhei）\n"
    "也可用环境变量 XY_FONT_PATH 指定字体文件。"
)

# 常规字体（正文/副标题）
_REGULAR = [
    # Windows
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\msyh.ttf",
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\simsun.ttc",
    r"C:\Windows\Fonts\Deng.ttf",
    # macOS
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "/System/Library/Fonts/STHeiti Light.ttc",
    "/Library/Fonts/Arial Unicode.ttf",
    # Linux（Debian/Ubuntu/Fedora/Arch 常见路径）
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/google-noto-cjk/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/opentype/source-han-sans/SourceHanSansSC-Regular.otf",
    "/usr/share/fonts/adobe-source-han-sans/SourceHanSansSC-Regular.otf",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
    "/usr/share/fonts/wqy-zenhei/wqy-zenhei.ttc",
    "/usr/share/fonts/truetype/arphic/uming.ttc",
]

# 粗体（标题）
_BOLD = [
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\msyhbd.ttf",
    r"C:\Windows\Fonts\simhei.ttf",
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/google-noto-cjk/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/opentype/source-han-sans/SourceHanSansSC-Bold.otf",
    "/usr/share/fonts/adobe-source-han-sans/SourceHanSansSC-Bold.otf",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
]

# 衬线/手写感（章节插画的标题）
_SERIF = [
    r"C:\Windows\Fonts\STXINGKA.TTF",
    r"C:\Windows\Fonts\simkai.ttf",
    r"C:\Windows\Fonts\simsun.ttc",
    "/System/Library/Fonts/Supplemental/Songti.ttc",
    "/System/Library/Fonts/STHeiti Light.ttc",
    "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSerifCJK-Regular.ttc",
    "/usr/share/fonts/noto-cjk/NotoSerifCJK-Regular.ttc",
    "/usr/share/fonts/google-noto-cjk/NotoSerifCJK-Regular.ttc",
    "/usr/share/fonts/opentype/source-han-serif/SourceHanSerifSC-Regular.otf",
    "/usr/share/fonts/adobe-source-han-serif/SourceHanSerifSC-Regular.otf",
    "/usr/share/fonts/truetype/arphic/uming.ttc",
]

# fontconfig 家族名（fc-match 用）
_FC_FAMILIES = [
    "Noto Sans CJK SC",
    "Noto Sans CJK",
    "Source Han Sans SC",
    "Noto Serif CJK SC",
    "WenQuanYi Zen Hei",
    "WenQuanYi Micro Hei",
    "PingFang SC",
    "Hiragino Sans GB",
    "Microsoft YaHei",
    "SimHei",
]


def _dedupe(paths: Iterable[str]) -> List[str]:
    seen, out = set(), []
    for p in paths:
        if p and p not in seen:
            seen.add(p)
            out.append(p)
    return out


# fontconfig 在没装中文字体时可能回退到 DejaVu 等无 CJK 字形的字体，
# 只接受文件名看起来是 CJK 字体的结果，避免又把中文画成方块。
_CJK_HINTS = (
    "notosanscjk", "notoserifcjk", "noto sans cjk", "noto serif cjk",
    "sourcehan", "source han", "wqy", "wenquanyi", "msyh", "simhei", "simsun",
    "pingfang", "hiragino", "arial unicode", "uming", "ukai", "droidsansfallback",
    "songti", "heiti", "fangsong", "kaiti", "strokesans",
)


def _looks_cjk(path: str) -> bool:
    name = Path(path).name.lower().replace("_", "").replace("-", "").replace(" ", "")
    return any(h.replace(" ", "") in name for h in _CJK_HINTS)


def _env_paths() -> List[str]:
    return [os.environ.get("XY_FONT_PATH", ""), os.environ.get("XY_FONT_PATH_BOLD", "")]


def _fontconfig_paths() -> List[str]:
    """用 fontconfig 按中文语言匹配字体；没有 fc-* 命令时返回空列表。"""
    out: List[str] = []
    fc_match = shutil.which("fc-match")
    if fc_match:
        for family in _FC_FAMILIES + ["sans-serif", "serif"]:
            try:
                res = subprocess.run(
                    [fc_match, "-f", "%{file}\n", f"{family}:lang=zh"],
                    capture_output=True, text=True, timeout=5,
                )
            except (OSError, subprocess.SubprocessError):
                continue
            for line in (res.stdout or "").splitlines():
                p = line.strip()
                if p and Path(p).exists() and _looks_cjk(p):
                    out.append(p)
    fc_list = shutil.which("fc-list")
    if fc_list:
        try:
            res = subprocess.run(
                [fc_list, ":lang=zh", "-f", "%{file}\n"],
                capture_output=True, text=True, timeout=5,
            )
        except (OSError, subprocess.SubprocessError):
            res = None
        if res:
            for line in (res.stdout or "").splitlines():
                p = line.strip()
                if p and Path(p).exists() and _looks_cjk(p):
                    out.append(p)
    return out


def _candidates(bold: bool, serif: bool, decorative: bool) -> List[str]:
    if decorative:
        paths = _SERIF + (_BOLD if bold else _REGULAR)
    elif serif:
        paths = _SERIF + _REGULAR
    elif bold:
        paths = _BOLD + _REGULAR
    else:
        paths = _REGULAR + _BOLD
    return _dedupe(_env_paths() + paths + _fontconfig_paths())


@lru_cache(maxsize=8)
def find_cjk_font(bold: bool = False, serif: bool = False,
                  decorative: bool = False) -> Path:
    """返回一个存在且可加载的中文字体路径；找不到时抛 FontNotFoundError。"""
    from PIL import ImageFont

    for raw in _candidates(bold=bold, serif=serif, decorative=decorative):
        path = Path(raw)
        if not path.is_file():
            continue
        try:
            ImageFont.truetype(str(path), 24)
        except OSError:
            continue
        return path
    raise FontNotFoundError(_INSTALL_HINT)


def load_font(size: int, bold: bool = False, serif: bool = False,
              decorative: bool = False):
    """加载指定字号的中文字体；字号一定生效，不会退化成位图默认字体。"""
    from PIL import ImageFont

    path = find_cjk_font(bold=bold, serif=serif, decorative=decorative)
    try:
        return ImageFont.truetype(str(path), size)
    except OSError as exc:  # 极少数损坏字体
        raise FontNotFoundError(f"中文字体无法加载：{path}（{exc}）\n{_INSTALL_HINT}") from exc


def has_cjk_font() -> bool:
    try:
        find_cjk_font()
    except FontNotFoundError:
        return False
    return True


def describe() -> Optional[str]:
    """诊断用：返回当前命中的中文字体路径。"""
    try:
        return str(find_cjk_font())
    except FontNotFoundError:
        return None


if __name__ == "__main__":  # pragma: no cover - 手动诊断入口
    path = describe()
    print(path or "未找到中文字体")
    sys.exit(0 if path else 1)
