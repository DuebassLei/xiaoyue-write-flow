#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""写作风格量化基线器（蒸馏子技能）。

改编自 ahao-writing-dna-distiller 的 scripts/distill_metrics.py
（MIT License, © 2026 ahao），按本仓库的目录与 style.json 结构做了适配与扩展：
新增开头/结尾/过渡/举证/表态/节奏突变等原文样本抽取，供蒸馏产物直接引用。

用法：
    python skills/style-distiller/scripts/distill_metrics.py <语料目录>
    python skills/style-distiller/scripts/distill_metrics.py <语料目录> --out baseline-report.md

产出：句长分布与变异系数 CV、短/长句占比、段落长度、加粗频率、小标题、
图片密度、标点偏好、语气词收尾率、高危词自然密度、名词化密度、
排比三连密度、具体度代理、高频词、人话素材样本、连接词对照。

纯标准库，无需联网；装了 jieba 高频词更准。
"""
import sys
import os
import re
import glob
import argparse
from collections import Counter

CJK = r'\u4e00-\u9fff'

# —— AI 味高危词黑名单（建基线用：看作者对这些词的“自然”使用频率）——
HIGH_RISK = [
    '值得注意的是', '值得一提的是', '总而言之', '综上所述', '总的来说',
    '事实上', '实际上', '某种程度上', '在一定程度上', '归根结底', '说到底',
    '不仅仅是', '不只是', '更是', '真正的', '所谓的',
    '与此同时', '除此之外', '此外', '然而', '因此',
    '首先', '其次', '最后', '无论是', '让我们', '我们不妨',
    '拥抱', '赋能', '抓手', '闭环', '颗粒度', '底层逻辑', '心智',
    '重新定义', '未来已来', '值得我们', '深刻地', '极大地',
]
NOMINALIZE = ['的存在', '进行了', '使得', '得以', '具有很强', '性的', '化的', '被']
END_PARTICLES = '啊吧呢吗嘛呗啦咯哈哟喔噢咧'
SENT_SPLIT = re.compile(r'[。！？!?…]+|\n+')

# 连接词对照：AI 常用 signpost vs 作者可能用的“人话”接续
AI_CONN = ['然而', '因此', '与此同时', '除此之外', '此外', '首先', '其次',
           '最后', '总而言之', '综上所述', '值得注意的是', '不仅如此', '进而', '故而']
HUMAN_CONN = ['但', '可', '不过', '所以', '于是', '结果', '后来', '你看',
              '说白了', '问题是', '关键', '说真的', '其实', '而且', '再说']
EVIDENCE_HINTS = ['比如', '举个例子', '有一次', '我认识', '我见过', '数据显示',
                  '去年', '上周', '上个月', '举个例子', '拿', '以']
ATTITUDE_HINTS = ['离谱', '说真的', '说实话', '讲真', '我不理解', '不是吧', '真的']
CTA_HINTS = ['留言', '评论', '收藏', '转发', '关注', '试试', '告诉我', '聊聊', '问我']
PERSON_WORDS = ['我们', '我', '你们', '你', '大家', '笔者', '本人', '本文作者', '本文']

EMOJI_RE = re.compile('[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F000-\U0001F0FF]')


def read_texts(corpus_dir):
    exts = ('*.md', '*.txt', '*.html', '*.htm')
    paths = []
    for e in exts:
        paths += glob.glob(os.path.join(corpus_dir, '**', e), recursive=True)
    docs = []
    for p in sorted(set(paths)):
        if os.path.basename(p).startswith('.'):
            continue
        try:
            with open(p, 'r', encoding='utf-8', errors='replace') as f:
                docs.append((p, f.read()))
        except Exception as ex:
            print(f'[skip] {p}: {ex}', file=sys.stderr)
    return docs


def count_layout(raw, is_html):
    """加粗、小标题、图片、引用块——在清洗前统计标记。"""
    md_bold = len(re.findall(r'\*\*[^*\n]+\*\*', raw))
    html_bold = 0
    imgs = len(re.findall(r'!\[[^\]]*\]\([^)]*\)', raw))
    if is_html:
        html_bold = (len(re.findall(r'font-weight\s*:\s*(?:bold|[6-9]00)', raw, re.I))
                     + len(re.findall(r'<(?:b|strong)\b', raw, re.I)))
        imgs += len(re.findall(r'<img\b', raw, re.I))
    headings = [len(re.sub(r'\s', '', m)) for m in re.findall(r'^\s{0,3}#{1,6}\s+(.+)$', raw, re.M)]
    quotes = len(re.findall(r'^\s{0,3}>', raw, re.M))
    return md_bold, html_bold, imgs, headings, quotes


def count_headings(raw, is_html):
    """统计小节标记（## / h2-h4 / 编号式「01 / PROMPT」），用于推导结构约束。"""
    if is_html:
        return len(re.findall(r'<h[2-4]\b', raw, re.I))
    md = len(re.findall(r'^\s{0,3}#{2,4}\s+\S', raw, re.M))
    numbered = len(re.findall(r'^\s*\d{1,2}\s*[/／｜|]\s*[A-Za-z\u4e00-\u9fff]', raw, re.M))
    return md + numbered


def clean(text, is_html):
    # 去掉 YAML frontmatter，避免被当成正文
    text = re.sub(r'\A---\s*\n.*?\n---\s*\n', ' ', text, count=1, flags=re.S)
    if is_html:
        text = re.sub(r'<(script|style)[^>]*>.*?</\1>', ' ', text, flags=re.I | re.S)
        text = re.sub(r'<h[1-6][^>]*>.*?</h[1-6]>', ' ', text, flags=re.I | re.S)
        text = re.sub(r'<br\s*/?>', '\n', text, flags=re.I)
        text = re.sub(r'</p>', '\n\n', text, flags=re.I)
        text = re.sub(r'<[^>]+>', ' ', text)
        text = re.sub(r'&nbsp;', ' ', text)
        text = re.sub(r'&[a-z]+;', ' ', text)
    text = re.sub(r'!\[[^\]]*\]\([^)]*\)', ' ', text)
    text = re.sub(r'`[^`]*`', ' ', text)
    # 标题整行去掉，避免标题被当成正文/开头样本
    text = re.sub(r'^\s{0,3}#{1,6}\s+.*$', '', text, flags=re.M)
    text = re.sub(r'^\s{0,3}>\s?', '', text, flags=re.M)
    return text


def _sentences(plain):
    out = []
    for sent in SENT_SPLIT.split(plain):
        sent = sent.strip().strip('，,、；;：:')
        if sent:
            out.append(sent)
    return out


def _slen(sent):
    return len(re.findall(r'[' + CJK + r'A-Za-z0-9]', sent))


def analyze(docs):
    s = {
        'n_docs': len(docs), 'total_chars': 0,
        'sent_lens': [], 'para_lens': [],
        'md_bold': 0, 'html_bold': 0, 'headings': [], 'images': 0, 'quotes': 0,
        'dashes': 0, 'parens': 0, 'cn_quotes': 0, 'emoji': 0,
        'ascii_runs': 0, 'digits': 0,
        'risk_hits': Counter(), 'risk_total': 0,
        'nominalize': 0, 'bushi_ershi': 0, 'sanlian': 0,
        'end_particle_sents': 0, 'total_sents': 0,
        'short_samples': [], 'colloquial': 0,
        'ai_conn': Counter(), 'human_conn': Counter(),
        'word_counter': Counter(), 'char_counter': Counter(),
        'person_hits': Counter(),
        # 蒸馏扩展：原文样本与结构线索
        'doc_heading_counts': [], 'doc_emoji_counts': [], 'doc_open_lens': [],
        'doc_closing_cta': [], 'openings': [], 'closings': [],
        'doc_excl_counts': [], 'doc_dash_counts': [],
        'transition_samples': [], 'evidence_samples': [], 'attitude_samples': [],
        'rhythm_pairs': [], 'quote_candidates': [],
    }
    try:
        import jieba
        has_jieba = True
    except Exception:
        has_jieba = False

    def push(bucket, text, limit=12):
        text = text.strip()
        if text and text not in s[bucket] and len(s[bucket]) < limit:
            s[bucket].append(text)

    for path, raw in docs:
        is_html = path.lower().endswith(('.html', '.htm')) or ('</' in raw[:2000])
        md_bold, html_bold, imgs, headings, quotes = count_layout(raw, is_html)
        s['md_bold'] += md_bold
        s['html_bold'] += html_bold
        s['images'] += imgs
        s['headings'] += headings
        s['quotes'] += quotes

        plain = clean(raw, is_html)
        non_space = len(re.findall(r'[^\s]', plain))
        s['total_chars'] += non_space
        s['doc_heading_counts'].append(count_headings(raw, is_html))
        s['doc_emoji_counts'].append(len(EMOJI_RE.findall(plain)))
        s['doc_excl_counts'].append(plain.count("！") + plain.count("!"))
        s['doc_dash_counts'].append(len(re.findall(r'——|—', plain)))

        # 标点 / 混用 / 具体度代理
        s['dashes'] += len(re.findall(r'——|—', plain))
        s['parens'] += len(re.findall(r'[（）()]', plain))
        s['cn_quotes'] += len(re.findall(r'[“”「」『』]', plain))
        s['emoji'] += len(EMOJI_RE.findall(plain))
        s['ascii_runs'] += len(re.findall(r'[A-Za-z]{2,}', plain))
        s['digits'] += len(re.findall(r'\d', plain))

        # AI 味标记
        for w in HIGH_RISK:
            c = plain.count(w)
            if c:
                s['risk_hits'][w] += c
                s['risk_total'] += c
        s['nominalize'] += sum(plain.count(w) for w in NOMINALIZE)
        s['colloquial'] += len(re.findall(r'[' + END_PARTICLES + r']', plain))
        for w in AI_CONN:
            c = plain.count(w)
            if c:
                s['ai_conn'][w] += c
        for w in HUMAN_CONN:
            c = plain.count(w)
            if c:
                s['human_conn'][w] += c
        for w in PERSON_WORDS:
            c = plain.count(w)
            if c:
                s['person_hits'][w] += c
        s['bushi_ershi'] += len(re.findall(r'不是[^，。！？]{1,20}?而是', plain))
        s['sanlian'] += len(re.findall(r'[^\s，。]{2,10}、[^\s，。]{2,10}、[^\s，。]{2,10}', plain))
        s['sanlian'] += len(re.findall(r'既[^，。]{1,15}又[^，。]{1,15}(?:还|也)', plain))

        # 段落（公众号导出多为一行一段，按换行切分更贴近真实节奏）
        paras = []
        for para in re.split(r'\n+', plain):
            p = para.strip()
            plen = len(re.findall(r'[^\s]', p))
            if plen > 0:
                s['para_lens'].append(plen)
                paras.append(p)
        if paras:
            # 开头长度按「前几段累计到 ~150 字」算，而不是只取首段
            open_len = 0
            for p in paras[:5]:
                open_len += len(re.findall(r'[^\s]', p))
                if open_len >= 150:
                    break
            s['doc_open_lens'].append(open_len)
            opens = _sentences(paras[0])[:2]
            closes = _sentences(paras[-1])[-2:]
            open_text = "。".join(opens)
            close_text = "。".join(closes)
            if len(open_text) >= 12:
                s['openings'].append(open_text)
            if len(close_text) >= 12:
                s['closings'].append(close_text)
            tail = ''.join(paras[-1])[-400:]
            s['doc_closing_cta'].append(
                ('？' in tail or '?' in tail) or any(w in tail for w in CTA_HINTS))

        # 句子 + 语气词收尾 + 样本
        sents = _sentences(plain)
        prev = None
        for sent in sents:
            slen = _slen(sent)
            if slen <= 0:
                continue
            s['sent_lens'].append(slen)
            s['total_sents'] += 1
            if sent[-1] in END_PARTICLES:
                s['end_particle_sents'] += 1
            if 2 <= slen <= 8 and re.search(r'[' + CJK + r']', sent):
                if len(s['short_samples']) < 40:
                    s['short_samples'].append(sent)
            if 6 <= slen <= 80:
                if any(w in sent for w in HUMAN_CONN):
                    push('transition_samples', sent)
                if any(w in sent for w in EVIDENCE_HINTS) or re.search(r'\d', sent):
                    push('evidence_samples', sent)
                if sent[-1] in END_PARTICLES or any(w in sent for w in ATTITUDE_HINTS):
                    push('attitude_samples', sent)
            if 8 <= slen <= 28 and re.search(r'[是不才就都]', sent):
                push('quote_candidates', sent, limit=20)
            if prev is not None and prev >= 40 and slen <= 10:
                push('rhythm_pairs', f'（长句 {prev} 字后）{sent}', limit=10)
            prev = slen

        # 词频
        if has_jieba:
            for w in jieba.cut(plain):
                w = w.strip()
                if len(w) >= 2 and re.search(r'[' + CJK + ']', w):
                    s['word_counter'][w] += 1
        else:
            chars = re.findall(r'[' + CJK + r']', plain)
            joined = ''.join(chars)
            for i in range(len(joined) - 1):
                s['word_counter'][joined[i:i + 2]] += 1

    s['has_jieba'] = has_jieba
    return s


def pct(a, b):
    return f'{(100.0 * a / b):.1f}%' if b else 'n/a'


def _avg(xs):
    return sum(xs) / len(xs) if xs else 0


def sentence_cv(s):
    sents = s['sent_lens']
    mean = _avg(sents)
    if not sents or not mean:
        return 0.0
    var = sum((x - mean) ** 2 for x in sents) / len(sents)
    return (var ** 0.5) / mean


def render(s):
    sents = s['sent_lens']
    paras = s['para_lens']
    n = max(s['n_docs'], 1)
    k = s['total_chars'] / 1000.0 if s['total_chars'] else 0
    mean = _avg(sents)
    cv = sentence_cv(s)
    short = sum(1 for x in sents if x <= 15)
    short8 = sum(1 for x in sents if x <= 8)
    long_ = sum(1 for x in sents if x >= 50)

    L = []
    L.append('# 写作 DNA 量化基线报告\n')
    L.append(f'- 文档数：{s["n_docs"]}　总非空字符：{s["total_chars"]}')
    L.append(f'- 分词方式：{"jieba" if s["has_jieba"] else "字符二元组近似（装 jieba 更准）"}')
    L.append('')
    L.append('## 句子（节奏）')
    L.append(f'- 句子数：{len(sents)}　平均句长：{mean:.1f} 字')
    L.append(f'- **句长变异系数 CV：{cv:.2f}**（越高越有人味；下游草稿低于此 0.6 倍 → 偏 AI）')
    L.append(f'- 短句(≤15字)占比：{pct(short, len(sents))}　**短句(≤8字)占比：{pct(short8, len(sents))}**　'
             f'长句(≥50字)占比：{pct(long_, len(sents))}')
    L.append('')
    L.append('## 段落（移动端节奏）')
    L.append(f'- 段落数：{len(paras)}　平均段落长度：{_avg(paras):.1f} 字')
    L.append(f'- 短段(≤40字)占比：{pct(sum(1 for x in paras if x <= 40), len(paras))}（公众号常见短段节奏）')
    L.append('')
    L.append('## 排版标记')
    total_bold = s['md_bold'] + s['html_bold']
    L.append(f'- Markdown 加粗 `**`：{s["md_bold"]}　HTML 加粗：{s["html_bold"]}')
    L.append(f'- 每千字加粗约：{(total_bold / k):.1f} 次' if k else '- 每千字加粗：n/a')
    L.append(f'- 小标题数：{len(s["headings"])}　平均字数：{_avg(s["headings"]):.1f}')
    L.append(f'- 引用/金句块 `>`：{s["quotes"]}　图片：{s["images"]}（每篇约 {s["images"] / n:.1f} 张）')
    L.append('')
    L.append('## 人味指纹（对抗 AI 味的核心基线）')
    L.append(f'- **语气词收尾率：{pct(s["end_particle_sents"], s["total_sents"])}**'
             f'（句尾带 啊/吧/呗/嘛…；AI 常为 0）')
    L.append(f'- **高危词自然密度：{(s["risk_total"] / k):.2f}/千字**（作者本人的套话基线；草稿远超即 AI 味）')
    L.append(f'- 名词化/翻译腔密度：{(s["nominalize"] / k):.2f}/千字（作者通常很低）')
    L.append(f'- 「不是A而是B」密度：{(s["bushi_ershi"] / k):.2f}/千字')
    L.append(f'- 排比三连密度：{(s["sanlian"] / k):.2f}/千字（供下游限流）')
    L.append('')
    L.append('## 具体度代理 / 标点混用')
    L.append(f'- 数字密度：{(s["digits"] / k):.1f}/千字　英文词块(≥2字母)：{(s["ascii_runs"] / k):.1f}/千字'
             f'（越高越具体/越洋气）')
    L.append(f'- 破折号：{s["dashes"]}　括号：{s["parens"]}　中文引号：{s["cn_quotes"]}　emoji：{s["emoji"]}')
    L.append('')
    if s['risk_hits']:
        L.append('## 作者命中的高危词（自然频率，非扣分，用来建基线）')
        for w, c in s['risk_hits'].most_common(20):
            L.append(f'- {w} × {c}')
        L.append('')
    L.append('## 高频词 Top 30（人工过滤停用词/噪声副词后填入 DNA）')
    for w, c in s['word_counter'].most_common(30):
        L.append(f'- {w} × {c}')
    L.append('')

    L.append('## 连接词对照（作者用“人话”还是“AI signpost”接续）')
    ai_top = s['ai_conn'].most_common(10)
    hu_top = s['human_conn'].most_common(10)
    L.append('- AI 式 signpost（作者若≈0，全部列入防火墙 A1 红线禁用）：'
             + ('，'.join(f'{w}×{c}' for w, c in ai_top) if ai_top else '（几乎不用，很好）'))
    L.append('- 人话接续（作者的替代动作，填进防火墙 C1 过渡库）：'
             + ('，'.join(f'{w}×{c}' for w, c in hu_top) if hu_top else '（未检出，需人工补）'))
    L.append('')

    L.append('## 人话素材 · 极短句样本（直接挑进样本库 / 防火墙 C）')
    if s['short_samples']:
        for smp in s['short_samples'][:20]:
            L.append(f'- 「{smp}」')
    else:
        L.append('- （未检出 ≤8 字短句——作者句子偏长，或语料需再看）')
    L.append(f'\n- 语气词出现总数：{s["colloquial"]}'
             f'（每千字 {(s["colloquial"] / k):.1f}；越高越口语）')
    L.append('')

    L.append('## ⭐ 自动写作指令建议（对应 style.json 的 texture / rhythm / lexicon）')
    L.append('> 这几条把上面的数值翻成了下游能执行的硬指令——这才是真正压 AI 味的东西。')
    target_short = max(3, round(short8 / max(len(sents), 1) * 30)) if sents else 3
    particle_rate = (s['end_particle_sents'] / s['total_sents']) if s['total_sents'] else 0
    if particle_rate < 0.005:
        particle_instr = "作者几乎不用语气词收尾，保持克制（别硬加）"
    else:
        particle_instr = f"每 {max(1, round(1 / particle_rate))} 句允许 1 句用语气词收尾"
    risk_budget = max(1, round((s['risk_total'] / k) * 3)) if k else 1
    L.append(f'- 短句：一篇 ~3000 字里，≤8 字短句**不少于 {target_short} 句**；每 3–4 句穿插 1 句')
    L.append(f'- 语气收尾：**{particle_instr}**')
    L.append(f'- 高危词预算：3000 字全文高危词**总数 ≤ {risk_budget} 个**，红线词 0 个')
    L.append(f'- 段落：每段 ≤ {_avg(paras) * 1.3:.0f} 字左右，该短处敢一句一段')
    L.append('- 具体度：每 2–3 段至少 1 个真名字/真数字，禁用"很多/一些/某种"')
    L.append('')
    L.append('> 脚本只给数字和素材。招牌句型、修辞、称呼距离、以及样本库的分桶挑选需人工完成。')
    L.append('> **务必**把指令填进 style.json 与 DNA 防火墙——只有指令化的规则才拦得住 AI 味。')
    return '\n'.join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('corpus_dir')
    ap.add_argument('--out', default=None, help='报告写到文件（默认打印到屏幕）')
    args = ap.parse_args()

    if not os.path.isdir(args.corpus_dir):
        print(f'目录不存在：{args.corpus_dir}', file=sys.stderr)
        sys.exit(1)
    docs = read_texts(args.corpus_dir)
    if not docs:
        print('没找到 .md/.txt/.html 文件', file=sys.stderr)
        sys.exit(1)

    report = render(analyze(docs))
    if args.out:
        os.makedirs(os.path.dirname(args.out) or '.', exist_ok=True)
        with open(args.out, 'w', encoding='utf-8') as f:
            f.write(report + '\n')
        print(f'报告已写入 {args.out}')
    else:
        print(report)


if __name__ == '__main__':
    main()
