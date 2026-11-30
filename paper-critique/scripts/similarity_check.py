"""文字重合自检：稿件对照文献库全文与指定旧稿，列出连续的长片段重合。本地运行，不上传任何文本。

用法：
    python similarity_check.py <稿件主文件 .tex/.md/.txt/.pdf> [--library 目录 ...] [--against 文件 ...]
                               [--n 8] [--min-words 12] [--top 15] [--lang auto|en|zh]

- --library：文献库目录（如工作区 references/ 或项目 ref/），递归读取其中的 PDF。
- --against：要对照的旧稿或已发表文本（.tex/.md/.txt/.pdf）。
- 英文按词 n-gram（默认 8 词）匹配，中文按字 n-gram（默认 n×2 字）；连续命中合并成片段，只报不短于 --min-words 的片段。
- 稿件的参考文献表、公式、引用命令不计；PDF 来源截掉末尾的参考文献表。
- 这是自检工具：只找出需要改写或加引的长片段，不模拟 iThenticate 的总相似度，也不设阈值。
  跨语言重合（中文旧稿 → 英文新稿）查不出来，须在投稿信中如实说明与前期工作的关系。
"""
import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from manuscript_check import load, skip_macros  # noqa: E402

REF_HEAD = re.compile(r'^\s*(?:\d+\.?\s*)?(references|bibliography|参考文献)\s*$', re.I | re.M)


def tokens(text, lang):
    """返回 [(token, 原文偏移)]：英文为小写词，中文为单个汉字（夹杂的英文词作一个 token）。"""
    rx = r'[A-Za-z]+(?:[\'’][a-z]+)?|\d+(?:\.\d+)?' if lang == 'en' else r'[\u4e00-\u9fff]|[A-Za-z]+|\d+(?:\.\d+)?'
    return [(m.group(0).lower(), m.start()) for m in re.finditer(rx, text)]


def tex_plain(line):
    line = re.sub(r'\\(cite[pt]?|ref|eqref|autoref|cref|label|includegraphics|url|input|bibliography\w*)\*?(\[[^\]]*\])?\{[^}]*\}', ' ', line)
    line = re.sub(r'\$[^$]*\$', ' ', line)
    line = re.sub(r'\\[a-zA-Z]+\*?(\[[^\]]*\])?', ' ', line)
    return line.replace('{', ' ').replace('}', ' ').replace('~', ' ')


def read_pdf(path):
    import pymupdf
    with pymupdf.open(path) as doc:
        text = '\n'.join(page.get_text() for page in doc)
    text = re.sub(r'-\n(?=[a-z])', '', text)  # 断词连字符
    heads = [m.start() for m in REF_HEAD.finditer(text)]
    if heads and heads[-1] > 0.5 * len(text):
        text = text[:heads[-1]]
    return text


def read_manuscript(path):
    """返回 (纯文本, [(文本偏移, 位置标记)])；.tex 按 \\input 展开并去掉公式环境与参考文献表。"""
    p = Path(path)
    if p.suffix == '.pdf':
        t = read_pdf(p)
        return t, [(0, p.name)]
    if p.suffix != '.tex':
        lines = [(f'{p.name}:{i}', l) for i, l in enumerate(p.read_text(encoding='utf-8', errors='replace').split('\n'), 1)]
    else:
        lines = skip_macros(load([str(p)]), ['todo', 'figtodo', 'bigtodo', 'eqtodo'], set())
    parts, marks, pos, skip = [], [], 0, False
    for loc, l in lines:
        if re.search(r'\\begin\{(equation|align|gather|multline|eqnarray|thebibliography)\*?\}', l):
            skip = True
        if not skip and not re.match(r'\s*\\bibliography', l):
            s = tex_plain(l) if p.suffix == '.tex' else l
            marks.append((pos, loc))
            parts.append(s)
            pos += len(s) + 1
        if re.search(r'\\end\{(equation|align|gather|multline|eqnarray|thebibliography)\*?\}', l):
            skip = False
    return '\n'.join(parts), marks


def read_source(path):
    p = Path(path)
    if p.suffix == '.pdf':
        return read_pdf(p)
    if p.suffix == '.tex':
        return read_manuscript(p)[0]
    return p.read_text(encoding='utf-8', errors='replace')


def where(marks, offset):
    lo, hi = 0, len(marks) - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if marks[mid][0] <= offset:
            lo = mid
        else:
            hi = mid - 1
    return marks[lo][1] if marks else '?'


def matching_spans(words, source, size):
    starts = defaultdict(list)
    for j in range(len(source) - size + 1):
        starts[tuple(source[j:j + size])].append(j)

    spans = []
    for i in range(len(words) - size + 1):
        end = i
        for j in starts.get(tuple(words[i:i + size]), ()):
            if i and j and words[i - 1] == source[j - 1]:
                continue  # 同一段匹配已经从更早的位置检查过。
            k = size
            while i + k < len(words) and j + k < len(source) and words[i + k] == source[j + k]:
                k += 1
            end = max(end, i + k)
        if end > i and (not spans or end > spans[-1][1]):
            spans.append((i, end))
            if end == len(words):
                break
    return spans


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('manuscript')
    ap.add_argument('--library', nargs='*', default=[])
    ap.add_argument('--against', nargs='*', default=[])
    ap.add_argument('--n', type=int, default=8)
    ap.add_argument('--min-words', type=int, default=12)
    ap.add_argument('--top', type=int, default=15)
    ap.add_argument('--lang', default='auto')
    a = ap.parse_args()

    if a.n < 1 or a.min_words < 1:
        ap.error('--n 和 --min-words 必须为正数')
    text, marks = read_manuscript(a.manuscript)
    lang = a.lang
    if lang == 'auto':
        lang = 'zh' if len(re.findall(r'[\u4e00-\u9fff]', text)) > len(re.findall(r'[A-Za-z]+', text)) else 'en'
    n = a.n if lang == 'en' else a.n * 2
    min_len = a.min_words if lang == 'en' else a.min_words * 2
    mt = tokens(text, lang)
    words = [t for t, _ in mt]

    sources = [Path(x) for x in a.against]
    for d in a.library:
        sources += sorted(Path(d).rglob('*.pdf'))
    if not sources:
        sys.exit('没有对照来源：用 --library 指定文献库目录，或 --against 指定旧稿')

    print(f'# 文字重合自检：{a.manuscript}（{"英文" if lang == "en" else "中文"}，{len(words)} 个词元，'
          f'{n}-gram，片段下限 {min_len}）')
    print(f'对照来源 {len(sources)} 个。只报连续长片段；结果用于改写或加引，不是查重总分。\n')

    summary, comparable = [], 0
    size = max(n, min_len)
    for src in sources:
        try:
            st = [t for t, _ in tokens(read_source(src), lang)]
        except Exception as e:  # 加密或损坏的 PDF
            print(f'  跳过 {src.name}：{e}')
            continue
        if not st:
            print(f'  跳过 {src.name}：没有可比对文本')
            continue
        comparable += 1
        spans = matching_spans(words, st, size)
        if spans:
            covered = sum(end - max(start, spans[i - 1][1] if i else 0)
                          for i, (start, end) in enumerate(spans))
            summary.append((covered, src, spans))

    if not comparable:
        print('没有可比对的来源。')
        sys.exit(1)
    if not summary:
        print('未发现达到下限的连续重合片段。')
        return
    summary.sort(key=lambda x: -x[0])
    print('## 按来源汇总（重合词元数，占稿件比例，片段数）')
    for covered, src, spans in summary:
        print(f'  {covered:>6}  {covered / max(len(words), 1):6.1%}  {len(spans):>3} 段  {src}')
    print('\n## 最长的片段')
    allspans = sorted(((j - i, i, j, src) for _, src, spans in summary for i, j in spans), reverse=True)[:a.top]
    for size, i, j, src in allspans:
        start, end = mt[i][1], mt[j - 1][1] + len(mt[j - 1][0])
        excerpt = re.sub(r'\s+', ' ', text[start:end])
        excerpt = excerpt if len(excerpt) <= 220 else excerpt[:150] + ' … ' + excerpt[-60:]
        print(f'  [{size}] {where(marks, start)} ← {src.name}\n      {excerpt}')


if __name__ == '__main__':
    main()
