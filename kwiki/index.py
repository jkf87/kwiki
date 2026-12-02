from collections import defaultdict
from . import state
from .paths import pages, frontmatter
from .lint import CITE, LINK, profile, prose

START = '<!-- kwiki:index:start -->'
END = '<!-- kwiki:index:end -->'


def build(wiki):
    groups = defaultdict(list)
    roots = profile(wiki)['root_files']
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
    state.atomic(target, new)
    return len(groups)
