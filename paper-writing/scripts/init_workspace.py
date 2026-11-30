"""建立论文工作区：只补建缺失的文件与目录，从不覆盖已有文件。

用法：
    python init_workspace.py <源文件目录> [--repo 仓库根目录] [--docs docs] [--dry-run]

- 在 <源文件目录> 下补建 docs/（storyline、glossary、notation、evidence、todo、changelog、reviews/）、
  figures/README.md（图件登记）、references/、surveys/、legacy/；refs.bib 不存在时建空文件。
- 在 --repo 指定的目录（默认为源文件目录的上一级）由模板 assets/workspace/CLAUDE.template.md 补建 CLAUDE.md。
- --dry-run 只列出将要新建的文件。
"""
import argparse
import shutil
import sys
from pathlib import Path

TPL = Path(__file__).resolve().parent.parent / 'assets' / 'workspace'


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('src')
    ap.add_argument('--repo')
    ap.add_argument('--docs', default='docs')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    src = Path(a.src).resolve()
    repo = Path(a.repo).resolve() if a.repo else src.parent

    plan = []
    for f in sorted((TPL / 'docs').rglob('*')):
        if f.is_file():
            plan.append((f, src / a.docs / f.relative_to(TPL / 'docs')))
    plan.append((TPL / 'figures' / 'README.md', src / 'figures' / 'README.md'))
    plan.append((TPL / 'CLAUDE.template.md', repo / 'CLAUDE.md'))
    dirs = [src / 'references', src / 'surveys', src / 'legacy']

    created, kept = [], []
    for s, d in plan:
        if d.exists():
            kept.append(d)
            continue
        created.append(d)
        if not a.dry_run:
            d.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(s, d)
    for d in dirs:
        if not d.exists():
            created.append(d)
            if not a.dry_run:
                d.mkdir(parents=True)
    bib = src / 'refs.bib'
    if not bib.exists():
        created.append(bib)
        if not a.dry_run:
            bib.write_text('', encoding='utf-8')

    tag = '将新建' if a.dry_run else '已新建'
    print(f'{tag}（{len(created)}）：')
    for c in created:
        print('  ', c)
    print(f'已存在、未改动（{len(kept)}）：')
    for k in kept:
        print('  ', k)


if __name__ == '__main__':
    main()
