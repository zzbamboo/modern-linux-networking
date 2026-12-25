#!/usr/bin/env python3
"""核对 SUMMARY.md 与 docs/ 的层级、编号、链接和一级标题。"""

from collections import Counter
from pathlib import Path
import re
import sys


ROOT = Path(__file__).resolve().parents[1]
ENTRY = re.compile(r'((?:  )*)- \[([^\]]+)\]\((docs/[a-z0-9/-]+(?:/README)?\.md)\)')


def main():
    files = {p.relative_to(ROOT) for p in (ROOT / 'docs').rglob('*.md') if p.is_file()}
    seen = set()
    errors = []
    counts = Counter()
    parents = [Path('docs')]
    lines = (ROOT / 'SUMMARY.md').read_text(encoding='utf-8').splitlines()

    for line_no, line in enumerate(lines, 1):
        if not line.strip() or line.startswith('# '):
            continue
        match = ENTRY.fullmatch(line.rstrip())
        if not match:
            errors.append(f'SUMMARY.md:{line_no} 请检查目录链接和缩进')
            continue

        indent, label, target = match.groups()
        depth = len(indent) // 2
        if depth >= len(parents):
            errors.append(f'SUMMARY.md:{line_no} 缺少上级目录或上级未使用 README.md')
            continue

        # 每个目录独立编号。只有 README.md 可以作为下一级的入口。
        parent = parents[depth]
        del parents[depth + 1:]
        counts[parent] += 1
        number = f'{counts[parent]:02d}'
        path = Path(target)
        if path.name == 'README.md':
            item = path.parent
            parents.append(item)
        else:
            item = path.with_suffix('')
            if depth == 0:
                errors.append(f'{target} 篇首页应使用 README.md')
        if item.parent != parent or not item.name.startswith(number + '-'):
            errors.append(f'{target} 应是 {parent}/ 下以 {number}- 开头的直接子项')

        if path in seen:
            errors.append(f'SUMMARY.md:{line_no} 重复链接 {target}')
            continue
        seen.add(path)
        if path not in files:
            errors.append(f'SUMMARY.md:{line_no} 找不到 {target}')
            continue

        title = label
        if depth:
            if not label.startswith(number + ' '):
                errors.append(f'SUMMARY.md:{line_no} 标题应以 {number} 和空格开头')
            title = label.partition(' ')[2]
        heading = re.search(r'^# (.+)$', (ROOT / path).read_text(encoding='utf-8'), re.M)
        if not heading or heading.group(1) != title:
            errors.append(f'{target} 的一级标题应为「{title}」')

    if not seen:
        errors.append('SUMMARY.md 缺少目录项')
    for path in sorted(files - seen):
        errors.append(f'{path} 未收录在 SUMMARY.md 中')
    if errors:
        print('\n'.join(errors), file=sys.stderr)
        return 1
    print(f'已核对 {counts[Path("docs")]} 篇、{len(files)} 个页面的编号、层级、目录链接和标题。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
