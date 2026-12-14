#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 editorial-blue 封面模板渲染成 PNG（公众号首图 2.35:1）。

用 Playwright 驱动本机 Chrome 打开同目录的 cover.html，按参数拼 URL query，
以 1080x460 视口截图（默认 2x 输出 2160x920），保证线条清晰。

示例：
  python render.py --blue "300条AI提示词" --black "豆包、DeepSeek都能用" \
    --sub "20类应用场景 · 本篇精选30条" --kicker "AI PROMPT COLLECTION" \
    --badge "建议收藏" --art docs --out samples/01.png
"""
import argparse
import sys
from pathlib import Path
from urllib.parse import urlencode

HERE = Path(__file__).resolve().parent
COVER = HERE / "cover.html"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
W, H = 1080, 460  # 公众号首图 2.35:1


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
    from playwright.sync_api import sync_playwright

    out = Path(args.out)
    if not out.is_absolute():
        out = HERE / out
    out.parent.mkdir(parents=True, exist_ok=True)

    url = build_url(args)
    launch_kw = {"headless": True}
    if Path(CHROME).exists():
        launch_kw["executable_path"] = CHROME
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
    ap.add_argument("--kicker", default=None, help="底部英文眉标")
    ap.add_argument("--badge", default=None, help='右上角标文案；传 "none" 隐藏')
    ap.add_argument("--art", default=None, choices=["docs", "portrait", "map"], help="右侧线稿插画")
    ap.add_argument("--wm", default=None, help='右下极淡水印；传 "" 隐藏')
    ap.add_argument("--out", default="samples/cover.png", help="输出 PNG 路径（相对本目录）")
    ap.add_argument("--scale", type=float, default=2, help="像素密度，默认 2x")
    args = ap.parse_args()

    path = render(args)
    print(f"✓ 已渲染：{path}")


if __name__ == "__main__":
    main()
