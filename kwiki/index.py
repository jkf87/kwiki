import datetime
from collections import defaultdict
from . import state
from .paths import pages, frontmatter
from .lint import CITE, LINK, profile, prose

START = '<!-- kwiki:index:start -->'
END = '<!-- kwiki:index:end -->'


def build(wiki):
    groups = defaultdict(list)
    prof = profile(wiki)
    roots = prof['root_files']
    for p in pages(wiki):
        relative = p.relative_to(wiki)
        if relative.as_posix() in roots or relative.as_posix() == '_index.md':
            continue
        rel = relative.with_suffix('').as_posix()
        text = p.read_text(encoding='utf-8')
        fm = frontmatter(text)
        description = fm.get('description') or fm.get('title', p.stem)
        count = len(CITE.findall(LINK.sub('', prose(text))))
        groups[str(relative.parent)].append('- [[' + rel + ']] — ' + description + ' · 출처 ' + str(count))
    lines = []
    for group, entries in sorted(groups.items()):
        lines += ['## ' + group, ''] + entries + ['']
    block = START + '\n' + '\n'.join(lines) + '\n' + END
    target = wiki / '_index.md'
    old = target.read_text(encoding='utf-8') if target.exists() else ''
    if START in old and END in old:
        before, rest = old.split(START, 1)
        _, after = rest.split(END, 1)
        new = before + block + after
    elif START in old or END in old:
        raise ValueError('index 표시 쌍이 불완전합니다')
    else:
        new = old + ('\n\n' if old and not old.endswith('\n') else '\n' if old else '') + block + '\n'
    limit = state.read(wiki / '.kwiki/config.json')['max_file_kb'] * 900
    generated = {}
    if len(new.encode('utf-8')) > limit:
        # Preserve both manually maintained sides of the generated block.
        before, rest = new.split(START, 1)
        _, after = rest.split(END, 1)
        first = prof['fact_dirs'][0] if prof['fact_dirs'] else None

        def render(inline, links):
            body = []
            for group in inline:
                body += ['## ' + group, ''] + groups[group] + ['']
            body += ['## 그 밖의 색인', ''] + links + ['']
            return before + START + '\n' + '\n'.join(body) + '\n' + END + after

        def partition(inline):
            files, links = {}, []
            for group, entries in sorted(groups.items()):
                if group in inline:
                    continue
                header = ('---\ntitle: 색인 — ' + group + '\ntype: guide\nupdated: '
                          + datetime.date.today().isoformat() + '\n---\n\n# 색인 — ' + group + '\n\n')
                chunks, chunk = [], []
                for entry in entries:
                    if chunk and len((header + '\n'.join(chunk + [entry]) + '\n').encode('utf-8')) > limit:
                        chunks.append(chunk)
                        chunk = []
                    chunk.append(entry)
                if chunk:
                    chunks.append(chunk)
                for number, chunk in enumerate(chunks, 1):
                    name = '_index-' + group.replace('/', '-') + (('-' + str(number)) if number > 1 else '')
                    content = header + '\n'.join(chunk) + '\n'
                    if len(content.encode('utf-8')) > limit:
                        raise ValueError('색인 한 줄과 머리말이 크기 한도를 넘습니다')
                    if name + '.md' in files:
                        raise ValueError('색인 파일 이름이 겹칩니다: ' + name)
                    files[name + '.md'] = content
                    links.append('- [[' + name + ']] — ' + group + ' ' + str(len(chunk)) + '쪽')
            return files, links

        inline = [first] if first in groups else []
        generated, links = partition(inline)
        new = render(inline, links)
        if len(new.encode('utf-8')) > limit and inline:
            generated, links = partition([])
            new = render([], links)
        if len(new.encode('utf-8')) > limit:
            raise ValueError('수동 내용과 색인 링크가 크기 한도를 넘습니다')
    for name, content in generated.items():
        state.atomic(wiki / name, content)
    state.atomic(target, new)
    for stale in wiki.glob('_index-*.md'):
        if stale.name not in generated and not stale.is_symlink():
            stale.unlink()
    return len(groups)
