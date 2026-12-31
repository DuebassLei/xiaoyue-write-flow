#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""去 AI 味 · 工作区入口（三层去 AI 味 v2 的脚本层 + 工作区留档）。

规则与统计逻辑来自 skills/lieflat-less-ai-tone/（上游 lieflat-less-ai-tone，CC BY-NC 4.0）。
典型用法（先检测、再等用户回复、改写后复测）：

    python scripts/deai_tone.py --dir <workspace>                 # 第一步：检测并保存改前快照（assets/deai-tone/）
    python scripts/deai_tone.py --dir <workspace> --candidates    # 1.5 步：抽语义层候选（candidates.json）
    python scripts/deai_tone.py --dir <workspace> --candidates --semantic assets/deai-tone/semantic.json
                                                                 # 只抽缺判读的候选，并打印语义层汇总表
    python scripts/deai_tone.py --dir <workspace> --report       # 第四步：复测 article.md + 生成前后对比报告
    python scripts/deai_tone.py --dir <workspace> --report --format html --semantic assets/deai-tone/semantic.json

注意：本脚本只检测、只出报告，不改写 article.md；改写由模型在收到用户回复后按 SKILL.md 白名单规则进行。
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import console as console_mod  # noqa: E402
console_mod.setup()
from lib import deai_tone, workspace  # noqa: E402

_LEVELS = {"A": "A 级（机械改候选）", "B": "B 级（建议改候选）"}


def _resolve_semantic(ws: Path, value: str | None) -> Path | None:
    if not value:
        return None
    if value == "auto":
        p = deai_tone.asset_dir(ws) / "semantic.json"
        return p if p.exists() else None
    p = Path(value)
    if not p.is_absolute():
        p = ws / p
    return p if p.exists() else None


def _absorb_labels(cand: dict, labelled: dict) -> dict:
    """把已判读文件里的 label 合并回候选，供 summary / report 使用。"""
    merged = {k: [dict(c) for c in cand.get(k, [])] for k in ("rename", "cohesion", "colon", "iso3")}
    for key, items in merged.items():
        pool = labelled.get(key) or []
        used = set()
        for item in items:
            for i, old in enumerate(pool):
                if i in used or not old.get("label"):
                    continue
                if old.get("line") != item.get("line"):
                    continue
                if key == "rename" and old.get("para") != item.get("para"):
                    continue
                if key == "cohesion" and (old.get("prev_tail") != item.get("prev_tail")
                                          or old.get("next_head") != item.get("next_head")):
                    continue
                if key == "colon" and (old.get("colon_before") != item.get("colon_before")
                                       or old.get("colon_after") != item.get("colon_after")):
                    continue
                if key == "iso3" and old.get("sents") != item.get("sents"):
                    continue
                item["label"] = old.get("label")
                item["confidence"] = old.get("confidence")
                item["reason"] = old.get("reason")
                used.add(i)
                break
    return {"meta": cand.get("meta", {}), **merged}


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="去 AI 味：检测 / 语义候选 / 复测对比（只读 article.md，不改写）")
    ap.add_argument("--dir", default=None, help="文章工作区目录（默认最新一篇）")
    ap.add_argument("--json", action="store_true", help="机读 JSON 输出（默认文本报告）")
    ap.add_argument("--no-save", action="store_true", help="不写 assets/deai-tone/ 快照（只看结果）")
    ap.add_argument("--max-hits", type=int, default=5, help="每类最多列出的命中条数")
    ap.add_argument("--candidates", action="store_true",
                    help="抽取语义层候选（rename/cohesion/colon/iso3），不跑常规检测")
    ap.add_argument("--semantic", default=None,
                    help="语义判读结果 JSON 路径（相对 workspace 或绝对）；--candidates 时写 'auto' 表示 assets/deai-tone/semantic.json")
    ap.add_argument("--summary", action="store_true",
                    help="只按 --semantic 汇总四个口径指标（不抽候选、不出报告）")
    ap.add_argument("--report", action="store_true",
                    help="复测当前 article.md 并与改前快照生成前后对比报告")
    ap.add_argument("--format", choices=["md", "html"], default="md", help="报告格式（默认 md）")
    ap.add_argument("--out", default=None, help="报告输出路径（默认 assets/deai-tone/report.md|html）")
    args = ap.parse_args(argv)

    try:
        ws = workspace.resolve_workspace(args.dir)
    except FileNotFoundError as e:
        print(f"✗ {e}")
        return 1
    article = ws / "article.md"
    if not article.exists():
        print(f"✗ 缺少文章源文件：{article}\n  请先写作，或运行 python scripts/new_article.py --title \"...\"")
        return 1
    text = article.read_text(encoding="utf-8")
    folder = deai_tone.asset_dir(ws)

    # ---------- ④ 复测 + 对比报告 ----------
    if args.report:
        sem_path = _resolve_semantic(ws, args.semantic or "auto")
        if args.semantic and not sem_path:
            print(f"✗ 找不到语义判读文件：{args.semantic}")
            return 1
        sem = json.loads(sem_path.read_text(encoding="utf-8")) if sem_path else None
        out = None
        if args.out:
            out = Path(args.out)
            if not out.is_absolute():
                out = ws / out
        try:
            path = deai_tone.build_report(ws, fmt=args.format, semantic=sem, out=out)
        except FileNotFoundError as e:
            print(f"✗ {e}")
            return 1
        except ValueError as e:
            print(f"✗ {e}")
            return 1
        before = json.loads((folder / deai_tone.BEFORE_JSON).read_text(encoding="utf-8"))
        after = json.loads((folder / deai_tone.AFTER_JSON).read_text(encoding="utf-8"))
        c0, c1 = deai_tone.level_counts(before), deai_tone.level_counts(after)
        print(f"✓ 复测完成，对比报告 → {path}")
        print(f"  A 级命中 {c0['A']} → {c1['A']}，B 级命中 {c0['B']} → {c1['B']}（脚本原始计数）")
        s0, s1 = before["structure"], after["structure"]
        keys = ("句长CV", "节长CV", "小标题/千字", "两句同构/百段", "三句同构/百段", "mtld粗估")
        print("  结构指标（只报告方向，不追求推到目标值）：" + "；".join(
            f"{k} {s0.get(k)} → {s1.get(k)}" for k in keys))
        print(f"  留档：{folder / deai_tone.AFTER_JSON}")
        print("  · 经复核列为拟改的 A/B/语义/F 命中应完成修改；误报可保留并在报告说明；C 级不追求推高")
        return 0

    # ---------- 语义判读文件（--summary 或 --candidates 合并用） ----------
    sem_path = _resolve_semantic(ws, args.semantic)
    if args.summary:
        if not sem_path:
            print("✗ 需要 --semantic <判读后.json>（候选 JSON 写回 label/confidence/reason 后的文件）")
            return 1
        sem = json.loads(sem_path.read_text(encoding="utf-8"))
        summary = deai_tone.summarize_semantic(sem)
        table = deai_tone.format_summary(summary)
        if args.json:
            print(json.dumps(summary, ensure_ascii=False, indent=1))
        else:
            print(table)
            if not args.no_save:
                (folder / deai_tone.SEMANTIC_JSON).write_text(
                    json.dumps(sem, ensure_ascii=False, indent=1), encoding="utf-8")
                (folder / deai_tone.SUMMARY_MD).write_text(table, encoding="utf-8")
                print(f"✓ 语义层汇总已写出：{folder / deai_tone.SUMMARY_MD}")
        return 0

    # ---------- 1.5 步：语义层候选 ----------
    if args.candidates:
        cand = deai_tone.extract_candidates(text)
        m = cand["meta"]
        if not args.no_save:
            # 合并已有判读：优先用 --semantic 指定的判读文件，其次用上次的 candidates.json
            existing = folder / deai_tone.CANDIDATES_JSON
            label_src = None
            if args.semantic:
                if sem_path:
                    label_src = sem_path
                elif existing.exists():
                    label_src = existing
            if label_src:
                cand = _absorb_labels(cand, json.loads(label_src.read_text(encoding="utf-8")))
            path = deai_tone.save_candidates(ws, cand)
        else:
            path = None
        if args.json:
            print(json.dumps(cand, ensure_ascii=False, indent=1))
        else:
            print(f"语义层候选 {m['n_candidates']} 条"
                  f"（rename {m['n_rename']} / cohesion {m['n_cohesion']}"
                  f" / colon {m['n_colon']} / iso3 {m['n_iso3']}）"
                  + (f"；截断：{m['truncated']}" if m.get("truncated") else ""))
            if path:
                print(f"  候选 → {path}")
            print("  下一步：按 skills/lieflat-less-ai-tone/references/semantic-criteria.md 的封闭判据"
                  "逐条写回 label/confidence/reason，存为 assets/deai-tone/semantic.json；"
                  "本次已存在的判读会合并进来，判定「未判」的候选会保留原样。")
            if sem_path:
                labelled = json.loads(sem_path.read_text(encoding="utf-8"))
                table = deai_tone.format_summary(deai_tone.summarize_semantic(labelled))
                print()
                print(table if not args.json else "")
                if not args.no_save:
                    (folder / deai_tone.SEMANTIC_JSON).write_text(
                        json.dumps(labelled, ensure_ascii=False, indent=1), encoding="utf-8")
                    (folder / deai_tone.SUMMARY_MD).write_text(table, encoding="utf-8")
                    print(f"✓ 语义层汇总 → {folder / deai_tone.SUMMARY_MD}")
        return 0

    # ---------- 第一步：脚本检测（并保存改前快照） ----------
    result = deai_tone.measure(text)
    if deai_tone.too_short(result):
        print("✗ 汉字过少（<500），检测无意义；不足 500 汉字的稿子不做三层去 AI 味")
        return 1
    if not args.no_save:
        deai_tone.save_detect_snapshot(ws, text, result)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=1))
    else:
        print(deai_tone.title(result, args.max_hits))
        print()
        meta = result["meta"]
        a = sum(len(result["hits"].get(n, [])) for lv, n, *_ in deai_tone.detect_module().REGEX_HITS if lv == "A")
        b = sum(len(result["hits"].get(n, [])) for lv, n, *_ in deai_tone.detect_module().REGEX_HITS if lv == "B")
        print(f"小结：{meta['万汉字']} 万汉字 / {meta['段数']} 段 / {meta['小标题数']} 个小标题；"
              f"A 级原始命中 {a} 处，B 级原始命中 {b} 处。")
        if not args.no_save:
            print(f"改前快照 → {folder / deai_tone.BEFORE_JSON}（原文 before.md 一并存档，改写后 --report 做对比）")
        print("下一步：--candidates 抽语义层候选；按 SKILL.md 第二步给用户改前报告，等用户回复后再改写。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
