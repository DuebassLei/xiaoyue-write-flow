#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""主题管理：列出 / 查看 / 校验排版主题。"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import theme as theme_mod  # noqa: E402

REQUIRED_KEYS = ["page", "title", "h2", "p", "strong", "quote", "img"]


def _list():
    themes = theme_mod.list_themes()
    if not themes:
        print("暂无主题，请在 references/themes/ 下新增并登记 index.json")
        return
    print(f"共 {len(themes)} 套主题：\n")
    print(f"{'ID':<16}{'名称':<20}{'说明'}")
    print("-" * 70)
    for t in themes:
        print(f"{t.get('id', ''):<16}{t.get('label', ''):<20}{t.get('description', '')}")


def _show(tid: str):
    th = theme_mod.load_theme(tid)
    print(f"主题：{th.get('id')}  {th.get('label', '')}")
    for k, v in th.items():
        if isinstance(v, str):
            print(f"  {k}: {v}")


def _validate():
    bad = 0
    for t in theme_mod.list_themes():
        missing = [k for k in REQUIRED_KEYS if not t.get(k)]
        status = "✓" if not missing else f"✗ 缺少 {missing}"
        if missing:
            bad += 1
        print(f"  {t.get('id', '?'):<16}{status}")
    print("-" * 40)
    print("全部主题结构完整" if bad == 0 else f"有 {bad} 个主题缺少必要样式键")
    sys.exit(0 if bad == 0 else 1)


def main():
    ap = argparse.ArgumentParser(description="主题管理")
    ap.add_argument("--list", action="store_true", help="列出所有主题（默认）")
    ap.add_argument("--show", default=None, help="查看某主题完整样式")
    ap.add_argument("--validate", action="store_true", help="校验主题文件必需样式键")
    args = ap.parse_args()

    if args.show:
        _show(args.show)
    elif args.validate:
        _validate()
    else:
        _list()


if __name__ == "__main__":
    main()
