#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 editorial-blue 封面模板渲染成 PNG（公众号首图 2.35:1）。

用 Playwright 驱动本机 Chrome 打开同目录的 cover.html，按参数拼 URL query，
以 1080x460 视口截图（默认 2x 输出 2160x920），保证线条清晰。

示例：
  python render.py --blue "文章主标题前半" --black "文章主标题后半" \
    --sub "关键词一 · 关键词二 · 关键词三" --art docs --out samples/01.png

--kicker / --badge / --wm 默认隐藏；需要时再显式传入，不传不会出现模板通用文案。
"""
import argparse
import os
import shutil
import sys
from pathlib import Path
from urllib.parse import urlencode

HERE = Path(__file__).resolve().parent
COVER = HERE / "cover.html"
W, H = 1080, 460  # 公众号首图 2.35:1


def _chrome_path():
    """跨平台查找 Chrome/Chromium/Edge；找不到时返回 None，用 Playwright 自带浏览器。"""
    env = os.environ.get("CHROME_PATH") or os.environ.get("GOOGLE_CHROME_PATH")
    candidates = [env] if env else []
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
                 "chrome", "msedge", "microsoft-edge"):
        found = shutil.which(name)
        if found:
            candidates.append(found)
    if sys.platform == "darwin":
        candidates += [
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/Applications/Chromium.app/Contents/MacOS/Chromium",
            "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        ]
    elif os.name == "nt":
        for base in (os.environ.get("PROGRAMFILES", r"C:\Program Files"),
                     os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"),
                     os.environ.get("LOCALAPPDATA", "")):
            if not base:
                continue
            candidates += [
                str(Path(base) / "Google" / "Chrome" / "Application" / "chrome.exe"),
                str(Path(base) / "Microsoft" / "Edge" / "Application" / "msedge.exe"),
                str(Path(base) / "Chromium" / "Application" / "chrome.exe"),
            ]
    else:
        candidates += [
            "/usr/bin/google-chrome",
            "/usr/bin/google-chrome-stable",
            "/usr/bin/chromium",
            "/usr/bin/chromium-browser",
            "/snap/bin/chromium",
        ]
    for path in candidates:
        if path and Path(path).is_file():
            return path
    return None


def build_url(args) -> str:
    q = {}
    if args.brand is not None:
        q["brand"] = args.brand
    if args.blue is not None:
        q["blue"] = args.blue
    if args.black is not None:
        q["black"] = args.black
    if args.sub is not None:
        q["sub"] = args.sub
    if args.kicker is not None:
        q["kicker"] = args.kicker
    if args.badge is not None:
        q["badge"] = args.badge  # "none" 或空串 => 隐藏角标
    if args.art is not None:
        q["art"] = args.art
    if args.wm is not None:
        q["wm"] = args.wm  # 空串 => 隐藏水印
    url = COVER.as_uri()
    if q:
        url += "?" + urlencode(q)
    return url


def render(args) -> Path:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError(
            "未安装可选依赖 playwright。请执行：\n"
            "  pip install -r requirements-optional.txt\n"
            "  python -m playwright install chromium"
        ) from exc

    out = Path(args.out)
    if not out.is_absolute():
        out = HERE / out
    out.parent.mkdir(parents=True, exist_ok=True)

    url = build_url(args)
    launch_kw = {"headless": True}
    chrome = _chrome_path()
    if chrome:
        launch_kw["executable_path"] = chrome
    with sync_playwright() as p:
        browser = p.chromium.launch(**launch_kw)
        page = browser.new_page(
            viewport={"width": W, "height": H},
            device_scale_factor=args.scale,
        )
        page.goto(url, wait_until="networkidle")
        page.wait_for_function("document.fonts.status === 'loaded'")
        page.wait_for_timeout(150)  # 让 fitHeadline 的二次运行落地
        page.screenshot(path=str(out), clip={"x": 0, "y": 0, "width": W, "height": H})
        browser.close()
    return out


def main():
    ap = argparse.ArgumentParser(description="渲染 editorial-blue 封面模板为 PNG")
    ap.add_argument("--brand", default=None, help="品牌名；默认空（不显示品牌名，整块隐藏）")
    ap.add_argument("--blue", default=None, help="第一行蓝色主标题")
    ap.add_argument("--black", default=None, help="第二行黑色主标题")
    ap.add_argument("--sub", default=None, help="副信息（用 · 分隔）")
    ap.add_argument("--kicker", default=None, help="底部英文眉标；默认隐藏")
    ap.add_argument("--badge", default=None, help='右上角标文案；默认隐藏，传 "none" 也隐藏')
    ap.add_argument("--art", default=None, choices=["docs", "portrait", "map"], help="右侧线稿插画")
    ap.add_argument("--wm", default=None, help='右下极淡水印；默认隐藏，传 "" 也隐藏')
    ap.add_argument("--out", default="samples/cover.png", help="输出 PNG 路径（相对本目录）")
    ap.add_argument("--scale", type=float, default=2, help="像素密度，默认 2x")
    args = ap.parse_args()

    try:
        path = render(args)
    except RuntimeError as exc:
        print(f"✗ {exc}", file=sys.stderr)
        return 2
    print(f"✓ 已渲染：{path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
