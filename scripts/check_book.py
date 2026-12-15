#!/usr/bin/env python3
"""检查书稿结构和 Markdown 内联链接；不联网、不执行网络实验。"""

from collections import Counter
import os
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {'.git', '.cache', '.venv', 'build', 'dist', 'downloads',
             'vendor', 'node_modules', 'tmp', '__pycache__'}
CHAPTER_ENTRY = re.compile(r'^  - \[(第 (\d+) 章 .+)\]\(([^)]+)\)$')
PART_ENTRY = re.compile(r'^- \[(第[一二三四五六七]篇：.+)\]\((part\d{2}-[^/]+)/README\.md\)$')
INLINE_LINK = re.compile(r'!?\[[^\]\n]*\]\(([^)\n]+)\)')
FENCED_BLOCK = re.compile(r'^(`{3,}|~{3,})[^\n]*\n.*?^\1[ \t]*$', re.M | re.S)
CHAPTER_STATES = {
    'V0.2 知识笔记初稿。': 'V0.2 初稿',
    'V0.3 技术原理已完善。': 'V0.3 技术原理已完善',
}


def markdown_files():
    # 在遍历前剪枝，避免扫描本地内核树和网站依赖。
    for folder, dirs, files in os.walk(ROOT):
        dirs[:] = sorted(set(dirs) - SKIP_DIRS)
        for name in sorted(files):
            if name.endswith('.md'):
                yield Path(folder) / name


def check_navigation(chapters, documents, errors):
    for index, path in enumerate(chapters):
        expected = {'全书目录': ROOT / 'SUMMARY.md', '本篇说明': path.parent / 'README.md'}
        if index > 0:
            expected['上一章'] = chapters[index - 1]
        if index + 1 < len(chapters):
            expected['下一章'] = chapters[index + 1]
        footer = documents.get(path, '').rstrip().rsplit('\n', 1)[-1]
        links = re.findall(r'\[(全书目录|本篇说明|上一章|下一章)\]\(([^)]+)\)', footer)
        actual = {label: (path.parent / target).resolve() for label, target in links}
        if len(links) != len(expected) or actual != expected:
            errors.append(f'{path.name}: 章末导航缺失、重复或与 SUMMARY.md 章序不一致')


def main():
    errors = []
    documents = {}
    for path in markdown_files():
        relative = path.relative_to(ROOT)
        try:
            raw = path.read_bytes()
            text = raw.decode('utf-8')
        except (OSError, UnicodeDecodeError) as exc:
            errors.append(f'{relative}: 无法读取 UTF-8 文本：{exc}')
            continue
        if not raw.endswith(b'\n') or b'\r' in raw:
            errors.append(f'{relative}: 需要 LF 换行及文件末尾换行')
        prose = FENCED_BLOCK.sub('', text)
        documents[path] = prose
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
    counts = Counter()
    for line in summary.splitlines():
        part = PART_ENTRY.fullmatch(line)
        if part:
            label, active_part = part.groups()
            part_dirs.append(active_part)
            intro = documents.get(ROOT / active_part / 'README.md', '')
            if re.findall(r'^# (.+)$', intro, re.M) != [label]:
                errors.append(f'{active_part}/README.md: 篇标题与 SUMMARY.md 不一致或不唯一')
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
        headings = re.findall(r'^# (.+)$', text, re.M)
        if headings != [label]:
            errors.append(f'{target}: 章节 H1 与 SUMMARY.md 不一致或不唯一')
        levels = [0] + [len(h) for h in re.findall(r'^(#{1,6}) .+$', text, re.M)]
        if 2 not in levels or any(b > a + 1 for a, b in zip(levels, levels[1:])):
            errors.append(f'{target}: 缺少正文二级标题或标题跳级')
        states = re.findall(r'^> 状态：(.*)$', text, re.M)
        if len(states) != 1:
            errors.append(f'{target}: 需要唯一的状态行')
        elif states[0] not in CHAPTER_STATES:
            errors.append(f'{target}: 不允许占位或未知章节状态：{states[0]}')
        else:
            counts[states[0]] += 1

    if not numbers or numbers != list(range(1, len(numbers) + 1)):
        errors.append('SUMMARY.md: 章号必须从 1 开始且连续、唯一')
    if len(set(chapters)) != len(chapters):
        errors.append('SUMMARY.md: 存在重复章节路径')
    actual_dirs = {path.name for path in ROOT.glob('part[0-9][0-9]-*') if path.is_dir()}
    if len(part_dirs) != 7 or part_dirs != sorted(actual_dirs):
        errors.append('SUMMARY.md: 七篇条目应按篇号排列且与实际目录一致')
    actual_chapters = {path.resolve() for folder in actual_dirs
                       for path in (ROOT / folder).glob('*.md')
                       if path.name != 'README.md'}
    if actual_chapters != set(chapters):
        errors.append('SUMMARY.md: 存在未列入目录的章节文件，或目录条目缺少文件')
    check_navigation(chapters, documents, errors)

    if errors:
        for error in errors:
            print(f'错误：{error}', file=sys.stderr)
        return 1
    progress = '、'.join(f'{counts[state]} 章 {name}' for state, name in CHAPTER_STATES.items())
    print(f'检查通过：{len(part_dirs)} 篇、{len(chapters)} 章，{progress}；'
          f'已检查 {len(documents)} 个 Markdown 文件及其内联相对链接目标。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
