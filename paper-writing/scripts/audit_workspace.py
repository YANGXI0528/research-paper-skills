"""诊断论文工作区：哪些齐全、哪些只是空模板、哪些缺失，以及工作区之外疑似承担同一职责的文件。只读，不改任何文件。

用法：
    python audit_workspace.py <源文件目录> [--repo 仓库根目录] [--docs docs]

输出三类结论：
    完整   —— 工作区齐全且已填写，跳过整理，直接按工作区写作；
    缺失   —— 没有工作区，征得用户同意后用 init_workspace.py 新建；
    部分   —— 有一部分或另有同职责文件，按报告给出整理方案，经用户同意后执行。
"""
import argparse
import re
import sys
from pathlib import Path

TPL = Path(__file__).resolve().parent.parent / 'assets' / 'workspace'

# 工作区文件 → 职责，及工作区之外常见的同职责文件名
ROLES = [
    ('CLAUDE.md', '工作方式', r'^(AGENTS|GEMINI|CODEX|COPILOT)\.md$|^\.cursorrules$|^(工作规则|写作规范|规范)\.md$'),
    ('docs/storyline.md', '主线与逻辑', r'storyline|outline|提纲|大纲|主线|框架|plan\.md$|思路'),
    ('docs/glossary.md', '术语表', r'glossary|terms?\.md$|terminology|术语'),
    ('docs/notation.md', '符号表', r'notation|nomenclature|symbols?\.md$|符号'),
    ('docs/evidence.md', '依据台账', r'evidence|依据|核查|核实|fact'),
    ('docs/todo.md', '待办', r'todo|待办|to-do|tasks?\.md$'),
    ('docs/changelog.md', '更新记录', r'changelog|changes\.md$|修改记录|更新记录|版本记录|history\.md$'),
    ('docs/reviews/', '意见台账', r'review|rebuttal|response|审稿|意见|评审|回复'),
    ('figures/README.md', '图件登记', r'图清单|图件|figure.?list|figures?\.md$'),
    ('docs/submission.md', '投稿台账', r'submission|投稿|cover.?letter|journal.?req|author.?guide'),
]
SKIP_DIRS = {'.git', 'node_modules', '__pycache__', 'tmp', 'temp', '.venv', 'venv', '.playwright-mcp', '.codex-remote-attachments'}
ARCHIVE_RX = re.compile(r'^_?(legacy|archive|archives|backup|old|归档|旧稿)', re.I)  # 已归档的目录不再整理
DOC_EXT = {'.md', '.txt', '.docx', '.doc', '.pdf', '.org', '.rst'}  # 不含 .tex：章节源文件不是台账
RETIRED_RX = re.compile(r'停用|已废弃|deprecated|retired', re.I)


def template_only(path, tpl):
    """文件与模板相同，或去掉模板原文后几乎没有新增内容。"""
    if not path.exists() or not tpl.exists():
        return False
    a = path.read_text(encoding='utf-8', errors='ignore')
    b = tpl.read_text(encoding='utf-8', errors='ignore')
    if a.strip() == b.strip():
        return True
    extra = set(l.strip() for l in a.splitlines() if l.strip()) - set(l.strip() for l in b.splitlines())
    extra = [l for l in extra if not re.fullmatch(r'[|\-\s:]+', l)]
    return len(extra) < 3


def walk(root, inside, recursive=True):
    for p in (root.rglob('*') if recursive else root.glob('*')):
        if any(part in SKIP_DIRS or ARCHIVE_RX.match(part) for part in p.relative_to(root).parts[:-1]):
            continue
        if any(p == q or q in p.parents for q in inside):
            continue
        yield p


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('src')
    ap.add_argument('--repo')
    ap.add_argument('--docs', default='docs')
    a = ap.parse_args()
    src = Path(a.src).resolve()
    repo = Path(a.repo).resolve() if a.repo else src.parent
    docs = src / a.docs

    print(f'# 工作区诊断：{src}\n')
    rows, present, filled = [], 0, 0
    inside = [docs, src / 'references', src / 'surveys', src / 'legacy', src / 'figures', repo / 'CLAUDE.md']
    for rel, role, _ in ROLES:
        p = (repo / 'CLAUDE.md' if rel == 'CLAUDE.md' else
             src / a.docs / rel[len('docs/'):] if rel.startswith('docs/') else src / rel)
        tpl = TPL / {'CLAUDE.md': 'CLAUDE.template.md', 'docs/reviews/': 'docs/reviews/README.md'}.get(rel, rel)
        if rel.endswith('/'):
            ok = p.is_dir()
            n = len([f for f in p.glob('*') if f.name != 'README.md']) if ok else 0
            state = '缺失' if not ok else ('已建、无记录' if n == 0 else f'已填写（{n} 个文件）')
            fill = ok and n > 0
        else:
            ok = p.exists()
            empty = ok and template_only(p, tpl)
            state = '缺失' if not ok else ('仅模板，未填写' if empty else '已填写')
            fill = ok and not empty
        present += ok
        filled += fill
        rows.append((role, rel, state))
    print('## 工作区文件\n\n| 职责 | 文件 | 状态 |\n|---|---|---|')
    for r in rows:
        print(f'| {r[0]} | `{r[1]}` | {r[2]} |')

    # CLAUDE.md 是否含文档体系表
    cm = repo / 'CLAUDE.md'
    if cm.exists():
        t = cm.read_text(encoding='utf-8', errors='ignore')
        if '文档体系' not in t and 'docs/storyline' not in t:
            print('\n- CLAUDE.md 存在，但没有「文档体系」表：须补入，不覆盖原有规则。')

    # 书目与文献库
    bibs = [p for p in walk(src, [src / 'legacy']) if p.suffix.lower() == '.bib' and p.is_file()]
    print('\n## 书目与文献库\n')
    print(f'- .bib 文件 {len(bibs)} 个：' + '；'.join(str(b.relative_to(src)) for b in bibs[:10]))
    if len(bibs) > 1:
        print('  - 多个书目源：须合并为唯一的 refs.bib（按 DOI 与题名去重，冲突字段以 Crossref 为准），其余归档到 legacy/。')
    lib = src / 'references'
    if lib.is_dir():
        print(f'- references/：说明 {len(list(lib.glob("*.md")))} 份，全文 {len(list(lib.glob("*.pdf")))} 篇')
    else:
        print('- references/ 缺失')
    pdf_dirs = {}
    for p in walk(src, [lib, src / 'legacy']):
        if p.suffix.lower() == '.pdf' and p.parent != src and not re.search(r'fig|图', str(p.parent.relative_to(src)), re.I):
            pdf_dirs[p.parent] = pdf_dirs.get(p.parent, 0) + 1
    big = sorted(((n, d) for d, n in pdf_dirs.items() if n >= 3), reverse=True)[:8]
    if big:
        print('- 工作区外的 PDF 集中目录（可能是文献夹）：' + '；'.join(f'{d.relative_to(src)}（{n}）' for n, d in big))

    # 工作区外的同职责文件
    print('\n## 工作区之外疑似同职责的文件\n')
    found = 0
    for rel, role, rx in ROLES:
        hits = []
        # 仓库根目录只看顶层（避免扫进同一仓库里的其他稿件）；源文件目录递归
        for base, rec in ((repo, False), (src, True)):
            for p in walk(base, inside, rec):
                if not (p.is_file() and (p.suffix.lower() in DOC_EXT or p.name.startswith('.')) and re.search(rx, p.name, re.I)):
                    continue
                if p.suffix.lower() == '.pdf' and not re.search(r'[一-鿿]', p.name):
                    continue  # 英文 PDF 多为文献（题名含 Review 等），不当作台账
                if p.suffix.lower() in {'.md', '.txt'} and RETIRED_RX.search(p.read_text(encoding='utf-8', errors='ignore')[:600]):
                    continue  # 已标注停用的旧规则文件
                hits.append(p)
        hits = sorted(set(hits))[:12]
        if hits:
            found += len(hits)
            print(f'- {role}：' + '；'.join(str(h.relative_to(repo) if repo in h.parents else h) for h in hits))
    if not found:
        print('- 无')

    # 结论
    print('\n## 结论\n')
    if present == 0 and not found and len(bibs) <= 1:
        print('**缺失**：没有工作区。征得用户同意后运行 `init_workspace.py` 新建。')
    elif present == len(ROLES) and len(bibs) == 1 and lib.is_dir() and not found:
        todo = [r[1] for r in rows if r[2].startswith('仅模板') or r[2].startswith('已建、无记录')]
        print('**完整**：工作区齐全，跳过整理。' + (f'尚未填写：{"、".join(todo)}，写作中逐步填写。' if todo else ''))
    else:
        print('**部分**：按上面各节列出整理方案（每个现有文件 → 工作区中的去向：保留、合并、迁移、归档到 legacy/），'
              '交用户确认后执行；缺失的文件用 `init_workspace.py` 补建；仅有模板的文件在写作中逐步填写，不必一次补齐。')
    print('\n说明：同职责文件按文件名推测，须打开确认；本脚本只读，不改动任何文件。')


if __name__ == '__main__':
    main()
