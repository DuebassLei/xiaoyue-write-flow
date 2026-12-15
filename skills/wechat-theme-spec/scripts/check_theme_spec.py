#!/usr/bin/env python3
"""微信排版主题开发规范校验（wechat-theme-spec）。

对 references/themes/*.json 里的 CSS 声明字符串做静态体检：把《微信公众平台编辑器
插件开发规范》里能落到「主题 JSON」层面的规则抽出来，作为新增排版主题的门禁。

用法：
    python skills/wechat-theme-spec/scripts/check_theme_spec.py
    python skills/wechat-theme-spec/scripts/check_theme_spec.py --theme handbook
    python skills/wechat-theme-spec/scripts/check_theme_spec.py --json
    python skills/wechat-theme-spec/scripts/check_theme_spec.py --verbose

退出码：0 全部通过（无 error）｜1 存在 error ｜2 参数/读取错误。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
THEMES_DIR = ROOT / "references" / "themes"

META_KEYS = {"id", "label", "description", "swatch"}
# 纯装饰、无文字的字段：官方 4.1.3 允许纯背景（无文字）用渐变，不拦
GRADIENT_ALLOWED = {"hr", "img"}

# rule_id -> (level, 依据, 一句话说明)
RULE_SPEC = {
    "unregistered-theme": (
        "error",
        "主题登记规范",
        "主题文件未在 index.json 登记；不会被加载，也无法进入主题清单",
    ),
    "no-important": (
        "error",
        "插件开发规范 4.5.2",
        "主题里出现 !important；官方要求不要使用 !important",
    ),
    "no-text-bg-gradient": (
        "error",
        "插件开发规范 4.1.2 / darkmode-no-gradient",
        "文字背景使用了渐变；文字背景尽量不要使用渐变（暗色模式会按纯色 mix 处理）",
    ),
    "line-height-overlap": (
        "error",
        "插件开发规范 1.3 line-height",
        "line-height 小于 font-size，多行文字会重叠",
    ),
    "height-zero": (
        "error",
        "插件开发规范 1.5.1 height:0",
        "height 为 0，移动端内容可能不可见",
    ),
    "opacity-zero": (
        "error",
        "插件开发规范 1.1 opacity",
        "opacity 为 0（完全透明），发布后无法在后台替换",
    ),
    "text-align-start-end": (
        "error",
        "插件开发规范 1.6 text-align",
        "text-align 用了 start/end，不同终端解析不一致",
    ),
    "font-family": (
        "warn",
        "插件开发规范 3 字体使用规范",
        "设置了自定义 font-family，移动端可能未预装",
    ),
    "fixed-width": (
        "warn",
        "插件开发规范 1.4 width",
        "固定 px 宽度，可能在不同屏幕下居中不一致 / 溢出",
    ),
    "display-flex-grid": (
        "warn",
        "腾讯云踩坑实录 坑6",
        "display:flex/grid 可能被微信编辑器过滤，布局会退化",
    ),
    "rgba-color": (
        "warn",
        "腾讯云踩坑实录 坑5",
        "颜色值用了 rgba() 半透明，微信可能过滤成不透明",
    ),
    "background-image": (
        "warn",
        "插件开发规范 4.3.3 / 4.4",
        "用了 background-image，暗色模式需要补色 / 不能是 SVG 背景图",
    ),
    "position-transform": (
        "warn",
        "插件开发规范 4.2.2",
        "用了 position:absolute 或 transform，可能破坏结构顺序 / 深色模式显示",
    ),
    "page-bg": (
        "warn",
        "腾讯云踩坑实录 坑2",
        "page 是最外层容器，微信可能剥掉它的 background-color，需要双层 section 兜底",
    ),
    "p-bg": (
        "warn",
        "腾讯云踩坑实录 坑3",
        "p 标签上的 background 可能被微信剥掉",
    ),
}

# ---------------------------------------------------------------- helpers


def _walk_css(node, prefix=""):
    """递归取出主题 JSON 里的 CSS 声明字符串（跳过 id/label/description/swatch）。"""
    if isinstance(node, dict):
        for key, val in node.items():
            if prefix == "" and key in META_KEYS:
                continue
            nxt = f"{prefix}.{key}" if prefix else key
            yield from _walk_css(val, nxt)
    elif isinstance(node, str):
        # 只有 CSS 声明串才看：必须同时有 ':' 和 ';'
        if ":" in node and ";" in node:
            yield prefix, node


def _decl(css, prop):
    """取某条声明的值（同一声明串里同名属性取第一个）。"""
    m = re.search(r"(?:^|;)\s*" + re.escape(prop) + r"\s*:\s*([^;]+)", css, re.I)
    return m.group(1).strip() if m else None


def _px(v):
    m = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*px", v or "", re.I)
    return float(m.group(1)) if m else None


def _num(v):
    m = re.search(r"([0-9]+(?:\.[0-9]+)?)", v or "")
    return float(m.group(1)) if m else None


# ---------------------------------------------------------------- rules


def scan_theme(theme):
    """返回该主题的 issue 列表：{rule, level, path, message, ref}。"""
    issues = []

    def add(rule, path, detail=""):
        level, ref, message = RULE_SPEC[rule]
        issues.append(
            {
                "rule": rule,
                "level": level,
                "path": path,
                "message": message + (f"（{detail}）" if detail else ""),
                "ref": ref,
            }
        )

    for path, css in _walk_css(theme):
        low = css.lower()

        if "!important" in low:
            add("no-important", path)

        if path not in GRADIENT_ALLOWED and re.search(
            r"(?:-webkit-)?(?:linear|radial|conic)-gradient\s*\(", low
        ):
            add("no-text-bg-gradient", path)

        fs = _px(_decl(css, "font-size"))
        lh = _decl(css, "line-height")
        if fs is not None and lh:
            lv = _num(lh)
            if lv is not None:
                if re.search(r"px", lh, re.I):
                    if lv < fs:
                        add("line-height-overlap", path, f"line-height:{lh} < font-size:{fs:g}px")
                elif "%" in lh:
                    if lv < 100:
                        add("line-height-overlap", path, f"line-height:{lh} < 100%")
                elif lv < 1:
                    add("line-height-overlap", path, f"line-height:{lh} < 1")

        if re.search(r"(?:^|;)\s*height\s*:\s*0(?:px)?\s*(?:;|$)", low):
            add("height-zero", path)

        if re.search(r"(?:^|;)\s*opacity\s*:\s*0(?:\.0+)?\s*(?:;|$)", low):
            add("opacity-zero", path)

        if re.search(r"(?:^|;)\s*text-align\s*:\s*(?:start|end)\b", low):
            add("text-align-start-end", path)

        if "font-family" in low:
            add("font-family", path)

        if re.search(r"(?<![-a-z])width\s*:\s*[0-9]+(?:\.[0-9]+)?\s*px", low):
            add("fixed-width", path)

        if re.search(r"display\s*:\s*(?:inline-)?(?:flex|grid)\b", low):
            add("display-flex-grid", path)

        # 只看颜色类属性里的 rgba()，box-shadow 里的 rgba 不算
        if re.search(r"(?:^|;)\s*(?:color|background(?:-color)?)\s*:[^;]*rgba?\s*\(", low):
            add("rgba-color", path)

        if re.search(r"background-image\s*:", low):
            add("background-image", path)

        if re.search(r"position\s*:\s*absolute", low) or "transform" in low:
            add("position-transform", path)

        if path == "page" and re.search(r"(?:^|;)\s*background(?:-color)?\s*:", low):
            add("page-bg", path)

        if path == "p" and re.search(r"(?:^|;)\s*background(?:-color)?\s*:", low):
            add("p-bg", path)

    # 同名 rule + 同一 path 去重（例如 rgba-color 和 background-color 命中同条）
    seen, dedup = set(), []
    for it in issues:
        key = (it["rule"], it["path"])
        if key in seen:
            continue
        seen.add(key)
        dedup.append(it)
    return dedup


# ---------------------------------------------------------------- loading


def load_index(themes_dir: Path):
    idx = json.loads((themes_dir / "index.json").read_text(encoding="utf-8"))
    return idx.get("themes", [])


def check_theme_file(path: Path):
    theme = json.loads(path.read_text(encoding="utf-8"))
    return scan_theme(theme)


def main(argv=None):
    # Windows 控制台默认 cp1252，直接打印中文会 UnicodeEncodeError
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except (AttributeError, ValueError):
                pass

    parser = argparse.ArgumentParser(description="微信排版主题开发规范校验")
    parser.add_argument("--theme", action="append", help="只校验指定主题 id（可多次给）")
    parser.add_argument("--themes-dir", default=str(THEMES_DIR), help="主题目录（默认 references/themes）")
    parser.add_argument("--json", action="store_true", help="输出 JSON（给程序消费）")
    parser.add_argument("--verbose", action="store_true", help="展开每一条 warn 明细")
    args = parser.parse_args(argv)

    themes_dir = Path(args.themes_dir)
    entries = load_index(themes_dir)
    ids = [e["id"] for e in entries]
    registered = set(ids)
    # 磁盘上有、index.json 没登记的主题也要校验并报 error，防止绕过门禁
    disk_ids = sorted(
        p.stem for p in themes_dir.glob("*.json") if p.stem != "index"
    )
    unregistered = [tid for tid in disk_ids if tid not in registered]
    all_ids = ids + unregistered

    if args.theme:
        missing = [t for t in args.theme if t not in all_ids]
        if missing:
            print(f"未知主题: {', '.join(missing)}（可用: {', '.join(all_ids)}）", file=sys.stderr)
            return 2
        ids = [i for i in all_ids if i in set(args.theme)]
    else:
        ids = all_ids

    results = []
    for tid in ids:
        f = themes_dir / f"{tid}.json"
        if not f.exists():
            print(f"主题文件不存在: {f}", file=sys.stderr)
            return 2
        issues = check_theme_file(f)
        if tid not in registered:
            level, ref, message = RULE_SPEC["unregistered-theme"]
            issues.insert(0, {
                "rule": "unregistered-theme", "level": level, "path": "index.json",
                "message": message, "ref": ref,
            })
        errors = [i for i in issues if i["level"] == "error"]
        warnings = [i for i in issues if i["level"] == "warn"]
        results.append({"id": tid, "ok": not errors, "errors": errors, "warnings": warnings})

    total_err = sum(len(r["errors"]) for r in results)
    total_warn = sum(len(r["warnings"]) for r in results)
    passed = sum(1 for r in results if r["ok"])

    if args.json:
        print(
            json.dumps(
                {
                    "ok": total_err == 0,
                    "summary": {
                        "themes": len(results),
                        "passed": passed,
                        "errors": total_err,
                        "warnings": total_warn,
                    },
                    "themes": results,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0 if total_err == 0 else 1

    print("微信排版主题开发规范校验")
    print(f"主题 {len(results)} 套 · 通过 {passed} · error {total_err} · warn {total_warn}\n")
    for r in results:
        mark = "PASS" if r["ok"] else "FAIL"
        print(f"[{mark}] {r['id']}  errors={len(r['errors'])} warnings={len(r['warnings'])}")
        for it in r["errors"]:
            print(f"  ERROR {it['rule']:<22} @ {it['path']}  {it['message']}  [{it['ref']}]")
        # warn 默认按规则聚合，--verbose 才逐条展开
        if r["warnings"]:
            if args.verbose:
                for it in r["warnings"]:
                    print(f"  WARN  {it['rule']:<22} @ {it['path']}  {it['message']}  [{it['ref']}]")
            else:
                agg = {}
                for it in r["warnings"]:
                    agg[it["rule"]] = agg.get(it["rule"], 0) + 1
                print("  WARN  " + ", ".join(f"{k}×{v}" for k, v in sorted(agg.items())))
        print()

    if total_err == 0:
        print("结论：全部通过（无 error）。warn 为社区经验提醒，不阻断。")
        return 0
    print("结论：存在阻断项（error），请按提示修改后重跑。")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
