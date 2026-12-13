# -*- coding: utf-8 -*-
"""把 references/themes/ 的主题导出成站点可直接引用的 JS 文件。

站点是纯静态页面，不能跨目录读取 references/，因此把主题数据整体导出为
site/assets/themes.js，工具页用普通 <script> 引入，file:// 下也能正常打开。
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
THEMES_DIR = ROOT / "references" / "themes"
OUT = ROOT / "site" / "assets" / "themes.js"


def main() -> None:
    index = json.loads((THEMES_DIR / "index.json").read_text(encoding="utf-8"))
    themes = []
    for item in index["themes"]:
        themes.append(json.loads((THEMES_DIR / f"{item['id']}.json").read_text(encoding="utf-8")))

    payload = json.dumps(themes, ensure_ascii=False, separators=(",", ":"))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        "// 由 scripts/export_site_themes.py 从 references/themes/ 生成，请勿手改。\n"
        f"window.XY_THEMES = {payload};\n",
        encoding="utf-8",
    )
    print(f"已写出 {OUT.relative_to(ROOT)}（{len(themes)} 套主题）")


if __name__ == "__main__":
    main()
