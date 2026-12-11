#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""风格管理：列出 / 查看 / 校验写作风格包。"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import style as style_mod  # noqa: E402

REQUIRED_KEYS = ["id", "label", "person", "rhythm", "structure", "tone", "texture"]


def _list():
    styles = style_mod.list_styles()
    if not styles:
        print("暂无风格包，请在 references/styles/ 下新增并登记 index.json")
        return
    default_id = style_mod.default_style_id()
    print(f"共 {len(styles)} 套风格（默认：{default_id}）：\n")
    print(f"{'ID':<16}{'名称':<20}{'来源':<10}{'说明'}")
    print("-" * 90)
    for s in styles:
        source = "蒸馏" if s.get("source") == "distilled" else "内置"
        print(f"{s.get('id', ''):<16}{s.get('label', ''):<20}{source:<10}{s.get('description', '')}")


def _show(sid: str):
    st = style_mod.load_style(sid)
    source = "蒸馏" if st.get("source") == "distilled" else "内置"
    print(f"风格：{st.get('id')}  {st.get('label', '')}（{source}）")
    print(f"  {st.get('description', '')}")
    corpus = st.get("corpus")
    if corpus:
        print(f"  语料：{corpus.get('docs')} 篇 / {corpus.get('chars')} 字 / {corpus.get('generated_at')}")
    for section in ("person", "rhythm", "structure", "tone", "texture", "lexicon"):
        data = st.get(section)
        if not data:
            continue
        print(f"  [{section}]")
        for k, v in data.items():
            print(f"    {k}: {v}")


def _validate():
    bad = 0
    for s in style_mod.list_styles():
        missing = [k for k in REQUIRED_KEYS if not s.get(k)]
        status = "✓" if not missing else f"✗ 缺少 {missing}"
        if missing:
            bad += 1
        print(f"  {s.get('id', '?'):<16}{status}")
    print("-" * 40)
    print("全部风格包结构完整" if bad == 0 else f"有 {bad} 个风格包缺少必要字段")
    sys.exit(0 if bad == 0 else 1)


def main():
    ap = argparse.ArgumentParser(description="风格管理")
    ap.add_argument("--list", action="store_true", help="列出所有风格（默认）")
    ap.add_argument("--show", default=None, help="查看某风格的完整约束")
    ap.add_argument("--validate", action="store_true", help="校验风格包必需字段")
    args = ap.parse_args()

    if args.show:
        _show(args.show)
    elif args.validate:
        _validate()
    else:
        _list()


if __name__ == "__main__":
    main()
