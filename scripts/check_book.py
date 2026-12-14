#!/usr/bin/env python3
"""检查书稿结构和 Markdown 内联链接；不联网、不执行网络实验。"""

from pathlib import Path
import re
import sys
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {'.git', '.cache', '.venv', 'build', 'dist', 'downloads',
             'vendor', 'node_modules', 'tmp', '__pycache__'}
CHAPTER_ENTRY = re.compile(r'^  - \[(第 (\d+) 章 .+)\]\(([^)]+)\)$')
PART_ENTRY = re.compile(r'^- \[第[一二三四五六七]篇：.+\]\((part\d{2}-[^/]+)/README\.md\)$')
INLINE_LINK = re.compile(r'!?\[[^\]\n]*\]\(([^)\n]+)\)')
FENCED_BLOCK = re.compile(r'^```[^\n]*\n.*?^```[ \t]*$', re.M | re.S)


def main():
    errors = []
    documents = {}
    for path in sorted(ROOT.rglob('*.md')):
        relative = path.relative_to(ROOT)
        if any(part in SKIP_DIRS for part in relative.parts[:-1]):
            continue
        try:
            raw = path.read_bytes()
            text = raw.decode('utf-8')
        except (OSError, UnicodeDecodeError) as exc:
            errors.append(f'{relative}: 无法读取 UTF-8 文本：{exc}')
            continue
        documents[path] = text
        if not raw.endswith(b'\n') or b'\r' in raw:
            errors.append(f'{relative}: 需要 LF 换行及文件末尾换行')
        prose = FENCED_BLOCK.sub('', text)
        for match in INLINE_LINK.finditer(prose):
            target = match.group(1).strip()
            if target.startswith('<') and target.endswith('>'):
                target = target[1:-1]
            parsed = urlsplit(target)
            if parsed.scheme or parsed.netloc or not parsed.path:
                continue
            if parsed.path.startswith('/'):
                errors.append(f'{relative}: 仓库内链接应使用相对路径：{target}')
                continue
            destination = (path.parent / unquote(parsed.path)).resolve()
            try:
                destination.relative_to(ROOT)
            except ValueError:
                errors.append(f'{relative}: 链接超出仓库：{target}')
                continue
            if not destination.exists():
                errors.append(f'{relative}: 链接目标不存在：{target}')

    summary = documents.get(ROOT / 'SUMMARY.md', '')
    if not summary:
        errors.append('缺少 SUMMARY.md 或目录为空')
    numbers = []
    chapters = []
    part_dirs = []
    active_part = None
    drafts = 0
    for line in summary.splitlines():
        part = PART_ENTRY.fullmatch(line)
        if part:
            active_part = part.group(1)
            part_dirs.append(active_part)
            continue
        entry = CHAPTER_ENTRY.fullmatch(line)
        if not entry:
            if '章 ' in line and line.lstrip().startswith('- [第 '):
                errors.append(f'SUMMARY.md: 无法解析章节条目：{line}')
            continue
        label, number, target = entry.groups()
        numbers.append(int(number))
        path = (ROOT / target).resolve()
        chapters.append(path)
        if Path(target).parent.as_posix() != active_part:
            errors.append(f'{target}: 章节不在所属篇目录下')
        filename = re.fullmatch(r'([0-9]+)-([a-z0-9]+(?:-[a-z0-9]+)*)\.md', Path(target).name)
        if filename is None or filename.group(1) != f'{int(number):02d}':
            errors.append(f'{target}: 章节文件名应为 {int(number):02d}-英文主题名.md')
        text = documents.get(path, '')
        headings = re.findall(r'^# (.+)$', FENCED_BLOCK.sub('', text), re.M)
        if headings != [label]:
            errors.append(f'{target}: 章节 H1 与 SUMMARY.md 不一致或不唯一')
        states = re.findall(r'^> 状态：(.+)$', text, re.M)
        if len(states) != 1:
            errors.append(f'{target}: 需要唯一的状态行')
        elif states[0] == 'V0.2 知识笔记初稿。':
            drafts += 1
        elif states[0] != '待编写（目录占位）。':
            errors.append(f'{target}: 未识别的 V0.2 章节状态：{states[0]}')

    if not numbers or numbers != list(range(1, len(numbers) + 1)):
        errors.append('SUMMARY.md: 章号必须从 1 开始且连续、唯一')
    if len(set(chapters)) != len(chapters):
        errors.append('SUMMARY.md: 存在重复章节路径')
    actual_dirs = {path.name for path in ROOT.glob('part[0-9][0-9]-*') if path.is_dir()}
    if len(part_dirs) != len(set(part_dirs)) or set(part_dirs) != actual_dirs:
        errors.append('SUMMARY.md: 篇级条目与实际目录不一致或重复')
    actual_chapters = {path.resolve() for folder in actual_dirs
                       for path in (ROOT / folder).glob('*.md')
                       if path.name != 'README.md'}
    if actual_chapters != set(chapters):
        errors.append('SUMMARY.md: 存在未列入目录的章节文件，或目录条目缺少文件')

    if errors:
        for error in errors:
            print(f'错误：{error}', file=sys.stderr)
        return 1
    print(f'检查通过：{len(part_dirs)} 篇、{len(chapters)} 章，'
          f'{drafts} 章 V0.2 初稿、{len(chapters) - drafts} 章占位；'
          f'已检查 {len(documents)} 个 Markdown 文件及其内联相对链接目标。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
