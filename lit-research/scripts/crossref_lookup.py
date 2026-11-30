"""按 DOI 或题名查询 Crossref，输出核实用的元数据与 BibTeX；也可逐条核查现有书目。

用法：
    python crossref_lookup.py 10.1109/TRO.2021.3075371                    # DOI：输出元数据与 BibTeX
    python crossref_lookup.py "On provably safe and live ..." [--author 姓] [--year 年]
                                                                         # 题名：列出最接近的 5 条候选
    python crossref_lookup.py --bib refs.bib [--keys 键1,键2] [--missing-doi]
                                                                         # 核查书目：逐条与 Crossref 比对
    python crossref_lookup.py <DOI或题名> --json                          # 输出原始 JSON
    python crossref_lookup.py "<题名或关键词>" --abstract [--rows 10]      # 候选附摘要，用于按摘要初筛

- Crossref 元数据是书目字段的依据；题名检索只给候选，须人工确认是同一篇后再按 DOI 查一次。
- 题名检索只取正式文献类型，排除补充材料、审稿意见等组件条目（DOI 常带 /mm1、/v1/review1 之类后缀）。
- 核查书目：有 DOI 的比对年、卷、期、页与题名（期刊年取纸本出版年）；无 DOI 的按题名、第一作者与年份给候选，
  并标出题名相似度与卷页是否吻合。不注册 DOI 的会议（NeurIPS、ICLR、ICML 等）查不到属正常，改按 DBLP 或出版方页面核。
- 撤稿与更正：按 DOI 查询和核查书目时，列出 Crossref 记录中指向该文献的撤稿（retraction）、更正（correction、erratum）
  等更新通知；没有通知不等于没有问题，出版方未向 Crossref 登记的查不到。
- 设环境变量 CROSSREF_MAILTO=<邮箱> 时进入 Crossref 的 polite pool，响应更稳定。
"""
import argparse
import difflib
import json
import os
import re
import sys
import time
import unicodedata
import warnings

warnings.filterwarnings('ignore', module='requests')
import requests  # noqa: E402

API = 'https://api.crossref.org/works'
MAILTO = os.environ.get('CROSSREF_MAILTO', '')
HEADERS = {'User-Agent': 'lit-research-skill/1.1 (bibliographic verification' + (f'; mailto:{MAILTO}' if MAILTO else '') + ')'}
DOI_RE = re.compile(r'^(?:https?://(?:dx\.)?doi\.org/)?(10\.\d{4,9}/\S+)$', re.I)
TYPES = ['journal-article', 'proceedings-article', 'book-chapter', 'book', 'monograph', 'edited-book',
         'posted-content', 'report', 'standard', 'dissertation', 'reference-entry']


def year_of(item):
    """期刊年取纸本出版年；没有纸本日期的取 issued。"""
    for k in ('published-print', 'issued', 'published-online'):
        y = (item.get(k, {}).get('date-parts') or [[None]])[0][0]
        if y:
            return y
    return None


def abstract_of(item, limit=None):
    """Crossref 记录中的摘要（JATS 标记去掉）；出版方未登记摘要的为空。"""
    t = re.sub(r'<[^>]+>', ' ', item.get('abstract') or '')
    t = re.sub(r'\s+', ' ', t).strip()
    t = re.sub(r'^(abstract|摘要)[:：.\s]*', '', t, flags=re.I)
    return t[:limit] + '…' if limit and len(t) > limit else t


def summary(item):
    authors = '; '.join(f"{a.get('family', '')}, {a.get('given', '')}".strip(', ') for a in item.get('author', []))
    return {
        'DOI': item.get('DOI'),
        'type': item.get('type'),
        'title': ' '.join(item.get('title', [''])),
        'authors': authors,
        'container': ' '.join(item.get('container-title', [''])),
        'volume': item.get('volume'),
        'issue': item.get('issue'),
        'page': item.get('page') or item.get('article-number'),
        'issued': item.get('issued', {}).get('date-parts', [[None]])[0],
        'published-print': item.get('published-print', {}).get('date-parts', [[None]])[0],
        'published-online': item.get('published-online', {}).get('date-parts', [[None]])[0],
        'publisher': item.get('publisher'),
        'abstract': abstract_of(item),
    }


def get_doi(doi):
    r = requests.get(f'{API}/{doi}', headers=HEADERS, timeout=30)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    item = r.json()['message']
    if not isinstance(item, dict):
        raise ValueError('Crossref 未返回文献记录')
    return item


def work_items(response):
    items = response.json()['message']['items']
    if not isinstance(items, list) or not all(isinstance(it, dict) for it in items):
        raise ValueError('Crossref 未返回文献列表')
    return items


def notices(item):
    """指向该文献的更新通知（撤稿、更正等）：先读记录自带的 updated-by，没有再按 updates 过滤器反查。"""
    def fmt(typ, date, doi):
        d = '-'.join(str(x) for x in ((date or {}).get('date-parts') or [[]])[0])
        return f'{typ or "update"}（{d or "日期不详"}，通知 DOI {doi}）'

    try:
        out = [fmt(u.get('type') or u.get('label'), u.get('updated'), u.get('DOI')) for u in item.get('updated-by') or []]
        if out:
            return out
        if not item.get('DOI'):
            return None
        r = requests.get(API, params=[('filter', f"updates:{item['DOI']}"), ('rows', 10)], headers=HEADERS, timeout=30)
        r.raise_for_status()
        for n in work_items(r):
            for u in n.get('update-to') or []:
                if (u.get('DOI') or '').lower() == item['DOI'].lower():
                    out.append(fmt(u.get('type') or u.get('label'), u.get('updated'), n.get('DOI')))
    except (requests.RequestException, ValueError, KeyError, TypeError, AttributeError):
        return None
    return out


def print_notices(item, batch=False):
    ns = notices(item)
    if batch and ns:
        for n in ns:
            print(f'  ! 更新通知：{n}')
    else:
        prefix = '  更新通知：' if batch else '\n更新通知（撤稿、更正）：'
        status = '查询失败，未核实' if ns is None else 'Crossref 未查到已登记通知'
        print(prefix + ('\n  - ' + '\n  - '.join(ns) if ns else status))
    return ns is not None


def search(title, author=None, year=None, rows=5):
    params = [('query.bibliographic', title), ('rows', rows)]
    if author:
        params.append(('query.author', author))
    flt = [f'type:{t}' for t in TYPES]
    if year:
        flt += [f'from-pub-date:{int(year) - 1}', f'until-pub-date:{int(year) + 1}']
    params.append(('filter', ','.join(flt)))
    if MAILTO:
        params.append(('mailto', MAILTO))
    r = requests.get(API, params=params, headers=HEADERS, timeout=30)
    r.raise_for_status()
    return work_items(r)


def by_doi(doi, raw=False):
    item = get_doi(doi)
    if item is None:
        print(f'Crossref 中没有该 DOI：{doi}（可能是 DataCite 等其他注册机构，或 DOI 有误）', file=sys.stderr)
        return 1
    print(json.dumps(item if raw else summary(item), ensure_ascii=False, indent=1, allow_nan=False))
    if raw:
        return 0
    checked = print_notices(item)
    b = requests.get(f'https://doi.org/{doi}', headers={**HEADERS, 'Accept': 'application/x-bibtex'}, timeout=30)
    b.raise_for_status()
    print('\n' + b.text.strip())
    print('\n注意：期刊年按 published-print（纸本出版）取，在线优先出版年不同时以纸本为准。')
    return 0 if checked else 1


def by_title(title, author=None, year=None, raw=False, abstract=False, rows=5):
    items = search(title, author, year, rows=rows)
    if raw:
        print(json.dumps(items, ensure_ascii=False, indent=1))
        return 0
    for i, it in enumerate(items, 1):
        s = summary(it)
        print(f"[{i}] score={it.get('score', 0):.1f}  {s['title']}\n    {s['authors'][:120]}\n"
              f"    {s['container']} {year_of(it)}  {s['volume'] or ''}({s['issue'] or ''}) {s['page'] or ''}  DOI {s['DOI']}")
        if abstract:
            print('    摘要：' + (abstract_of(it, 900) or '（Crossref 无摘要，到出版方页面或 Google Scholar 看）'))
    print('\n题名检索只给候选；确认是同一篇后，再用 DOI 查询取元数据。')
    return 0


# ---------------- 核查书目 ----------------

def bib_entries(path):
    with open(path, encoding='utf-8-sig') as src:
        text = src.read()
    out = {}
    header = re.compile(r'%[^\n]*|@(\w+)\s*([({])')
    pos = 0
    while m := header.search(text, pos):
        start = pos = m.end()
        if not m[1]:  # 条目外的注释行
            continue
        end = '}' if m[2] == '{' else ')'
        parts, depth, quoted = [], 0, False
        # 只有字段值之外的逗号和结束符才分隔字段、终止条目。
        while pos < len(text):
            ch = text[pos]
            if ch == '\\':
                pos += 2
                continue
            if ch == '{':
                depth += 1
            elif ch == '}' and depth:
                depth -= 1
            elif not depth:
                if ch == '%' and not quoted and not text[start:pos].strip():
                    newline = text.find('\n', pos)
                    start = pos = newline + 1 if newline >= 0 else len(text)
                    continue
                if ch == '"':
                    quoted = not quoted
                elif not quoted and ch in (',', end):
                    parts.append(text[start:pos].strip())
                    start = pos + 1
                    if ch == end:
                        pos += 1
                        break
            pos += 1
        else:
            raise ValueError(f'BibTeX 条目未闭合（位置 {m.start()}）')
        if m[1].lower() in ('comment', 'preamble', 'string') or len(parts) < 2:
            continue
        fields = {}
        for part in parts[1:]:
            name, eq, value = part.partition('=')
            if eq:
                value = value.strip()
                if (value[:1], value[-1:]) in (('{', '}'), ('"', '"')):
                    value = value[1:-1]
                fields[name.strip().lower()] = re.sub(r'\s+', ' ', value).strip()
        out[parts[0]] = (m[1].lower(), fields)
    return out


def norm(s):
    s = unicodedata.normalize('NFKC', re.sub(r'\\[a-zA-Z]+', '', s or '')).casefold()
    return ''.join(c for c in s if c.isalnum() or unicodedata.category(c).startswith('M'))


def title_similarity(fields, item):
    a, b = norm(fields.get('title')), norm(' '.join(item.get('title') or []))
    return difflib.SequenceMatcher(None, a, b).ratio() if a and b else 0.0


def pages(s):
    return re.sub(r'[-–—]+', '-', (s or '').replace(' ', ''))


def compare(fields, item):
    diff = []
    pairs = [('year', str(year_of(item) or '')), ('volume', item.get('volume') or ''),
             ('number', item.get('issue') or ''), ('pages', item.get('page') or item.get('article-number') or '')]
    for name, cr in pairs:
        mine = fields.get(name, '')
        a, b = (pages(mine), pages(cr)) if name == 'pages' else (mine, cr)
        if cr and a != b:
            diff.append(f'{name}: bib「{mine or "（空）"}」 Crossref「{cr}」')
    if title_similarity(fields, item) < 0.9:
        diff.append(f"title: Crossref「{' '.join(item.get('title') or [])[:80]}」")
    return diff


def check_bib(path, keys=None, missing_only=False):
    ents = bib_entries(path)
    failed = False
    for k in sorted(set(keys or []) - set(ents)):
        print(f'## {k}：书目中没有该键')
    for k in [k for k in (keys or ents) if k in ents]:
        typ, f = ents[k]
        doi = f.get('doi', '')
        if missing_only and doi:
            continue
        if typ in ('patent', 'misc', 'standard', 'online') and not doi:
            print(f'## {k}（{typ}）：专利、标准、网页等按官方发布页或编号核实，跳过')
            continue
        try:
            if doi:
                item = get_doi(doi)
            else:
                au = f.get('author', '')
                first = re.split(r' and ', au)[0].split(',')[0].strip().split(' ')[-1] if au else None
                items = search(f.get('title', ''), first, f.get('year'), rows=3)
        except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
            print(f'## {k}：Crossref 查询失败，未核实（{exc}）')
            failed = True
            continue
        if doi:
            if item is None:
                print(f'## {k}：DOI {doi} 在 Crossref 中不存在')
                failed = True
            else:
                d = compare(f, item)
                print(f'## {k}：' + ('一致' if not d else '不一致\n  - ' + '\n  - '.join(d)))
                if not print_notices(item, batch=True):
                    failed = True
        else:
            print(f'## {k}：无 DOI，候选（须人工确认）')
            if not items:
                print('  - 无候选；不注册 DOI 的会议改按 DBLP 或出版方页面核')
            for it in items:
                ratio = title_similarity(f, it)
                d = [x for x in compare(f, it) if not x.startswith('title')]
                print(f"  - 相似度 {ratio:.2f}  DOI {it.get('DOI')}  {' '.join(it.get('title', ['']))[:70]}"
                      f"  {year_of(it)} {it.get('volume') or ''} {it.get('page') or ''}"
                      + ('  ［卷页年吻合］' if not d else f'  ［差异：{"；".join(d)}］'))
        time.sleep(0.3)
    return int(failed)


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('query', nargs='*')
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--author')
    ap.add_argument('--year')
    ap.add_argument('--bib')
    ap.add_argument('--keys')
    ap.add_argument('--missing-doi', action='store_true')
    ap.add_argument('--abstract', action='store_true')
    ap.add_argument('--rows', type=int, default=5)
    a = ap.parse_args(argv)
    if a.bib:
        keys = [k.strip() for k in a.keys.split(',')] if a.keys else None
        try:
            return check_bib(a.bib, keys, a.missing_doi)
        except (OSError, ValueError) as exc:
            print(f'书目核查失败：{exc}', file=sys.stderr)
            return 1
    q = ' '.join(a.query).strip()
    if not q:
        ap.print_help()
        return 0
    m = DOI_RE.match(q)
    try:
        return by_doi(m.group(1), a.json) if m else by_title(q, a.author, a.year, a.json, a.abstract, a.rows)
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        print(f'查询失败：{exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.exit(main(sys.argv[1:]))
