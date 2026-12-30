"""由 LaTeX 稿件生成干净的上传包：只收编译用到的文件，删去注释，再编译核对版面未变。原稿不改。

用法：
    python clean_tex.py <主文件.tex> --out <空目录> [--zip] [--fls 路径] [--also 自写.sty ...] [--no-build]

- 收哪些文件以编译记录 .fls 为准（latexmk 默认生成；直接编译时加 -recorder），另加书目 .bib 与本地 .bst。
- 删除：说明性注释、注释掉的旧文字、comment 环境、\\iffalse…\\fi、\\end{document} 之后的内容、.bib 条目外的文字。
- 保留：行末用于消除空格的 %（只留 % 本身）、单独成行的空 %、% !TEX 与 % !BIB 编译指令；verbatim、代码环境、\\verb、\\url 中的 % 不是注释，不动。
- 出版社的 .cls、.sty、.bst 与生成的 .bbl 原样复制；作者自写的宏包用 --also 指定后一并清理。
- 核对：在临时目录编译清理后的文件，逐页比对文字及其位置；不一致时退出码为 1，且不打包。

核对需要 PyMuPDF 与原稿编译所用的 TeX 引擎。
"""
import argparse
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SKIP = {'.aux', '.out', '.toc', '.lof', '.lot', '.log', '.fls', '.bcf', '.blg', '.fdb_latexmk', '.synctex', '.gz', '.nav', '.snm'}
VERB = r'verbatim\*?|Verbatim|BVerbatim|LVerbatim|lstlisting|minted|alltt|filecontents\*?'
TOKEN = re.compile(
    rf'(?P<keep>\\begin\{{(?P<env>{VERB})\}}.*?\\end\{{(?P=env)\}}'
    r'|\\(?:verb\*?|lstinline)(?P<d>[^\sA-Za-z*{\[])[^\n]*?(?P=d)'
    r'|\\(?:url|path|nolinkurl|href)\s*\{[^{}\n]*\})'
    r'|(?P<block>\\begin\{comment\}.*?\\end\{comment\}|\\iffalse(?![A-Za-z@]).*?\\fi(?![A-Za-z@]))'
    r'|(?P<end>\\end\{document\})'
    r'|(?P<esc>\\.)|(?P<cmt>%[^\n]*)', re.S)
LEFT = re.compile(r'\\todo\b|\\listoftodos\b|\bTODO\b|\bFIXME\b|待补|待定|待核')


def clean_tex(text):
    """返回 (清理后的文本, 删除处数, 需人工处理的提示)。"""
    out, pos, n, notes = '', 0, 0, []

    def drop_line(p):
        """整行已删空时连同换行一起删，并避免留下成对的空行。"""
        nonlocal out
        m = re.compile(r'[ \t]*(\n|\Z)').match(text, p)
        if not m or out.rpartition('\n')[2].strip():
            return p
        out = out[:out.rfind('\n') + 1]
        p = m.end()
        while (not out or out.endswith('\n\n')) and text[p:p + 1] == '\n':
            p += 1
        return p

    while m := TOKEN.search(text, pos):
        out += text[pos:m.start()]
        pos, s = m.end(), m.group()
        if m['end']:
            out += s
            if text[pos:].strip():
                n += 1
            return out + '\n', n, notes
        if m['block']:
            if s.startswith('\\iffalse') and re.search(r'\\(?:if|else(?![A-Za-z@]))', s[8:]):
                line = text.count('\n', 0, m.start()) + 1
                notes.append(f'第 {line} 行的 \\iffalse 内有嵌套条件，未删，请手工处理')
                out += s
                continue
            n += 1
            pos = drop_line(pos)
        elif m['cmt']:
            line = out.rpartition('\n')[2]
            if re.match(r'%\s*!\s*(?:TEX|BIB)', s, re.I) or not s.strip('% \t'):
                out += s
                continue
            n += 1
            if not line.strip():
                pos = drop_line(pos)
            elif line[-1] in ' \t' and not line.rstrip().endswith('\\'):
                out = out.rstrip(' \t')
            else:
                out += '%'
        else:
            out += s
    return out + text[pos:], n, notes


def clean_bib(text):
    """只留条目本身；条目外的文字、@comment 与被 % 注释的条目删去。"""
    out, pos, n = [], 0, 0
    for m in re.finditer(r'@\s*(\w+)\s*\{', text):
        if m.start() < pos:
            continue
        depth, i = 1, m.end()
        while i < len(text) and depth:
            depth += {'{': 1, '}': -1}.get(text[i], 0) if text[i - 1] != '\\' else 0
            i += 1
        if depth:
            return text, 0, ['有括号不配对的条目，整个文件未清理']
        n += bool(text[pos:m.start()].strip())
        pos = i
        if m[1].lower() == 'comment' or '%' in text[text.rfind('\n', 0, m.start()) + 1:m.start()]:
            n += 1
        else:
            out.append(text[m.start():i])
    if not out:
        return text, 0, ['没有识别到条目，未清理']
    n += bool(text[pos:].strip())
    private = sorted({f.lower() for f in re.findall(r'[,\n]\s*(file|annote|annotation|owner)\s*=', text, re.I)})
    notes = ['条目含 ' + '、'.join(private) + ' 字段，看有没有本机路径或个人笔记'] if private else []
    return '\n\n'.join(out) + '\n', n, notes


def collect(main, fls):
    """返回 (包内文件的相对路径集合, 目录外的文件)。"""
    root, files, outside = main.parent, {main.name}, set()
    lines = fls.read_text(encoding='utf-8', errors='replace').splitlines()
    cwd = Path(next((l[4:] for l in lines if l.startswith('PWD ')), root))
    for l in lines:
        if not l.startswith('INPUT '):
            continue
        p = Path(l[6:])
        given_relative = not p.is_absolute()
        p = (cwd / p).resolve()
        if p.suffix.lower() in SKIP or p.name.endswith('.run.xml') or not p.is_file():
            continue
        if p.is_relative_to(root):
            files.add(p.relative_to(root).as_posix())
        elif given_relative and p.suffix != '.bbl':
            outside.add(str(p))
    for f in [f for f in files if f.endswith('.tex')]:
        t = re.sub(r'(?<!\\)%.*', '', (root / f).read_text(encoding='utf-8-sig'))
        for cmd, names in re.findall(r'\\(bibliography|addbibresource|bibliographystyle)(?:\[[^\]]*\])?\{([^}]*)\}', t):
            for name in names.split(','):
                name = name.strip()
                ext = '.bst' if cmd == 'bibliographystyle' else '.bib'
                p = (root / (name if name.endswith(ext) else name + ext)).resolve()
                if p.is_file() and p.is_relative_to(root):
                    files.add(p.relative_to(root).as_posix())
                elif p.is_file():
                    outside.add(str(p))
    bbl = fls.with_suffix('.bbl')
    return files, outside, bbl if bbl.is_file() else None


def build(folder, main, engine):
    """在临时副本里编译，返回 PDF 的逐页文字与位置；失败时返回 None。"""
    import pymupdf
    with tempfile.TemporaryDirectory() as t:
        work = Path(t) / 'b'
        shutil.copytree(folder, work)
        for _ in range(3):
            r = subprocess.run([engine, '-interaction=nonstopmode', main], cwd=work, stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        pdf = work / Path(main).with_suffix('.pdf').name
        if not pdf.is_file():
            print(r.stdout.decode('utf-8', 'replace')[-1500:])
            return None
        with pymupdf.open(pdf) as d:
            return [[(w[4], *(round(v, 1) for v in w[:4])) for w in p.get_text('words')] for p in d]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('main')
    ap.add_argument('--out', required=True)
    ap.add_argument('--zip', action='store_true', help='核对通过后在输出目录旁生成同名 .zip')
    ap.add_argument('--fls')
    ap.add_argument('--also', nargs='*', default=[])
    ap.add_argument('--no-build', action='store_true')
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    main_tex, out = Path(a.main).resolve(), Path(a.out).resolve()
    root, fls = main_tex.parent, Path(a.fls).resolve() if a.fls else main_tex.with_suffix('.fls')
    if not main_tex.is_file():
        sys.exit(f'找不到主文件：{main_tex}')
    if not fls.is_file():
        sys.exit(f'找不到编译记录 {fls}：先用 latexmk 编译，或编译时加 -recorder；在别处编译的用 --fls 指定')
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        sys.exit(f'输出目录不是空目录：{out}')

    files, outside, bbl = collect(main_tex, fls)
    also = {Path(p).as_posix() for p in a.also}
    if missing := also - files:
        sys.exit('--also 指定的文件不在编译用到的文件里：' + '、'.join(sorted(missing)))
    stale = [f for f in files if f.endswith('.tex') and (root / f).stat().st_mtime > fls.stat().st_mtime]
    if stale:
        sys.exit('以下文件在上次编译之后改过，请先重新编译：' + '、'.join(sorted(stale)))

    with tempfile.TemporaryDirectory() as t:
        raw = Path(t) / 'raw'
        for f in sorted(files):
            src, dst = root / f, out / f
            for d in (dst, raw / f):
                d.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, d)
            is_bib = f.endswith('.bib')
            if not (f.endswith(('.tex', '.tikz', '.pgf')) or is_bib or f in also):
                continue
            data = src.read_bytes()
            try:
                text = data.decode('utf-8-sig')
            except UnicodeDecodeError:
                print(f'{f}：不是 UTF-8，未清理')
                continue
            crlf = '\r\n' in text
            new, n, notes = (clean_bib if is_bib else clean_tex)(text.replace('\r\n', '\n'))
            dst.write_bytes((new.replace('\n', '\r\n') if crlf else new).encode('utf-8'))
            print(f'{f}：删除 {n} 处' + ''.join(f'\n  {x}' for x in notes))
            if not is_bib and (left := sorted(set(LEFT.findall(new)))):
                print('  正文里还有待办标记：' + '、'.join(left))
        if bbl:  # 书目已生成，编译不必再跑 BibTeX
            for d in (out, raw):
                shutil.copy2(bbl, d / main_tex.with_suffix('.bbl').name)
        for f in sorted(outside):
            print(f'在稿件目录之外，未收入：{f}')
        styles = sorted(f for f in files if f.endswith(('.sty', '.cls')) and f not in also)
        if styles:
            print('原样复制的宏包与文档类（自写的用 --also 清理）：' + '、'.join(styles))

        ok = True
        if a.no_build:
            print('未编译核对')
        else:
            log = fls.with_suffix('.log')
            head = log.read_text(encoding='utf-8', errors='replace')[:200] if log.is_file() else ''
            engine = 'xelatex' if 'XeTeX' in head else 'lualatex' if 'LuaHBTeX' in head or 'LuaTeX' in head else 'pdflatex'
            with ThreadPoolExecutor(2) as ex:
                before, after = ex.map(lambda d: build(d, main_tex.name, engine), (raw, out))
            if before is None or after is None:
                print(f'核对未通过：{"原文件" if before is None else "清理后的文件"}在干净目录里编译失败（{engine}）')
                ok = False
            elif diff := [i + 1 for i in range(max(len(before), len(after))) if before[i:i + 1] != after[i:i + 1]]:
                print(f'核对未通过：版面有差异的页 {diff}（原 {len(before)} 页，清理后 {len(after)} 页）')
                ok = False
            else:
                print(f'核对通过：{engine} 编译，{len(after)} 页的文字与位置同清理前一致')
    if ok and a.zip:
        dest = out.with_name(out.name + '.zip')
        if dest.exists():
            sys.exit(f'压缩包已存在，未覆盖：{dest}')
        with zipfile.ZipFile(dest, 'w', zipfile.ZIP_DEFLATED) as z:
            for p in sorted(out.rglob('*')):
                if p.is_file():
                    z.write(p, p.relative_to(out).as_posix())
        print(f'已打包：{dest}')
    print(f'输出：{out}')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
