"""文献库维护（通用版）。

用法（先编译一遍以生成 .aux）：
    python library.py check   [--root 源文件目录] [--main main.tex] [--bib refs.bib] [--aux main.aux]
                              [--lib references] [--subhead 宏名]
    python library.py refresh [同上]

- check：列出文献库与正文引用不一致之处、用了具体数据却缺原文依据的说明、书目中未被引的条目；有问题时返回码为 1。
- refresh：按当前正文重写各说明的「正文引用」部分，为新增的被引文献生成说明，并重建 <lib>/README.md；
  人工填写的「使用内容」「原文依据」「不支撑」等其余各行保持不变。

文献库约定：<lib>/<bibkey>.md 为说明（入库），<lib>/<bibkey>.pdf 为全文（不入库，可缺）。
说明中的「原文依据」逐条写页码与原文，「不支撑」写原文不支持、容易误写的说法；文献依据只记在说明里。
章节顺序从主文件 \\begin{document} 之后的 \\input／\\include 递归展开。路径参数均相对于 --root（默认当前目录）。
"""
import argparse
import re
import sys
from pathlib import Path


def read(p):
    return Path(p).read_text(encoding='utf-8')


def field(body, name):
    m = re.search(r'\b' + name + r'\s*=\s*[{"](.*?)[}"]\s*,?\s*(?:\n|$)', body, re.S | re.I)
    return re.sub(r'\s+', ' ', m.group(1)).strip() if m else ''


class Library:
    def __init__(self, a):
        self.root = Path(a.root).resolve()
        self.main = self.root / a.main
        self.bib = self.root / a.bib
        self.aux = self.root / a.aux
        self.lib = self.root / a.lib
        self.subhead = a.subhead

    def load_bib(self):
        return {m.group(2).strip(): m.group(3) for m in re.finditer(r'@(\w+)\{([^,]+),(.*?)\n\}', read(self.bib), re.S)}

    def load_cited(self):
        cited, seen = set(), set()
        pending = [self.aux]
        while pending:
            path = pending.pop().resolve()
            if path in seen:
                continue
            seen.add(path)
            try:
                aux = read(path)
            except (OSError, UnicodeError) as exc:
                sys.exit(f'无法读取辅助文件 {path}：{exc}')
            aux = re.sub(r'(?<!\\)%[^\n]*', '', aux)
            for cmd, arg in re.findall(r'\\(citation|@input)\{([^}\n]*)\}', aux):
                if cmd == 'citation':
                    cited.update(k.strip() for k in arg.split(',') if k.strip())
                else:
                    # LaTeX 的子文件名通常相对主编译目录，嵌套辅助文件也可能使用同级相对路径。
                    child = self.aux.parent / arg
                    pending.append(child if child.exists() else path.parent / arg)
        return cited

    def body_text(self):
        """按主文件顺序展开正文，返回正文与逐字符的节号。"""
        order = []

        def expand(path, top=False):
            started = not top
            for line in read(path).split('\n'):
                if top and not started:
                    if '\\begin{document}' in line:
                        started = True
                    continue
                if line.lstrip().startswith('%'):
                    continue
                m = re.match(r'\s*\\(?:input|include)\{(.+?)\}', line)
                if m:
                    p = self.root / m.group(1)
                    p = p if p.suffix == '.tex' else p.with_suffix('.tex')
                    if p.exists():
                        expand(p)
                        continue
                order.append(line)

        expand(self.main, top=True)
        levels = ['chapter', 'section', 'subsection', 'subsubsection']
        used = [lv for lv in levels if any(re.match(r'\s*\\' + lv + r'\*?\{', l) for l in order)]
        cnt, sub, text, labels = [0] * len(used), '', [], []
        sub_rx = re.compile(r'\s*\\' + re.escape(self.subhead) + r'\{(（[^）]+）|\([^)]+\))') if self.subhead else None
        for line in order:
            for i, lv in enumerate(used):
                if re.match(r'\s*\\' + lv + r'\{', line):
                    cnt = cnt[:i] + [cnt[i] + 1] + [0] * (len(used) - i - 1)
                    sub = ''
            if sub_rx:
                m = sub_rx.match(line)
                if m:
                    sub = m.group(1)
            label = '.'.join(str(x) for x in cnt if x) + sub
            text.append(line)
            labels += [label] * (len(line) + 1)
        return '\n'.join(text), labels


CITE = r'\\cite[pt]?\*?(?:\[[^\]]*\])?\{([^}]*)\}'
CJK = r'[\u3000-\u303f\u4e00-\u9fff\uff00-\uffef]'
NUM = r'\d+(?:\.\d+)?(?:%|万|亿|美元|kJ|km/h|t|h|人|台|车|分钟)'


def clean(s):
    s = re.sub(CITE, '[*]', s)
    s = re.sub(r'\\(textbf|emph|runhead|subhead|mbox|textit)\{([^}]*)\}', r'\2', s)
    s = re.sub(r'~?\\(eqref|ref|label|autoref|cref)\{[^}]*\}', '', s)
    s = re.sub(r'\$([^$]*)\$', r'\1', s)
    s = re.sub(r'\\textsuperscript\{([^}]*)\}', r'\1', s)
    s = s.replace('\\%', '%')
    s = re.sub(r'\\[a-zA-Z]+\*?', '', s)
    s = re.sub(r'\s+', ' ', s.replace('{', '').replace('}', ''))
    return re.sub(rf'(?<={CJK}) +| +(?={CJK})', '', s).strip()


STOPS_L = ['。', '；', '\n\n', '\\\\', '\\midrule', '\\toprule', '\\end{', '\\begin{', '. ']
STOPS_R = ['。', '；', '\n\n', '\\\\', '. ']


def sentence(text, pos):
    a = max([text.rfind(s, 0, pos) + len(s) for s in STOPS_L if text.rfind(s, 0, pos) != -1] or [0])
    b = min([text.find(s, pos) + 1 for s in STOPS_R if text.find(s, pos) != -1] or [len(text)])
    s = re.sub(r'\[\d+pt\]', '', text[a:b]).replace('&', '|')
    return clean(s).replace('|', ' | ').strip(' |\\')[:160]


CLAUSE = ['，', '；', '。', '：', '\n\n']


def clause_numbers(text, m):
    """引用标记所在分句中的数字，以及该分句是否引了不止一篇文献。"""
    a = max([text.rfind(s, 0, m.start()) + len(s) for s in CLAUSE if text.rfind(s, 0, m.start()) != -1] or [0])
    b = min([text.find(s, m.end()) for s in CLAUSE if text.find(s, m.end()) != -1] or [len(text)])
    part = text[a:b]
    keys = sum(len(x.split(',')) for x in re.findall(CITE, part))
    return set(re.findall(NUM, clean(part))), keys > 1


def citations(lib):
    text, labels = lib.body_text()
    out, nums = {}, {}
    for m in re.finditer(CITE, text):
        ns, shared = clause_numbers(text, m)
        for k in m.group(1).split(','):
            k = k.strip()
            item = (labels[m.start()], sentence(text, m.start()))
            lst = out.setdefault(k, [])
            if item not in lst:
                lst.append(item)
            own, common = nums.setdefault(k, (set(), set()))
            (common if shared else own).update(ns)
    return out, nums


def bib_line(body):
    au, ti, yr = field(body, 'author'), field(body, 'title'), field(body, 'year')
    venue = (field(body, 'journal') or field(body, 'booktitle') or field(body, 'school') or field(body, 'publisher')
             or field(body, 'howpublished') or field(body, 'institution'))
    au = au.split(' and ')[0] + (' 等' if ' and ' in au else '')
    return re.sub(r'[{}]', '', f'{au}. {ti}. {venue}, {yr}.').replace('\\&', '&')


def cite_block(cites):
    return [f'- 正文引用（{len(cites)} 处）：'] + [f'  - {lab}：{s}' for lab, s in cites]


def initial_use(nums):
    own, common = (sorted(x) for x in nums)
    if own:
        use = '具体数据（' + '、'.join(own[:6]) + '），须有全文页码依据'
    elif common:
        use = '同一分句引了多篇且含数字（' + '、'.join(common[:6]) + '），出处待确认'
    else:
        use = '方法或结论的概述（摘要级）'
    return f'- 使用内容（自动初判，审读相应章节时人工确认）：{use}'


def refresh(lib):
    bib, cited = lib.load_bib(), lib.load_cited()
    index = lib.lib / 'README.md'
    if index.is_file():
        old = read(index)
        count = re.search(r'^共 (\d+) 篇', old, re.M)
        previous = int(count[1]) if count else len(re.findall(r'^\| \[', old, re.M))
        if 2 * len(cited) < previous:
            sys.exit(f'被引文献由 {previous} 篇降至 {len(cited)} 篇，不足原来的一半；未覆盖索引。请核对编译结果，若确已删引，移开旧索引后再重建。')
    cites, nums = citations(lib)
    rows, notes = [], {}
    for k in sorted(cited):
        md = lib.lib / f'{k}.md'
        has_pdf = (lib.lib / f'{k}.pdf').exists()
        c = cites.get(k, [])
        if md.exists():
            lines = read(md).rstrip('\n').split('\n')
            i = next((n for n, l in enumerate(lines) if l.startswith('- 正文引用')), None)
            if i is None:
                sys.exit(f'{md} 缺少「- 正文引用」标题；未更新文献库。')
            j = next((n for n in range(i + 1, len(lines)) if not lines[n].startswith('  - ')), len(lines))
            lines[i:j] = cite_block(c)
            lines = [(f'- 全文：有（`{k}.pdf`）' if has_pdf else '- 全文：无本地全文') if l.startswith('- 全文：') else l
                     for l in lines]
        else:
            lines = [f'# {k}', '', f'- 书目：{bib_line(bib.get(k, ""))}',
                     f'- 全文：有（`{k}.pdf`）' if has_pdf else '- 全文：无本地全文']
            lines += cite_block(c)
            lines.append(initial_use(nums.get(k, (set(), set()))))
            lines.append('- 原文依据：待填（正文所用的数字与强断言写明页码与原文）')
        notes[md] = '\n'.join(lines) + '\n'
        use = next((l.split('：', 1)[1] for l in lines if l.startswith('- 使用内容')), '')
        secs = []
        for lab, _ in c:
            if lab not in secs:
                secs.append(lab)
        rows.append(f'| [{k}]({k}.md) | {"有" if has_pdf else "—"} | {"、".join(secs)} | {use} |')
    head = ['# 文献库索引', '',
            '本目录收稿件实际引用的全部文献：每篇一个说明 `<bibkey>.md`（入库），有全文的另存 `<bibkey>.pdf`（不入库）。',
            '本索引由 `library.py refresh` 生成，请勿手改；要改「使用内容」，改对应的说明文件。', '',
            f'共 {len(rows)} 篇，其中有全文 {sum(1 for r in rows if "| 有 |" in r)} 篇。', '',
            '| 文献 | 全文 | 引用位置 | 使用内容 |', '|---|---|---|---|']
    lib.lib.mkdir(exist_ok=True)
    for md, text in notes.items():
        md.write_text(text, encoding='utf-8', newline='\n')
    index.write_text('\n'.join(head + rows) + '\n', encoding='utf-8', newline='\n')
    print(f'refresh：说明 {len(rows)} 篇，索引已重建')


def lacks_evidence(text):
    """「使用内容」标了具体数据，却没有逐条写出的原文依据。"""
    lines = text.split('\n')
    use = next((l for l in lines if l.startswith('- 使用内容')), '')
    if '具体数据' not in use:
        return False
    i = next((n for n, l in enumerate(lines) if l.startswith('- 原文依据')), None)
    if i is None:
        return True
    head = lines[i].split('：', 1)[1].strip() if '：' in lines[i] else ''
    has_items = i + 1 < len(lines) and lines[i + 1].startswith('  - ')
    return not has_items and (not head or head.startswith('待填'))


def check(lib):
    bib, cited = lib.load_bib(), lib.load_cited()
    mds = {p.stem for p in lib.lib.glob('*.md') if p.stem != 'README'}
    pdfs = {p.stem for p in lib.lib.glob('*.pdf')}
    problems = {
        '被引但书目无条目': sorted(cited - set(bib)),
        '被引但缺说明': sorted(cited - mds),
        '有说明但未被引': sorted(mds - cited),
        '有全文但未被引': sorted(pdfs - cited),
        '有全文但缺说明': sorted(pdfs - mds),
        '说明未标注已有全文': sorted(k for k in mds & pdfs if '- 全文：有' not in read(lib.lib / f'{k}.md')),
        '用了具体数据但缺原文依据': sorted(k for k in mds & cited if lacks_evidence(read(lib.lib / f'{k}.md'))),
        '书目中有但未被引': sorted(set(bib) - cited),
    }
    n = 0
    for name, keys in problems.items():
        if keys:
            n += len(keys)
            print(f'{name}（{len(keys)}）：' + '、'.join(keys))
    print(f'check：被引 {len(cited)} 篇，说明 {len(mds)} 篇，全文 {len(pdfs)} 篇；' + ('无问题' if n == 0 else f'{n} 处待处理'))
    return n


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['check', 'refresh'])
    ap.add_argument('--root', default='.')
    ap.add_argument('--main', default='main.tex')
    ap.add_argument('--bib', default='refs.bib')
    ap.add_argument('--aux', default='main.aux')
    ap.add_argument('--lib', default='references')
    ap.add_argument('--subhead', default='')
    a = ap.parse_args()
    lib = Library(a)
    if a.cmd == 'refresh':
        refresh(lib)
    else:
        sys.exit(1 if check(lib) else 0)


if __name__ == '__main__':
    main()
