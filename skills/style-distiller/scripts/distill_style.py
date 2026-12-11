#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从语料蒸馏一套写作风格：机读 style.json + 基线报告 + 样本库 + DNA。

用法：
    python skills/style-distiller/scripts/distill_style.py --corpus corpus/xxx --id my-voice --name "作者名"

产物（默认写入 <repo>/styles/<id>/）：
    style.json            机读风格包（主流程 new_article --style / validate 直接可用）
    baseline-report.md    量化基线报告
    samples.md            原文样本库（7 桶）
    DNA.md                一页纸入口 + AI 味防火墙

脚本负责"可量化 + 可取材"的部分；招牌句型、结构原型、选题认知等
按 DNA.md 末尾的「待补清单」由人或模型读完语料后补齐。
"""
import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import distill_metrics as dm  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
DISTILLED_DIR = ROOT / "styles"


def _p(vals, q):
    if not vals:
        return 0
    xs = sorted(vals)
    idx = int(round((len(xs) - 1) * q))
    return xs[max(0, min(len(xs) - 1, idx))]


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


def derive_pack(s, style_id, label):
    k = s["total_chars"] / 1000.0 or 1
    docs = max(s["n_docs"], 1)
    sents = s["sent_lens"]
    cv = dm.sentence_cv(s)

    # 人称 / 称呼
    hits = s["person_hits"]
    wo_density = hits.get("我", 0) / k
    perspective = "first" if wo_density >= 2 else "neutral"
    reader = max(["你", "大家", "你们"], key=lambda w: hits.get(w, 0))
    if hits.get(reader, 0) == 0:
        reader = "你"
    forbidden_self = [w for w in ["笔者", "本人", "本文作者"] if hits.get(w, 0) == 0]

    # 句式节奏
    p75_sent = _p(sents, 0.75) or 30
    max_sentence = _clamp(int(round(p75_sent)), 24, 70)
    p75_para = _p(s["para_lens"], 0.75) or 80
    max_para = _clamp(int(round(p75_para)), 40, 160)
    short15 = sum(1 for x in sents if x <= 15)
    short_ratio = short15 / len(sents) if sents else 0
    min_short = _clamp(round(short_ratio * 0.85, 2), 0.1, 0.7)

    # 结构
    hcounts = [c for c in s["doc_heading_counts"] if c is not None]
    if hcounts and max(hcounts) > 0:
        h2_min = _clamp(min(hcounts), 0, 6)
        h2_max = _clamp(max(hcounts), h2_min, 8)
    else:
        h2_min = h2_max = 0
    opening_max = _clamp(int(round(_p(s["doc_open_lens"], 0.75) or 120)), 60, 320)
    cta_ratio = sum(s["doc_closing_cta"]) / docs
    require_cta = cta_ratio >= 0.4

    # 语气
    max_emoji = _clamp(int(round(_p(s["doc_emoji_counts"], 0.9))), 0, 12)
    max_excl = _clamp(int(round(_p(s["doc_excl_counts"], 0.9))), 0, 20)
    max_dashes = _clamp(int(round(_p(s["doc_dash_counts"], 0.9))), 0, 20)

    # 词表：作者从不用 → 下游也禁用
    avoid = [w for w in dm.HIGH_RISK if s["risk_hits"].get(w, 0) == 0]

    # 人味基线
    digits_density = s["digits"] / k
    risk_density = s["risk_total"] / k
    texture = {
        "min_sentence_cv": _clamp(round(cv * 0.8, 2), 0.2, 0.9),
        "digits_per_1000_min": _clamp(round(digits_density * 0.6, 1), 1, 30),
        "max_risk_per_1000": round(max(risk_density * 1.5, 0.5), 2),
    }

    desc = (f"蒸馏自 {s['n_docs']} 篇语料：句长 CV {cv:.2f}、"
            f"短句(≤15字) {short_ratio:.0%}、高危词 {risk_density:.2f}/千字")
    return {
        "id": style_id,
        "label": label or style_id,
        "description": desc,
        "source": "distilled",
        "corpus": {
            "docs": s["n_docs"],
            "chars": s["total_chars"],
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        },
        "person": {
            "perspective": perspective,
            "reader": reader,
            "forbidden_self": forbidden_self,
        },
        "rhythm": {
            "max_sentence_chars": max_sentence,
            "max_para_chars": max_para,
            "short_sentence_chars": 15,
            "min_short_ratio": min_short,
        },
        "structure": {
            "h2_min": h2_min,
            "h2_max": h2_max,
            "opening_max_chars": opening_max,
            "require_closing_cta": require_cta,
        },
        "tone": {"max_emoji": max_emoji, "max_exclamation": max_excl, "max_dashes": max_dashes},
        "texture": texture,
        "lexicon": {"avoid": avoid},
    }


def apply_overrides(pack, overrides):
    """按 --set key=value 覆盖自动推导值（支持嵌套，如 structure.h2_min=3）。"""
    for item in overrides:
        if "=" not in item:
            raise SystemExit(f"--set 格式应为 key=value：{item}")
        key, raw = item.split("=", 1)
        cur = pack
        parts = key.strip().split(".")
        for p in parts[:-1]:
            cur = cur.setdefault(p, {})
        try:
            val = json.loads(raw)
        except ValueError:
            val = raw.strip()
        cur[parts[-1]] = val
    return pack


def render_samples(s):
    def bucket(title, items, hint):
        out = [f"## {title}", f"> {hint}", ""]
        if items:
            out += [f"- {it}" for it in items]
        else:
            out.append("- （未自动检出，需人工从语料补）")
        out.append("")
        return out

    L = ["# 原文样本库（按功能分桶）", "",
         "> 学的是语感和手法，不是内容：句子可仿结构，不可照搬。",
         "> 欢迎按桶补充，宁多勿少；样本越厚，下游越不容易滑回 AI 腔。", ""]
    L += bucket("C1 开头 / 钩子", s["openings"][:8], "看作者起手式：场景、数字、反问还是结论前置")
    L += bucket("C2 过渡（反 signpost）", s["transition_samples"][:8], "作者不用「然而/因此」时，靠什么接下去")
    L += bucket("C3 举证 / 落地", s["evidence_samples"][:8], "从观点滑到具体案例、数字、场景的方式")
    L += bucket("C4 表态 / 吐槽", s["attitude_samples"][:8], "带脾气的原句，语气颗粒最集中")
    L += bucket("C5 金句候选（需人工筛选）", s["quote_candidates"][:12], "自动挑的短判断句，人工留下真正有辨识度的")
    L += bucket("C6 结尾", s["closings"][:8], "作者怎么收：行动、提问、复盘还是戛然而止")
    L += bucket("C7 节奏突变", s["rhythm_pairs"][:8], "长句砸下来紧跟极短句的位置")
    return "\n".join(L)


def render_dna(pack, s):
    p = pack
    k = s["total_chars"] / 1000.0 or 1
    sents = s["sent_lens"]
    cv = dm.sentence_cv(s)
    short15 = sum(1 for x in sents if x <= 15)
    short8 = sum(1 for x in sents if x <= 8)
    short_ratio = short15 / len(sents) if sents else 0
    particle_rate = s["end_particle_sents"] / s["total_sents"] if s["total_sents"] else 0
    risk_density = s["risk_total"] / k
    digits_density = s["digits"] / k
    if particle_rate < 0.005:
        particle_instr = "作者几乎不用语气词收尾，保持克制（别硬加）"
    else:
        particle_instr = f"每 {max(1, round(1 / particle_rate))} 句允许 1 句用 啊/吧/呗/嘛 收尾"
    risk_budget = max(1, round(risk_density * 3))
    short8_per_3000 = max(3, round(short8 / max(len(sents), 1) * 30))
    limited = [(w, c) for w, c in s["risk_hits"].most_common(12)]

    L = []
    L.append(f"# WRITING-DNA｜{p['label']}")
    L.append("")
    L.append("> 一页纸入口。让没读过原文的人，只看这份档案也能写出「同一个号的新一篇」。")
    L.append(f"> 语料：{s['n_docs']} 篇 / {s['total_chars']} 字；生成时间：{p['corpus']['generated_at']}")
    L.append("> 机读约束在 `style.json`，本文是给人看的说明与样本导航。")
    L.append("")
    L.append("## 一、语言指纹（自动量化）")
    L.append(f"- 人称：{'第一人称' if p['person']['perspective'] == 'first' else '中性视角'}；读者称呼：「{p['person']['reader']}」")
    L.append(f"- 句长：平均 {sum(sents) / len(sents):.1f} 字，CV {cv:.2f}；短句(≤15字) {short_ratio:.0%}，"
             f"极短句(≤8字) {short8 / max(len(sents), 1):.0%}")
    L.append(f"- 段落：平均 {sum(s['para_lens']) / max(len(s['para_lens']), 1):.1f} 字，"
             f"安全上限 {p['rhythm']['max_para_chars']} 字")
    L.append(f"- 语气：语气词收尾率 {particle_rate:.1%}；emoji 每篇上限 {p['tone']['max_emoji']} 个")
    L.append(f"- 具体度：数字 {(digits_density):.1f}/千字；名词化 {(s['nominalize'] / k):.2f}/千字；"
             f"排比三连 {(s['sanlian'] / k):.2f}/千字")
    L.append(f"- 排版：每千字加粗约 {((s['md_bold'] + s['html_bold']) / k):.1f} 次；"
             f"小节 {p['structure']['h2_min']}~{p['structure']['h2_max']} 个；"
             f"图片每篇约 {s['images'] / max(s['n_docs'], 1):.1f} 张")
    L.append("")
    L.append("## 二、人味基线 → 硬指令")
    L.append("| 基线 | 作者值 | 下游硬指令 |")
    L.append("| - | - | - |")
    L.append(f"| 句长变异系数 CV | {cv:.2f} | 别让句子一样长；CV 低于 {p['texture']['min_sentence_cv']} 就是被熨平了 |")
    L.append(f"| 极短句(≤8字)占比 | {short8 / max(len(sents), 1):.0%} | 每 3–4 句里必须有 1 句 ≤8 字；3000 字全文 ≥{short8_per_3000} 句 |")
    L.append(f"| 语气词收尾率 | {particle_rate:.1%} | {particle_instr} |")
    L.append(f"| 高危词密度 | {risk_density:.2f}/千字 | 3000 字全文高危词 ≤{risk_budget} 个；红线词 0 个 |")
    L.append(f"| 名词化密度 | {(s['nominalize'] / k):.2f}/千字 | 见到「进行了/使得/的存在」改成动词直说 |")
    L.append(f"| 具体度（数字） | {digits_density:.1f}/千字 | 每千字至少 {p['texture']['digits_per_1000_min']} 个真数字/专名，禁用“很多/一些/某种” |")
    L.append(f"| 段落长度 | 均值 {sum(s['para_lens']) / max(len(s['para_lens']), 1):.1f} 字 | 每段 ≤{p['rhythm']['max_para_chars']} 字；该短处敢一句一段 |")
    L.append("")
    L.append("## 三、AI 味防火墙")
    L.append("### A1 红线禁用（作者基线为 0）")
    L.append("- " + ("、".join(p["lexicon"]["avoid"]) if p["lexicon"]["avoid"] else "（作者无明显零频高危词）"))
    L.append("")
    L.append("### A2 限流（作者偶尔用，照他的自然频次，别放大）")
    if limited:
        L.append("- " + "；".join(f"「{w}」×{c}" for w, c in limited))
    else:
        L.append("- （未检出，可视为不用）")
    L.append("")
    L.append("### A3 禁用句法")
    L.append("- ❌ 每段「总起→展开→小结」的闭环；作者敢不敢不收尾，照作者来")
    L.append("- ❌ 结尾空洞升华（未来已来 / 值得深思 / 让我们一起…）")
    L.append("- ❌ 名词化翻译腔（进行了/使得/得以/的存在/被…）")
    L.append("")
    L.append("### B、反 AI 招式库（原文样本，见 `samples.md`）")
    L.append("- C1 过渡：作者不用 signpost，靠语义顺承 / 短句并置 / 反问推进")
    L.append("- C2 举证：观点→证据的滑法（案例、数字、场景、直接引语）")
    L.append("- C3 动词前置：把「进行了优化」说成「改了」")
    L.append("- C4 语气：在哪注入脾气、常用哪些语气词与吐槽词")
    L.append("")
    L.append("## 四、结构原型（待补）")
    L.append("> 按 `skills/style-distiller/references/beat-sheet-spec.md` 给代表文章切节拍，")
    L.append("> 归纳 3–5 个结构原型 + 选题→结构决策树，写回本节并同步到 `style.json` 的 `structure`。")
    L.append("")
    L.append("- 原型 A：__（适用：__；节拍序列：__）")
    L.append("- 原型 B：__（适用：__；节拍序列：__）")
    L.append("")
    L.append("## 五、排版 DNA（自动项已填，细节待补）")
    L.append(f"- 首屏：开篇平均 {sum(s['doc_open_lens']) / max(len(s['doc_open_lens']), 1):.0f} 字，"
             f"风格上限 {p['structure']['opening_max_chars']} 字")
    L.append(f"- 加粗：每千字约 {((s['md_bold'] + s['html_bold']) / k):.1f} 次；"
             f"金句块 {s['quotes']} 处；图片每篇约 {s['images'] / max(s['n_docs'], 1):.1f} 张")
    L.append("- 待补：加粗的是关键词还是整句、分节方式、金句卡频率、图文分工、开头结尾固定动作")
    L.append("")
    L.append("## 六、内容禁区（待补，供下游去重）")
    L.append("- 话题清单 / 招牌案例 / 专有数据 / 标志性金句 / 鲜明立场：需人工从语料归档")
    L.append("")
    L.append("## 七、写完自检清单")
    L.append("- [ ] A1 红线词命中 0？")
    L.append("- [ ] 每 3–4 句有一句极短句砸下来？")
    L.append("- [ ] 有真名字、真数字、真场景，而不是“很多/一些”？")
    L.append("- [ ] 结尾是作者的收法，不是空洞升华？")
    L.append("- [ ] 没有名词化翻译腔、排比三连没泛滥？")
    L.append("- [ ] 通读像“人随口说的”，不是报告体？")
    L.append("")
    L.append("## 八、怎么用这套风格")
    L.append("```bash")
    L.append(f'python scripts/new_article.py --title "新文章" --style {p["id"]}')
    L.append("python scripts/validate.py")
    L.append("```")
    L.append("")
    L.append("## 九、待补清单")
    L.append("- [ ] 招牌句型 / 口头禅 5–10 条（含每篇自然上限）")
    L.append("- [ ] 修辞习惯与触发场景（类比 / 设问 / 讲故事 / 数据轰炸）")
    L.append("- [ ] 结构原型 3–5 个 + 选题→结构决策树")
    L.append("- [ ] 排版细节（加粗策略 / 分节 / 金句卡 / 图文分工 / 开头结尾套路）")
    L.append("- [ ] 内容禁区（话题 / 案例 / 数据 / 金句 / 立场）")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(description="从语料蒸馏写作风格")
    ap.add_argument("--corpus", required=True, help="语料目录（.md/.txt/.html）")
    ap.add_argument("--id", default=None, help="风格 id（默认取语料目录名）")
    ap.add_argument("--name", default=None, help="风格显示名（作者名）")
    ap.add_argument("--out", default=None, help="产物目录（默认 styles/<id>）")
    ap.add_argument("--force", action="store_true", help="覆盖已存在的风格")
    ap.add_argument("--set", action="append", default=[], metavar="KEY=VALUE",
                    help="覆盖自动推导值，如 structure.h2_min=3（可多次）")
    args = ap.parse_args()

    corpus = Path(args.corpus)
    if not corpus.is_dir():
        print(f"✗ 语料目录不存在：{corpus}")
        sys.exit(1)
    style_id = args.id or corpus.name
    if not re.fullmatch(r"[\w-]+", style_id):
        print(f"✗ 风格 id 只能用字母、数字、下划线、连字符：{style_id}")
        sys.exit(1)
    out_dir = Path(args.out) if args.out else DISTILLED_DIR / style_id
    if (out_dir / "style.json").exists() and not args.force:
        print(f"✗ 风格已存在：{out_dir / 'style.json'}（加 --force 覆盖）")
        sys.exit(1)

    docs = dm.read_texts(str(corpus))
    if not docs:
        print(f"✗ {corpus} 下没找到 .md/.txt/.html 文件")
        sys.exit(1)

    s = dm.analyze(docs)
    pack = apply_overrides(derive_pack(s, style_id, args.name), args.set)

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "style.json").write_text(
        json.dumps(pack, ensure_ascii=False, indent=2), encoding="utf-8")
    report = dm.render(s) + "\n"
    (out_dir / "baseline-report.md").write_text(report, encoding="utf-8")
    (out_dir / "samples.md").write_text(render_samples(s) + "\n", encoding="utf-8")
    (out_dir / "DNA.md").write_text(render_dna(pack, s) + "\n", encoding="utf-8")

    print(f"✓ 蒸馏完成：{pack['label']}（{style_id}）")
    print(f"  语料：{s['n_docs']} 篇 / {s['total_chars']} 字符")
    print(f"  ├─ 机读风格包：{out_dir / 'style.json'}")
    print(f"  ├─ 量化基线：{out_dir / 'baseline-report.md'}")
    print(f"  ├─ 原文样本：{out_dir / 'samples.md'}")
    print(f"  └─ 风格档案：{out_dir / 'DNA.md'}")
    if s["n_docs"] < 20:
        print(f"  ⚠ 语料仅 {s['n_docs']} 篇（建议 ≥20 篇），当前结果更像格式演示")
    print()
    print("下一步：")
    print(f'  1) 按 DNA.md「待补清单」补齐结构原型/招牌句型/内容禁区')
    print(f'  2) 新建文章：python scripts/new_article.py --title "标题" --style {style_id}')
    print(f'  3) 质检：python scripts/validate.py')


if __name__ == "__main__":
    main()
