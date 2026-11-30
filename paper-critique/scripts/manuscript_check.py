"""稿件形式与表达检查（中英文）。结果只作提示，须逐条看上下文判断。

用法：
    python manuscript_check.py <主文件或文件...> [--terms glossary.md] [--notation notation.md] [--bib refs.bib]
                               [--only prose|format] [--lang zh|en|auto] [--allow GPU,CPU,...]
                               [--long-zh 80] [--long-en 40] [--ngram-min 3] [--phrases 词表.txt]
                               [--skip-macros todo,figtodo,bigtodo,eqtodo] [--label-macros figtodo]
                               [--refs-profile [--authors 姓1,姓2] [--recent 5] [--year 2026]]
                               [--log main.log] [--pdf main.pdf]

- 给出 .tex 主文件时，从 \\begin{document} 起递归展开 \\input／\\include，行号标为「文件:行」。
- 形式（format）：缩写的定义与使用、标签与交叉引用、引文与书目、术语表禁用词、孤儿条目与缺来源条目、符号与符号表、表格格式；
  一符一义（按符号表分组：变体希腊字母、单字母与同字母带下标、同字体同字母）；一下标一义（按描述性下标分组）；版式补充（硬写的公式／图表／节编号、
  斜体强调、重复标签、描述性下标未用正体、首次引用远在图表之后、范围号写法、中文句中的半角标点）；
  --log 给出编译日志中超出版心的盒子；--pdf 检查公式编号是否被挤到下一行（需 pypdfium2）。
- 表达（prose）：纠错痕迹、防御性与否定句式（含对照修辞、回声式纠正、句首否定、预防性限定）、说明腔与元叙述、套话、
  AI 高频风格词与英文常见问题（英文稿）、引号、破折号、长句、重复片段、细节密度（候选段）；
  中文稿另查「的」字链、「通过……使」「对……进行」句式、相邻句同开头、过长段落、同段多处粗体。
- --refs-profile（需 --bib）：被引文献的年份分布、近 N 年占比、类型与来源构成；--authors 给出含指定作者的条目（自引）。
- --skip-macros 所列宏（默认 todo、figtodo、bigtodo、eqtodo）连同参数视为作者备注，不参与检查；
  --label-macros 所列宏（默认 figtodo）的第一个必选参数视为标签定义（占位图宏常在内部写 \\label）。
"""
import argparse
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ZH_STOCK = ['我们', '众所周知', '随着.{0,12}的快速发展', '具有重要意义', '起到了.{0,4}作用', '值得注意的是',
            '进行了', '毋庸置疑', '显而易见', '不言而喻']
EN_STOCK = [r'\bcrucial\b', r'\bparamount\b', r'\bmultifaceted\b', r'\btapestry\b',
            r'plays? a (crucial|key|vital|pivotal|important) role', r'it is worth noting', r'in recent years',
            r'a growing body of']
# 2023 年后科技文献中激增的风格词（Kobak et al., arXiv 2406.07016）；只作文风问题，不据此推断是否使用 AI
EN_AI = [r'\bdelv(e|es|ed|ing)\b', r'\bunderscor(e|es|ed|ing)\b', r'\bshowcas(e|es|ed|ing)\b', r'\bleverag(e|es|ed|ing)\b',
         r'\bharness(es|ed|ing)?\b', r'\bfoster(s|ed|ing)?\b', r'\bbolster(s|ed|ing)?\b', r'\bstreamlin(e|es|ed|ing)\b',
         r'\belucidat(e|es|ed|ing)\b', r'\bnavigat(e|es|ing) (the )?(complexit|challeng|landscape)\w*', r'\bpivotal\b',
         r'\bintricate\b', r'\bmeticulous(ly)?\b', r'\bseamless(ly)?\b', r'\bnotably\b', r'\bremarkabl[ey]\b',
         r'\binvaluable\b', r'\ba testament to\b', r'\bin the realm of\b', r'\b(the )?landscape of\b', r'\bshed(s|ding)? light on\b',
         r'\bpaves? the way\b', r'(?:^|[.!?]\s+)(?:Moreover|Furthermore|Additionally),']
# 英文常见问题（中国作者）：候选，逐条看上下文
EN_L2 = [r'\bwith the (?:rapid |continuous )?development of\b', r'\bmore and more\b', r'\bso as to\b', r"\bwhat's more\b",
         r'\band so on\b', r'\betc\.', r'\b(?:informations|researches|equipments|knowledges|evidences|feedbacks)\b',
         r'\bhas attracted (?:more and more|increasing|much|wide|extensive) attention\b', r'\bmakes? \w+ become\b',
         r'\bthe proposed (?:method|approach|algorithm|framework)\b', r'\bin order to\b', r'\brespectively\b']
# 对照修辞、回声式纠正、句首否定、预防性限定：都是候选，承担定义边界、技术理由、实验发现的保留
ZH_DEFENSIVE = ['并非', '(?:这)?(?:并)?不是[^。！？\n]{1,60}(?:而是|恰恰相反)', '倒不是[^。！？\n]{0,60}(?:只是|而是)',
                '这不是说', '不(?!是)[^。！？，,；;\n]{1,30}[，,；;]\\s*(?:反而|而是|却)', '(?:^|[。！？])\\s*(?:不是|并非|不需要)',
                '不能归结为', '并不意味着', '并不代表', '需要指出的是', '应当说明', '需要强调的是',
                '诚然', '必须承认', '不难看出', '我们不选择', '本文不采用', '这不是为了', '并不是为了',
                '在一定程度上', '某种(?:程度|意义)上', '可能.{0,6}或许']
EN_DEFENSIVE = [r'it should be (noted|emphasi[sz]ed)', r'\badmittedly\b', r'we acknowledge', r'not .{1,40} but rather',
                r'to the best of our knowledge', r'it is important to note', r'\brather than\b', r'\binstead of\b',
                r'\bwe do not\b', r'\bis not (intended|meant|designed) to\b', r'\b(is|are|was|were) never\b',
                r'\bnot specific to\b', r'\bnot (?:only|merely|just|simply)\b.{0,60}\bbut\b',
                r'\bthis does not (?:mean|imply)\b', r'\bit is not that\b', r'\bdoes not necessarily\b',
                r'\bto be clear\b', r'\bwe stress that\b', r'\barguably\b', r'\bto some (?:extent|degree)\b',
                r'\b(?:may|might|could) (?:potentially|possibly)\b']
# 说明腔与元叙述：章节路线图保留一句，其余直接写内容
ZH_META = ['本(?:节|章|文)将(?:介绍|讨论|阐述|给出)', '下面(?:将|我们|来)', '如前所述', '如上所述', '前文已述', '也就是说',
           '换言之', '换句话说', '简单来说', '需要说明的是', '值得一提的是']
EN_META = [r'\bin this (?:section|subsection|paper), we\b', r'\bnote that\b', r'\bas (?:mentioned|discussed|noted|stated) (?:above|earlier|before|previously)\b',
           r'\bin other words\b', r'\bput simply\b', r'\bit can be seen that\b', r'\bwe can see that\b',
           r'\bit is (?:clear|evident|obvious) that\b']
ZH_TRACE = ['注意不是', '原文写', '写反', '已更正', '已改为', '经核对', '核对后', '上一版', '原稿', '撤回', '此前误',
            '勘误', '订正', '按全文', '经查', '开发阶段', '原方案', '原计划', '不再采用', '最初']
EN_TRACE = [r'\(corrected\)', r'previously (stated|written)', r'\berratum\b', r'as corrected', r'we (now )?correct',
            r'\b(in|during) development\b', r'\bdevelopment (runs?|tests?|maps?)\b', r'\bearlier (version|tests?|runs?|plan)s?\b',
            r'\boriginally\b', r'\bno longer\b', r'\bremoved before\b', r'\bfixed in advance\b']
# 授人以柄、技术报告式细节、提及补充材料（见 paper-writing references/presentation.md）
ZH_EXPOSE = ['补充材料', '中断', '恢复运行', '重启', '与本文.{0,6}(接近|相近|类似|相似)', '见证轨迹', '100\\?%', '均为0',
             '从未', '上限未']
EN_EXPOSE = [r'\bsupplement\w*', r'closely (related|resembl\w*)', r'similar to (ours|our)', r'\bclosest (work|to ours)\b',
             r'\bwitness\b', r'\binterrupt\w*', r'\bresum(e|ed|ption)\b', r'\bMATLAB session\b', r'\brestart\w*',
             r'\bcap\b.{0,30}\breach', r'\bnever\b', r'\bnone of\b', r'\b100\s*\\?%', r'for transparency']
ALLOW = {'GPU', 'CPU', 'PDF', 'ID', 'URL', 'IEEE', 'ACM', 'GB', 'ISO', 'USA', 'UK', 'MIT', 'CNKI', 'DOI', 'API', 'PC',
         'II', 'III', 'IV', 'VI', 'VII', 'VIII', 'IX', 'XI', 'OK'}
GREEK = 'alpha|beta|gamma|delta|epsilon|varepsilon|zeta|eta|theta|vartheta|iota|kappa|lambda|mu|nu|xi|pi|rho|sigma|tau|' \
        'upsilon|phi|varphi|chi|psi|omega|Gamma|Delta|Theta|Lambda|Xi|Pi|Sigma|Phi|Psi|Omega'
DEF_CUE = re.compile(r'为|表示|记作|记为|定义|其中|denote|is the|are the|where|represents|defined')


# ---------------- 读取 ----------------

def strip_comment(l):
    return re.sub(r'(?<!\\)%.*$', '', l)


def load(paths):
    """返回 [(位置, 原始行)]；.tex 主文件按 \\input 展开，去掉注释。"""
    out = []

    def expand(p, top, root):
        p = Path(p)
        rows = p.read_text(encoding='utf-8', errors='replace').split('\n')
        start = 0
        if top and p.suffix == '.tex':
            start = next((i for i, row in enumerate(rows, 1) if r'\begin{document}' in strip_comment(row)), 0)
        for i, raw in enumerate(rows[start:], start + 1):
            if p.suffix == '.tex':
                if raw.lstrip().startswith('%'):
                    continue
                raw = strip_comment(raw)
                m = re.match(r'\s*\\(?:input|include)\{(.+?)\}', raw)
                if m:
                    q = root / m.group(1)
                    q = q if q.suffix == '.tex' else q.with_suffix('.tex')
                    if q.exists():
                        expand(q, False, root)
                        continue
            out.append((f'{p.name}:{i}', raw))

    for p in paths:
        expand(p, True, Path(p).resolve().parent)
    return out


def skip_macros(lines, names, label_names):
    """把作者备注宏连同参数（可跨行）替换为空白，保留行号；占位宏的标签参数改写为 \\label。"""
    if not names:
        return lines
    text = '\n'.join(l for _, l in lines)
    chars = list(text)
    rx = re.compile(r'\\(' + '|'.join(sorted(map(re.escape, names), key=len, reverse=True)) + r')(?![A-Za-z])')
    for m in rx.finditer(text):
        i, n = m.end(), len(text)
        args = []
        while i < n:
            j = i
            while j < n and text[j] in ' \t':
                j += 1
            if j < n and text[j] in '[{':
                close = ']' if text[j] == '[' else '}'
                depth, k = 0, j
                while k < n:
                    if text[k] == text[j]:
                        depth += 1
                    elif text[k] == close:
                        depth -= 1
                        if depth == 0:
                            break
                    k += 1
                if text[j] == '{':
                    args.append(text[j + 1:k])
                i = k + 1
            else:
                break
        for x in range(m.start(), min(i, n)):
            if chars[x] != '\n':
                chars[x] = ' '
        if m.group(1) in label_names and args:
            tag = '\\label{' + args[0].strip() + '}'
            if '\n' not in text[m.start():m.start() + len(tag)]:
                chars[m.start():m.start() + len(tag)] = list(tag)
    out = ''.join(chars).split('\n')
    return [(loc, l) for (loc, _), l in zip(lines, out)]


def plain(l):
    l = re.sub(r'\\(cite[pt]?|ref|eqref|autoref|cref|label|includegraphics|url|input|bibliography)\*?(\[[^\]]*\])?\{[^}]*\}', '', l)
    l = re.sub(r'\$[^$]*\$', ' ', l)
    l = re.sub(r'\\[a-zA-Z]+\*?(\[[^\]]*\])?', '', l)
    return l.replace('{', '').replace('}', '').replace('~', ' ')


def detect_lang(text):
    return 'zh' if len(re.findall(r'[\u4e00-\u9fff]', text)) >= len(re.findall(r'[A-Za-z]+', text)) else 'en'


def locs(ns, k=10):
    return '、'.join(ns[:k]) + (f' 等 {len(ns)} 处' if len(ns) > k else '')


# ---------------- 术语表、符号表 ----------------

def parse_terms(md):
    """返回 (禁用词列表, 唯一指代集合, 缺来源条目)；表头没有「来源」列时缺来源条目为 None。"""
    out, canon_all, nosrc, has_src = [], set(), [], False
    col, src, first = None, None, True
    for r in Path(md).read_text(encoding='utf-8').split('\n'):
        if not r.startswith('|'):
            col, src, first = None, None, True
            continue
        cells = [c.strip() for c in r.strip().strip('|').split('|')]
        if first:  # 只在表的第一行识别表头；「规定」类表是行文规则，不当作术语
            first = False
            if any('禁用' in c for c in cells) and cells[0] != '规定':
                col = next(i for i, c in enumerate(cells) if '禁用' in c)
                src = next((i for i, c in enumerate(cells) if c == '来源'), None)
                has_src = has_src or src is not None
            continue
        if col is None or set(r.replace('|', '').strip()) <= set('-: ') or col >= len(cells):
            continue
        canon = re.sub(r'[`*]', '', cells[0])
        if src is not None and (src >= len(cells) or not cells[src] or '待查' in cells[src]):
            nosrc.append(canon)
        for c in re.split(r'[／/、]', re.sub(r'[（(][^）)]*[）)]', '', canon)):
            if len(c.strip()) >= 2:
                canon_all.add(c.strip())
        for part in re.split(r'[；;]', cells[col]):
            cond = ''
            m = re.search(r'[（(]([^）)]*)[）)]', part)
            if m:
                cond, part = m.group(1), part[:m.start()] + part[m.end():]
            for w in re.split(r'[、,，]', part):
                w = re.sub(r'[`*]', '', w).strip()
                if len(w) >= 2 and w not in ('—', '无') and not w.startswith('\\'):
                    out.append((w, canon, cond))
    return out, canon_all, (nosrc if has_src else None)


def parse_notation(md):
    syms = set()
    for r in Path(md).read_text(encoding='utf-8').split('\n'):
        if r.startswith('|') and not set(r.replace('|', '').strip()) <= set('-: '):
            c = r.strip().strip('|').split('|')[0].strip().strip('`').strip('$')
            if c and c != '符号':
                syms.add(norm_sym(c))
    return syms


def norm_sym(s):
    s = re.sub(r'\s+', '', s)
    return re.sub(r'_\{([A-Za-z0-9])\}', r'_\1', s)  # C_{1} 与 C_1 视为同一符号


SYM_RX = re.compile(r'(\\(?:mathcal|bm|mathbf|boldsymbol)\{[A-Za-z]\}|\\(?:' + GREEK + r')(?![A-Za-z])|(?<![\\A-Za-z])[A-Za-z](?![A-Za-z]))'
                    r'((?:_\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}|_[A-Za-z0-9])?)')


def math_spans(lines):
    """抽取行内与行间公式：返回 [(位置, 公式文本)]。"""
    spans, buf, where, env = [], [], None, None
    for loc, l in lines:
        for m in re.finditer(r'\$([^$]+)\$', l):
            spans.append((loc, m.group(1)))
        if env is None:
            m = re.search(r'\\begin\{(equation|align|gather|multline)\*?\}', l)
            if m:
                env, where, buf = m.group(1), loc, [l[m.end():]]
                if re.search(r'\\end\{' + env, l[m.end():]):
                    spans.append((where, ''.join(buf)))
                    env = None
                continue
        else:
            if re.search(r'\\end\{' + env, l):
                buf.append(l.split('\\end{')[0])
                spans.append((where, ' '.join(buf)))
                env = None
            else:
                buf.append(l)
    return spans


# ---------------- 检查 ----------------

def check_format(lines, a, terms, canon_all, notation, out):
    text = '\n'.join(l for _, l in lines)
    plains = [(loc, plain(l)) for loc, l in lines]

    # 缩写
    defs = defaultdict(list)
    for loc, l in lines:
        for m in re.finditer(r'[（(]([^（）()]*?),\s*([A-Z][A-Za-z0-9\-\*]*[A-Z][A-Za-z0-9\-\*]*)[）)]', l):
            defs[m.group(2)].append(loc)
        for m in re.finditer(r'[\u4e00-\u9fff][（(]([A-Z][A-Z0-9\-]{1,})[）)]', l):
            defs[m.group(1)].append(loc + '（简称）')
    for loc, line in plains:
        for m in re.finditer(r'\(([A-Z][A-Za-z0-9-]+)\)', line):
            ab = m[1].lower().replace('-', '')
            phrase = re.search(r'[A-Za-z0-9][A-Za-z0-9 \t-]*$', line[:m.start()])
            if not phrase:
                continue
            words = re.findall(r'[a-z0-9]+', phrase[0].lower())
            initials = ''.join(w[0] for w in words)
            significant = ''.join(w[0] for w in words if w not in {'a', 'an', 'the', 'of', 'and', 'for', 'in', 'to'})
            if len(ab) > 1 and (initials.endswith(ab) or significant.endswith(ab)):
                defs[m[1]].append(loc)
    uses = defaultdict(list)
    for loc, l in plains:
        for m in re.finditer(r'(?<![A-Za-z])([A-Z][A-Za-z0-9\-]*[A-Z][A-Za-z0-9\-]*)(?![A-Za-z])', l):
            uses[m.group(1)].append(loc)
    allow = ALLOW | set(x.strip() for x in a.allow.split(',') if x.strip())
    order = [loc for loc, _ in lines]
    pos = {loc: i for i, loc in enumerate(order)}
    out.append('\n## 缩写')
    before, multi, once, undefined = [], [], [], []
    for ab, ds in defs.items():
        first_def = min(pos[d.replace('（简称）', '')] for d in ds)
        early = [u for u in uses.get(ab, []) if pos[u] < first_def]
        if early:
            before.append(f'{ab}（首次使用 {early[0]}，定义 {ds[0]}）')
        full = [d for d in ds if '简称' not in d]
        if len(full) > 1:
            multi.append(f'{ab}：{locs(full, 4)}')
        if len(uses.get(ab, [])) <= 1:
            once.append(ab)
    for ab, us in uses.items():
        letters = re.sub(r'[^A-Za-z]', '', ab)
        if sum(ch.isupper() for ch in letters) < 0.6 * max(len(letters), 1):
            continue
        if ab not in defs and ab not in allow and len(ab) >= 2 and not re.fullmatch(r'[IVX]+', ab):
            undefined.append(f'{ab}×{len(us)}（{us[0]}）')
    out.append(f'  先用后定义（{len(before)}）：' + '；'.join(before[:15]))
    out.append(f'  多次给出全称定义（{len(multi)}）：' + '；'.join(multi[:15]))
    out.append(f'  定义后只用到不足一次（{len(once)}）：' + '、'.join(once[:20]))
    out.append(f'  未见定义的大写缩写（{len(undefined)}，含通用缩写，需人工筛）：' + '、'.join(sorted(undefined)[:30]))

    # 标签与交叉引用
    labels = {}
    for loc, l in lines:
        for m in re.finditer(r'\\label\{([^}]*)\}', l):
            labels[m.group(1)] = loc
    refs = defaultdict(list)
    for loc, l in lines:
        for m in re.finditer(r'\\(?:ref|eqref|autoref|cref|Cref|pageref)\{([^}]*)\}', l):
            for k in m.group(1).split(','):
                refs[k.strip()].append(loc)
    unref = [f'{k}（{v}）' for k, v in labels.items() if k not in refs]
    dangling = [f'{k}（{locs(v, 2)}）' for k, v in refs.items() if k not in labels]
    out.append('\n## 标签与交叉引用')
    out.append(f'  定义了但从未被引用（{len(unref)}）：' + '；'.join(unref[:30]))
    out.append(f'  引用了不存在的标签（{len(dangling)}）：' + '；'.join(dangling[:20]))

    # 引文与书目
    if a.bib:
        bibkeys = set(re.findall(r'@\w+\{([^,\s]+),', Path(a.bib).read_text(encoding='utf-8')))
        cited = set()
        for _, l in lines:
            for m in re.finditer(r'\\cite[pt]?\*?(?:\[[^\]]*\])?\{([^}]*)\}', l):
                cited |= {k.strip() for k in m.group(1).split(',') if k.strip()}
        out.append('\n## 引文与书目')
        miss = sorted(cited - bibkeys)
        out.append(f'  被引但书目中没有（{len(miss)}）：' + '、'.join(miss[:30]))
        out.append(f'  书目中有但未被引（{len(bibkeys - cited)}，提示用）')

    # 术语
    if terms is not None:
        hard, soft = defaultdict(list), defaultdict(list)
        for w, canon, cond in terms:
            # 唯一指代本身含有禁用词的（如「状态格搜索」含「格搜索」），先遮蔽再匹配
            masks = sorted((c.strip() for c in re.split(r'[／/、]', re.sub(r'[（(][^）)]*[）)]', '', canon))
                            if w in c.strip() and c.strip() != w), key=len, reverse=True)
            for loc, l in plains:
                for c in masks:
                    l = l.replace(c, '')
                if w in l:
                    (soft if cond else hard)[(w, canon, cond)].append(loc)
        out.append(f'\n## 术语：禁用词（{sum(len(v) for v in hard.values())} 处）')
        for (w, canon, _), ns in hard.items():
            out.append(f'  「{w}」→「{canon}」：{locs(ns)}')
        out.append(f'\n## 术语：有条件的禁用词，需看语境（{sum(len(v) for v in soft.values())} 处）')
        for (w, canon, cond), ns in soft.items():
            out.append(f'  「{w}」（{cond}）→「{canon}」：{locs(ns, 6)}')
        body = '\n'.join(l for _, l in plains)
        orphan = sorted(c for c in canon_all if c not in body and re.search(r'[\u4e00-\u9fff]', c))
        out.append(f'\n## 术语：表中有、正文未出现的条目（{len(orphan)}，可能是孤儿术语或只用于他处）')
        out.append('  ' + '、'.join(orphan[:60]))
        if a.term_nosrc is None:
            out.append('\n## 术语：来源（术语表没有「来源」列，跳过；列的写法见 paper-writing references/terminology.md）')
        else:
            out.append(f'\n## 术语：来源空缺或待查的条目（{len(a.term_nosrc)}，按 terminology.md 查证）')
            out.append('  ' + '、'.join(a.term_nosrc[:60]))

    check_tables(lines, refs, out)
    if a.refs_profile:
        if a.bib:
            refs_profile(a, lines, out)
        else:
            out.append('\n## 文献画像：需要 --bib，跳过')

    # 符号
    spans = math_spans(lines)
    occ = defaultdict(list)
    for loc, s in spans:
        for m in SYM_RX.finditer(s):
            occ[norm_sym(m.group(1) + m.group(2))].append(loc)
    out.append(f'\n## 符号（公式 {len(spans)} 处，符号 {len(occ)} 个）')
    if notation is not None:
        unreg = sorted(s for s in occ if s not in notation)
        unused = sorted(s for s in notation if s not in occ)
        out.append(f'  正文使用、符号表未登记（{len(unreg)}）：' + '  '.join(unreg[:60]))
        out.append(f'  符号表登记、正文未使用（{len(unused)}，孤儿符号）：' + '  '.join(unused[:40]))
    single = sorted(s for s, v in occ.items() if len(v) == 1 and len(s) > 1)
    out.append(f'  只出现一次的带下标符号（{len(single)}，可能是孤儿或笔误）：' + '  '.join(single[:40]))
    loc_text = dict(lines)
    nodef = []
    for s, v in occ.items():
        if '_' in s or s.startswith('\\'):
            ctx = loc_text.get(v[0], '')
            if not DEF_CUE.search(ctx):
                nodef.append(f'{s}（{v[0]}）')
    out.append(f'  首次出现的行内无定义句式（{len(nodef)}，需人工确认是否已定义）：' + '  '.join(sorted(nodef)[:40]))


def check_tables(lines, refs, out):
    """表格：表题位置、竖线、未用 booktabs、缺标签或未被引用。IEEE 等期刊要求表题在表上方。"""
    issues = defaultdict(list)
    block, start = None, None
    for loc, l in lines:
        if re.search(r'\\begin\{table\*?\}', l):
            block, start = [], loc
        if block is not None:
            block.append(l)
            if re.search(r'\\end\{table\*?\}', l):
                t = '\n'.join(block)
                cap, tab = t.find('\\caption'), t.find('\\begin{tabular')
                if cap > tab >= 0:
                    issues['表题在表格下方（IEEE 等要求在上方）'].append(start)
                if re.search(r'\\begin\{tabular\*?\}(?:\{[^}]*\})?\{[^}]*\|', t):
                    issues['列格式含竖线（三线表不用竖线）'].append(start)
                if t.count('\\hline') >= 3 and '\\toprule' not in t:
                    issues['用 \\hline 画多条横线（三线表建议 booktabs）'].append(start)
                labs = re.findall(r'\\label\{([^}]*)\}', t)
                if not labs:
                    issues['没有 \\label'].append(start)
                elif not any(k in refs for k in labs):
                    issues['正文未引用'].append(f'{start}（{labs[0]}）')
                block = None
    out.append(f'\n## 表格（{sum(len(v) for v in issues.values())} 处）')
    for k, v in issues.items():
        out.append(f'  {k}：{locs(v)}')


def parse_bib(path):
    """极简 BibTeX 解析：返回 [{type, key, fields}]，字段值去掉花括号与多余空白。"""
    text = Path(path).read_text(encoding='utf-8', errors='replace')
    entries = []
    for m in re.finditer(r'@(\w+)\s*\{\s*([^,\s]+)\s*,', text):
        typ, key, i = m.group(1).lower(), m.group(2), m.end()
        if typ in ('comment', 'string', 'preamble'):
            continue
        depth, j = 1, i
        while j < len(text) and depth:
            depth += {'{': 1, '}': -1}.get(text[j], 0)
            j += 1
        body, fields = text[i:j - 1], {}
        pos = 0
        while True:
            f = re.compile(r'(\w+)\s*=\s*').search(body, pos)
            if not f:
                break
            k, v0 = f.group(1).lower(), f.end()
            if v0 >= len(body):
                break
            if body[v0] == '{':
                d, e = 1, v0 + 1
                while e < len(body) and d:
                    d += {'{': 1, '}': -1}.get(body[e], 0)
                    e += 1
                val = body[v0 + 1:e - 1]
            elif body[v0] == '"':
                e = body.find('"', v0 + 1) + 1 or len(body)
                val = body[v0 + 1:e - 1]
            else:
                e = v0 + len(re.match(r'[^,\n]*', body[v0:]).group(0))
                val = body[v0:e]
            fields.setdefault(k, re.sub(r'\s+', ' ', val.replace('{', '').replace('}', '')).strip())
            pos = e
        entries.append({'type': typ, 'key': key, 'fields': fields})
    return entries


def refs_profile(a, lines, out):
    cited = []
    for _, l in lines:
        for m in re.finditer(r'\\cite[pt]?\*?(?:\[[^\]]*\])?\{([^}]*)\}', l):
            cited += [k.strip() for k in m.group(1).split(',') if k.strip()]
    entries = {e['key']: e for e in parse_bib(a.bib)}
    keys = list(dict.fromkeys(k for k in cited if k in entries))
    ref_year = a.year or __import__('datetime').date.today().year
    years, noyear, types, venues = Counter(), [], Counter(), Counter()
    for k in keys:
        f, t = entries[k]['fields'], entries[k]['type']
        y = re.search(r'(19|20)\d{2}', f.get('year', '') or f.get('date', ''))
        if y:
            years[int(y.group(0))] += 1
        else:
            noyear.append(k)
        types[t] += 1
        v = f.get('journal') or f.get('booktitle') or f.get('publisher') or f.get('institution') or f.get('howpublished')
        if v:
            venues[re.sub(r'\\url\s*', '', v)[:70]] += 1
    n = len(keys)
    out.append(f'\n## 文献画像（被引 {n} 篇，参照年 {ref_year}）')
    if not n:
        out.append('  没有可与书目匹配的引文' if cited else '  无被引文献')
        return
    recent = sum(c for y, c in years.items() if y > ref_year - a.recent)
    out.append(f'  近 {a.recent} 年（{ref_year - a.recent + 1}–{ref_year}）：{recent} 篇，占 {recent / n:.0%}')
    if years:
        out.append('  年份分布：' + '，'.join(f'{y}:{c}' for y, c in sorted(years.items())))
        ys = sorted(y for y, c in years.items() for _ in range(c))
        out.append(f'  中位年份：{ys[len(ys) // 2]}；最早：{ys[0]}')
    if noyear:
        out.append(f'  缺年份（{len(noyear)}）：' + '、'.join(noyear[:20]))
    out.append('  类型：' + '，'.join(f'{t}:{c}' for t, c in types.most_common()))
    out.append('  来源（前 12）：' + '；'.join(f'{v}×{c}' for v, c in venues.most_common(12)))
    if a.authors:
        names = [x.strip() for x in a.authors.split(',') if x.strip()]
        rx = re.compile(r'\b(' + '|'.join(map(re.escape, names)) + r')\b', re.I)
        own = [k for k in keys if rx.search(entries[k]['fields'].get('author', ''))]
        out.append(f'  含指定作者（{"、".join(names)}）的条目：{len(own)} 篇，占 {len(own) / n:.0%}'
                   + ('：' + '、'.join(own[:20]) if own else ''))
        out.append('  自引看相关性（COPE 不设比例阈值），逐条确认为论证所需；同姓作者会被一并计入，人工核对。')


SKIP_ENV = re.compile(r'\\(begin|end)\{(table|tabular|figure|equation|align|gather|multline|algorithm|algorithmic|thebibliography)\*?\}')


EXP_SECTION = re.compile(r'experiment|simulation|result|evaluation|case stud|discussion|实验|仿真|结果|算例|案例|讨论|验证', re.I)


def detail_density(lines, zh, out, top=6):
    """按段统计数字、括号、分号与 e.g./i.e. 的密度，列出最密的段落作为「遮蔽主线的细节」候选。
    方法与理论部分应以符号表达、数值进参数表，数字密集即为候选；实验部分用数字支撑结论是正常的，单列只作参考。"""
    paras, cur, depth, kind = [], [], 0, '方法'
    for loc, l in lines:
        sec = re.match(r'\s*\\section\*?\{([^}]*)\}', l)
        if sec:
            kind = '实验' if EXP_SECTION.search(sec.group(1)) else '方法'
        for m in SKIP_ENV.finditer(l):
            depth += 1 if m.group(1) == 'begin' else -1
        if depth > 0 or SKIP_ENV.search(l) or re.match(r'\s*\\(?:sub)*(?:section|paragraph)\*?\{', l):
            if cur:
                paras.append((kind, cur))
                cur = []
            continue
        if l.strip():
            cur.append((loc, l))
        elif cur:
            paras.append((kind, cur))
            cur = []
    if cur:
        paras.append((kind, cur))
    scored = {'方法': [], '实验': []}
    for kind, para in paras:
        raw = ' '.join(l for _, l in para)
        txt = plain(raw)
        size = len(re.findall(r'[\u4e00-\u9fff]', txt)) / 2 if zh else len(re.findall(r'[A-Za-z]+', txt))
        if size < 40 or re.match(r'\s*\\(section|subsection|caption|title|author|IEEEbiography|begin\{IEEEbiography)', raw):
            continue
        nums = len(re.findall(r'(?<![A-Za-z_\\])\d+(?:\.\d+)?', txt))
        paren = len(re.findall(r'[(（]', txt))
        semi = len(re.findall(r'[;；]', txt))
        eg = len(re.findall(r'\b(?:e\.g\.|i\.e\.)', txt))
        score = (nums + paren + semi + eg) / size * 100
        scored[kind].append((score, para[0][0], int(size), nums, paren, semi + eg, re.sub(r'\s+', ' ', txt).strip()[:70]))
    unit = '字' if zh else '词'
    titles = {'方法': f'方法、理论及其他部分（数值应进参数表，数字密集即为候选；前 {top}）',
              '实验': f'实验、结果与讨论部分（用数字支撑结论是正常的，只核对每个数字是否支撑段首结论；前 {top // 2}）'}
    out.append(f'\n## 细节密度（按每百{unit}的数字、括号、分号、e.g./i.e. 计；是否可删按「删掉它主线断不断」人工判断）')
    for kind, k in (('方法', top), ('实验', top // 2)):
        out.append(f'  ### {titles[kind]}')
        for score, loc, size, nums, paren, semi, head in sorted(scored[kind], reverse=True)[:k]:
            out.append(f'  [{score:.0f}] {loc}（{size} {unit}；数字 {nums}、括号 {paren}、分号等 {semi}）{head}…')


def check_prose(lines, lang, a, extra, out):
    plains = [(loc, plain(l)) for loc, l in lines]

    def scan(title, pats):
        hits = defaultdict(list)
        for p in pats:
            rx = re.compile(p, re.I)
            for loc, l in plains:
                for m in rx.finditer(l):
                    w = m.group(0).strip('。！？ ')
                    hits[w if len(w) <= 40 else w[:37] + '…'].append(loc)
        out.append(f'\n## {title}（{sum(len(v) for v in hits.values())} 处）')
        for w, ns in sorted(hits.items(), key=lambda x: -len(x[1])):
            out.append(f'  「{w}」×{len(ns)}：{locs(ns, 8)}')

    zh = lang == 'zh'
    scan('纠错痕迹（写作过程的话留在正文）', ZH_TRACE if zh else EN_TRACE)
    scan('防御性表述、否定句式与预防性限定（承担定义边界、技术理由、实验发现的保留）', ZH_DEFENSIVE if zh else EN_DEFENSIVE)
    scan('说明腔与元叙述（章节路线图保留一句）', ZH_META if zh else EN_META)
    scan('授人以柄、技术报告式细节、提及补充材料（逐条判断是否属于核心发现）', ZH_EXPOSE if zh else EN_EXPOSE)
    scan('套话', (ZH_STOCK if zh else EN_STOCK) + extra)
    if not zh:
        scan('AI 高频风格词（只作文风问题，不据此推断是否使用 AI）', EN_AI)
        scan('英文常见问题候选（汉式套语、不可数名词复数等；respectively、in order to 只提示核对）', EN_L2)

    q = [loc for loc, l in lines if re.search(r'[“”「」]|"[^"]+"', l)]
    out.append(f'\n## 引号（{len(q)} 行）：{locs(q, 15)}')
    dash = [loc for loc, l in lines if '——' in l or ' — ' in l or '---' in l]
    out.append(f'\n## 破折号（{len(dash)} 行）：{locs(dash, 15)}')

    body = '\n'.join(l for _, l in plains)
    pat = r'[^。！？；\n]+[。！？；]' if zh else r'[^.!?\n]+[.!?]'
    joined = re.sub(r'\n(?!\n)', '' if zh else ' ', body)
    limit = a.long_zh if zh else a.long_en
    longs = []
    for m in re.finditer(pat, joined):
        s = m.group(0).strip()
        size = len(re.findall(r'[\u4e00-\u9fff]', s)) + len(re.findall(r'[A-Za-z0-9]+', s)) if zh else len(s.split())
        if size > limit:
            longs.append((size, s))
    out.append(f'\n## 长句（{len(longs)} 句，阈值 {limit}，列最长 10 句）')
    for size, s in sorted(longs, reverse=True)[:10]:
        out.append(f'  [{size}] {s[:90]}…')

    if zh:
        chars = re.sub(r'[^\u4e00-\u9fff]', '', body)
        grams = Counter(chars[i:i + 6] for i in range(len(chars) - 5))
    else:
        words = re.findall(r"[a-z]+(?:'[a-z]+)?", body.lower())
        grams = Counter(' '.join(words[i:i + 4]) for i in range(len(words) - 3))
    rep = [(g, c) for g, c in grams.most_common(80) if c >= a.ngram_min]
    out.append(f'\n## 重复片段（≥{a.ngram_min} 次，前 15）')
    for g, c in rep[:15]:
        out.append(f'  「{g}」×{c}')
    detail_density(lines, zh, out)
    out.append('\n## 过度解释、表述精炼：需人工通读判断，脚本不检查。')


# ---------------- 一符一义、行文与版式的补充检查 ----------------

VAR_GREEK = {'varphi': 'phi', 'varrho': 'rho', 'varkappa': 'kappa', 'varsigma': 'sigma', 'varepsilon': 'epsilon',
             'vartheta': 'theta', 'varpi': 'pi'}


def parse_notation_rows(md):
    rows = []
    for r in Path(md).read_text(encoding='utf-8').split('\n'):
        if r.startswith('|') and not set(r.replace('|', '').strip()) <= set('-: '):
            cells = [c.strip() for c in r.strip().strip('|').split('|')]
            if len(cells) >= 2 and cells[0] and cells[0] != '符号':
                rows.append((cells[0].strip('`').strip('$'), cells[1]))
    return rows


def sym_key(sym):
    """符号的（字体, 基字母）：粗体、花体、黑板体与普通体分开；hat、bar 等修饰与普通体同组；变体希腊字母归入同一字母。"""
    s = re.sub(r'\s+', '', sym)
    s = re.sub(r'\\(?:hat|bar|tilde|check|dot|ddot|widehat|overline)\{', '{', s)
    font = 'plain'
    m = re.match(r'\{?\\(bm|mathbf|boldsymbol|mathcal|mathbb|mathrm|operatorname)\{', s)
    if m:
        font = {'bm': 'bold', 'mathbf': 'bold', 'boldsymbol': 'bold', 'mathcal': 'cal', 'mathbb': 'bb'}.get(m.group(1), 'op')
        s = s[m.end():]
    s = s.lstrip('{')
    m = re.match(r'\\([A-Za-z]+)|([A-Za-z])', s)
    if not m or font == 'op':
        return None
    if m.group(1):
        g = m.group(1)
        if g not in GREEK.split('|') and g not in VAR_GREEK and g not in ('ell', 'varpi', 'Upsilon', 'upsilon', 'iota'):
            return None
        return font, VAR_GREEK.get(g, g), g
    return font, m.group(2), m.group(2)


def check_symbol_conflicts(notation_md, out):
    """一符一义：同字体、同基字母的符号分组列出；变体希腊字母（φ 与 ϕ、ρ 与 ϱ 等）同时使用、
    单字母变量与其带下标的同名符号并存，单独提示。"""
    rows = parse_notation_rows(notation_md)
    groups = defaultdict(list)
    for sym, mean in rows:
        k = sym_key(sym)
        if k:
            groups[k[:2]].append((sym, k[2], mean[:24]))
    variant, bare, multi = [], [], []
    for (font, base), v in sorted(groups.items()):
        if len({g for _, g, _ in v}) > 1:
            variant.append(f'{base}（{"、".join(s for s, _, _ in v)}）')
        if len(v) > 1:
            plain_bare = [s for s, _, _ in v if re.fullmatch(r'\\?[A-Za-z]+', s.replace('\\bm{', '').rstrip('}'))]
            if plain_bare:
                bare.append(f'{"、".join(plain_bare)} 与 {"、".join(s for s, _, _ in v if s not in plain_bare)}')
            multi.append((font, base, v))
    out.append('\n## 一符一义（按符号表）')
    out.append(f'  变体希腊字母同时使用（{len(variant)}，同一字母的两种写法表示不同量，应改名）：' + '；'.join(variant))
    out.append(f'  单字母符号与其同字母带下标的符号并存（{len(bare)}，逐个判断是否同类量）：' + '；'.join(bare[:30]))
    out.append(f'  同字体同字母的符号组（{len(multi)} 组；组内含义不同类的即一符多义，'
               '同类参数加描述性下标的可保留；粗体、花体与普通体按惯例算不同符号）：')
    for font, base, v in sorted(multi, key=lambda x: -len(x[2])):
        out.append(f'    {base}［{font}］×{len(v)}：' + '；'.join(f'{s}={m}' for s, _, m in v[:12]))
    check_subscript_labels(rows, out)


def check_subscript_labels(rows, out):
    """一下标一义：按描述性下标（\\mathrm{…} 写的上下标）分组列出符号及其含义。
    同一下标在不同符号中应指同一事物（如 in 都指入口）；同一事物只用一个下标（入口不同时用 in 与 ent）。
    语义无法自动判断，只列出供人工判读；单字母下标按惯例可为不同词的首字母，单独简列。"""
    groups = defaultdict(list)
    for sym, mean in rows:
        for lab in dict.fromkeys(re.findall(r'[_^]\{?\\mathrm\{([A-Za-z]+)\}', sym)):
            groups[lab].append((sym, mean[:20]))
    multi = {k: v for k, v in groups.items() if len(k) > 1 and len(v) > 1}
    single = {k: v for k, v in groups.items() if len(k) == 1 and len(v) > 1}
    out.append('\n## 一下标一义（按符号表的描述性下标）')
    out.append(f'  多字母下标出现在多个符号中（{len(multi)} 个；逐组确认下标指同一事物，同一事物不用两个下标）：')
    for k, v in sorted(multi.items(), key=lambda x: -len(x[1])):
        out.append(f'    {k}×{len(v)}：' + '；'.join(f'{s}={m}' for s, m in v[:10]))
    out.append(f'  单字母下标出现在多个符号中（{len(single)} 个；按惯例可为不同词的首字母，只在易混处改）：'
               + '；'.join(f'{k}（{"、".join(s for s, _ in v[:6])}）' for k, v in sorted(single.items())))
    out.append(f'  全部多字母下标（{len({k for k in groups if len(k) > 1})} 个，查同一事物是否用了两个下标）：'
               + '、'.join(sorted(k for k in groups if len(k) > 1)))


def check_layout(lines, out):
    """硬写的编号、描述性下标未用正体、重复标签、斜体强调。"""
    hard = defaultdict(list)
    pats = [(r'式\s*[（(]\s*\d+[-.]\d+\s*[）)]', '硬写的公式编号（应 \\eqref）'),
            (r'(?<![\\\w])[图表]\s*\d+[-.]\d+', '硬写的图表编号（应 \\ref）'),
            (r'(?<![\d.\w{])\d\.\d(?:\.\d)?\s*节', '硬写的节号（应 \\ref）'),
            (r'\\(?:emph|textit)\{', '斜体强调（中文稿不用斜体）')]
    labels = Counter()
    for loc, l in lines:
        for p, name in pats:
            if re.search(p, l):
                hard[name].append(loc)
        for m in re.finditer(r'\\label\{([^}]*)\}', l):
            labels[m.group(1)] += 1
    out.append('\n## 版式补充')
    for _, name in pats:
        out.append(f'  {name}（{len(hard[name])}）：{locs(hard[name], 12)}')
    dup = [k for k, c in labels.items() if c > 1]
    out.append(f'  重复定义的标签（{len(dup)}）：' + '、'.join(dup))
    ital = defaultdict(list)
    for loc, s in math_spans(lines):
        for m in re.finditer(r'_\{([A-Za-z]{3,})\}|_([A-Za-z]{3,})', s):
            ital[m.group(1) or m.group(2)].append(loc)
    out.append(f'  描述性下标未用正体（{len(ital)}，如 T_{{doze}} 应写 T_{{\\mathrm{{doze}}}}）：'
               + '；'.join(f'{k}（{v[0]}）' for k, v in sorted(ital.items())[:20]))

    # 图表的首次引用应早于或紧邻图表本身（按展开后的行序，允许 40 行内）
    order = {loc: i for i, (loc, _) in enumerate(lines)}
    first_ref, label_at = {}, {}
    for loc, l in lines:
        for m in re.finditer(r'\\(?:ref|autoref|cref|Cref)\{([^}]*)\}', l):
            for k in m.group(1).split(','):
                first_ref.setdefault(k.strip(), loc)
        for m in re.finditer(r'\\label\{((?:fig|tab|alg)[^}]*)\}', l):
            label_at[m.group(1)] = loc
    late = [f'{k}（图表 {v}，首次引用 {first_ref[k]}）' for k, v in label_at.items()
            if k in first_ref and order[first_ref[k]] - order[v] > 40]
    out.append(f'  首次引用远在图表之后（{len(late)}）：' + '；'.join(late[:15]))

    # 数值范围号：同一稿件只用一种
    styles = {'—': r'\d\s*—\s*\d', '--（en dash）': r'\d\s*--\s*\d', '～/~': r'\d\s*[～~]\s*\d', '\\sim': r'\d\s*\\sim\s*\d'}
    used = {}
    for name, p in styles.items():
        hit = [loc for loc, l in lines if re.search(p, re.sub(r'\\(?:ref|eqref|cite)\{[^}]*\}', '', l))]
        if hit:
            used[name] = hit
    out.append(f'  数值范围号的写法（{len(used)} 种；中文稿按 GB/T 15834，数值范围用～，时间、地域起止用一字线—）：' + '；'.join(f'{k}×{len(v)}（{v[0]}）' for k, v in used.items()))

    # 中文句中的半角标点
    half, env = [], None
    for loc, l in lines:
        if env is None:
            m = re.search(r'\\begin\{(equation|align|gather|multline|tabular|algorithmic)\*?\}', l)
            if m:
                env = m.group(1)
                if re.search(r'\\end\{' + env, l):
                    env = None
                continue
        else:
            if re.search(r'\\end\{' + env, l):
                env = None
            continue
        if re.search(r'[\u4e00-\u9fff][,;:?!]|[,;:?!]\s*[\u4e00-\u9fff]|[\u4e00-\u9fff]\((?![A-Za-z\\])|\)[\u4e00-\u9fff]', plain(l)):
            half.append(loc)
    out.append(f'  中文句中的半角标点（{len(half)} 行）：{locs(half, 12)}')


def check_prose_extra(lines, zh, out):
    """的字链、主语缺失句式、相邻句同开头、过长段落、同段多处粗体（中文稿）。"""
    if not zh:
        return
    paras, cur = [], []
    for loc, l in lines:
        if l.strip() == '' or re.match(r'\s*\\(?:sub)*section|\s*\\begin\{(?:figure|table|equation|align|algorithm)', l):
            if cur:
                paras.append(cur)
            cur = []
        else:
            cur.append((loc, l))
    if cur:
        paras.append(cur)
    de, subj, same, longp, bold = [], [], [], [], []
    for p in paras:
        raw = ''.join(l for _, l in p)
        text = plain(raw)
        loc0 = p[0][0]
        if re.search(r'的[^，。；：、\s]{1,10}的[^，。；：、\s]{1,10}的', text):
            de.append(loc0)
        if re.search(r'通过[^。；]{1,30}使(?!用)|对[^。；，]{1,20}进行了?(?:分析|研究|处理|优化|设计|验证|评价)', text):
            subj.append(loc0)
        sents = [s.strip() for s in re.split(r'[。！？]', text) if len(re.findall(r'[\u4e00-\u9fff]', s)) >= 6]
        for a_, b_ in zip(sents, sents[1:]):
            ha, hb = re.sub(r'[^\u4e00-\u9fff]', '', a_)[:3], re.sub(r'[^\u4e00-\u9fff]', '', b_)[:3]
            if len(ha) == 3 and ha == hb and ha not in ('其中', '其中，'):
                same.append(f'{loc0}「{ha}」')
                break
        n = len(re.findall(r'[\u4e00-\u9fff]', text))
        if n > 320:
            longp.append((n, loc0))
        nb = len(re.findall(r'\\textbf\{', raw))
        if nb >= 2:
            bold.append(f'{loc0}×{nb}')
    out.append('\n## 中文行文补充（候选，逐条判断）')
    out.append(f'  「的」字链（{len(de)} 段）：{locs(de, 12)}')
    out.append(f'  主语缺失或冗余句式「通过……使」「对……进行」（{len(subj)} 段）：{locs(subj, 12)}')
    out.append(f'  相邻句以相同词语开头（{len(same)} 段）：' + '、'.join(same[:12]))
    out.append(f'  过长段落（{len(longp)} 段，超过 320 字，前 10）：' + '、'.join(f'{l}（{n} 字）' for n, l in sorted(longp, reverse=True)[:10]))
    out.append(f'  同段多处粗体（{len(bold)} 段）：' + '、'.join(bold[:12]))


def check_log(log, out):
    """编译日志：超出版心的盒子，按「文件:行」定位。"""
    txt = Path(log).read_text(encoding='utf-8', errors='replace')
    hits = []
    for m in re.finditer(r'Overfull \\hbox \(([\d.]+)pt too wide\) (?:detected at line|in paragraph at lines) (\d+)', txt):
        files = re.findall(r'\(\.?/?([\w./-]+\.tex)', txt[:m.start()])
        hits.append(f'{Path(files[-1]).name if files else "?"}:{m.group(2)}（{float(m.group(1)):.1f}pt）')
    out.append(f'\n## 编译日志：超出版心（{len(hits)}，含公式与表格）：' + '、'.join(hits[:30]))


def check_pdf_tags(pdf, out):
    """PDF：公式编号被挤到下一行（编号左侧同一水平带内没有其他文字）。需要 pypdfium2。"""
    try:
        import pypdfium2 as pdfium
    except ImportError:
        out.append('\n## 公式编号换行：未安装 pypdfium2，跳过')
        return
    d = pdfium.PdfDocument(pdf)
    rx = re.compile(r'\((\d+(?:[-.]\d+)?)\)')
    hits = []
    for i in range(len(d)):
        pg = d[i]
        tp = pg.get_textpage()
        w = pg.get_size()[0]
        for tag in sorted(set(m.group(0) for m in rx.finditer(tp.get_text_bounded()))):
            s = tp.search(tag)
            while True:
                r = s.get_next()
                if r is None:
                    break
                idx, cnt = r
                boxes = [tp.get_charbox(k) for k in range(idx, idx + cnt)]
                left = min(b[0] for b in boxes)
                if left < w * 0.7:
                    continue
                bt, top = min(b[1] for b in boxes), max(b[3] for b in boxes)
                if not tp.get_text_bounded(left=0, bottom=bt - 2, right=left - 2, top=top + 2).strip():
                    hits.append(f'p{i + 1} {tag}')
    out.append(f'\n## 公式编号单独成行（{len(hits)}，公式过宽、编号被挤到下一行，应分行）：' + '、'.join(hits[:30]))


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('files', nargs='+')
    ap.add_argument('--terms')
    ap.add_argument('--notation')
    ap.add_argument('--bib')
    ap.add_argument('--only', choices=['prose', 'format'])
    ap.add_argument('--lang', default='auto')
    ap.add_argument('--allow', default='')
    ap.add_argument('--phrases')
    ap.add_argument('--long-zh', type=int, default=80)
    ap.add_argument('--long-en', type=int, default=40)
    ap.add_argument('--ngram-min', type=int, default=3)
    ap.add_argument('--skip-macros', default='todo,figtodo,bigtodo,eqtodo')
    ap.add_argument('--label-macros', default='figtodo')
    ap.add_argument('--refs-profile', action='store_true')
    ap.add_argument('--authors', default='')
    ap.add_argument('--recent', type=int, default=5)
    ap.add_argument('--year', type=int)
    ap.add_argument('--log', help='编译日志（.log），列出超出版心的盒子')
    ap.add_argument('--pdf', help='编译所得 PDF，检查公式编号是否被挤到下一行')
    a = ap.parse_args()

    split = lambda s: [x.strip() for x in s.split(',') if x.strip()]
    lines = skip_macros(load(a.files), split(a.skip_macros), set(split(a.label_macros)))
    lang = detect_lang('\n'.join(l for _, l in lines)) if a.lang == 'auto' else a.lang
    terms, canon_all, a.term_nosrc = parse_terms(a.terms) if a.terms else (None, set(), None)
    extra = [l.strip() for l in Path(a.phrases).read_text(encoding='utf-8').split('\n') if l.strip()] if a.phrases else []

    out = [f'# 稿件检查：{"、".join(a.files)}（{"中文" if lang == "zh" else "英文"}，{len(lines)} 行正文）',
           '结果只作提示，逐条看上下文判断。']
    for opt in ('notation', 'log', 'pdf'):
        path = getattr(a, opt)
        if path and not Path(path).is_file():
            out.append(f'--{opt}：未检查，找不到文件 {path}')
            setattr(a, opt, None)
    if a.only != 'prose':
        notation = parse_notation(a.notation) if a.notation else None
        check_format(lines, a, terms, canon_all, notation, out)
        if a.notation:
            check_symbol_conflicts(a.notation, out)
        check_layout(lines, out)
        if a.log:
            check_log(a.log, out)
        if a.pdf:
            check_pdf_tags(a.pdf, out)
    if a.only != 'format':
        check_prose(lines, lang, a, extra, out)
        check_prose_extra(lines, lang == 'zh', out)
    print('\n'.join(out))


if __name__ == '__main__':
    main()
