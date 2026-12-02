import re
from . import state
from .paths import pages, frontmatter, DEFAULT_PROFILE, is_index_part
from .slug import slug

CITE = re.compile(r'(?<!\[)\[([^\[\]\n|]+?)\s*\|\s*([^\]\n|]+)(?:\|\s*([^\]\n]+))?\](?!\])')
LINK = re.compile(r'\[\[([^\]\n|]+)(?:\|[^\]\n]*)?\]\]')


def mask(match):
    return ''.join('\n' if c == '\n' else ' ' for c in match.group())


def prose(text):
    text = re.sub(r'(?ms)^\s*(```|~~~).*?^\s*\1[^\n]*$', mask, text)
    return re.sub(r'`[^`\n]*`', mask, text)


def profile(wiki):
    result = dict(DEFAULT_PROFILE, **frontmatter((wiki / '.kwiki/profile.md').read_text(encoding='utf-8')))
    result['root_files'] = list(dict.fromkeys(result['root_files'] + ['decisions.md']))
    return result


def check(wiki, strict=False, exclude=()):
    cfg = state.read(wiki / '.kwiki/config.json')
    prof = profile(wiki)
    docs = state.read(wiki / '.kwiki/manifest.json', {'docs': {}})['docs']
    result, seen = [], {}
    index = (wiki / '_index.md').read_text(encoding='utf-8') if (wiki / '_index.md').exists() else ''
    index += ''.join(p.read_text(encoding='utf-8') for p in pages(wiki, include_indexes=True) if is_index_part(p, wiki))
    indexed = set(LINK.findall(index))
    known = {p.relative_to(wiki).with_suffix('').as_posix() for p in pages(wiki, include_indexes=True)}

    def add(rule, path, message, warning=False, line=None):
        result.append(dict(rule=rule, path=path, line=line, message=message,
                           severity='warning' if warning and not strict else 'error'))

    for p in pages(wiki, include_indexes=True):
        if p.relative_to(wiki).as_posix() in exclude:
            continue
        rel = p.relative_to(wiki).as_posix()
        raw = p.read_text(encoding='utf-8')
        fm = frontmatter(raw)
        is_page = rel not in prof['root_files'] and not is_index_part(p, wiki)
        folder = p.relative_to(wiki).parts[0]
        fact = folder in prof['fact_dirs'] and not is_index_part(p, wiki)
        text = prose(raw)
        citations = [] if rel == 'decisions.md' or is_index_part(p, wiki) else list(CITE.finditer(LINK.sub(mask, text)))
        if p.stat().st_size > cfg['max_file_kb'] * 1000:
            add('a', rel, '파일 크기 상한 초과')
        if fact and not citations:
            add('b', rel, '출처 없음')
        for match in LINK.finditer(text):
            link = match.group(1)
            target = link.split('#')[0].removesuffix('.md')
            if target and target not in known:
                add('c', rel, '깨진 링크: ' + link, line=text.count('\n', 0, match.start()) + 1)
        if is_page and (not fm or any(k not in fm for k in prof['required_frontmatter'])):
            add('d', rel, '필수 frontmatter 없음', line=1)
        if is_page:
            names = [fm.get('title', '')] + fm.get('aliases', [])
            for name in set(' '.join(n.lower().split()) for n in names if n):
                key = (p.parent, name)
                if key in seen and seen[key] != rel:
                    add('e', rel, '중복 개체: ' + seen[key])
                seen[key] = rel
        related = False
        for n, line in enumerate(text.splitlines(), 1):
            if line.startswith('#'):
                related = bool(re.search(r'관련|see also', line, re.I))
            if fact and line.startswith('- ') and not related and not CITE.search(LINK.sub(mask, line)) and LINK.sub('', line[2:]).strip():
                add('f', rel, '사실 글머리표 출처 없음', True, n)
        for cite in citations:
            sid = cite.group(1).strip()
            n = text.count('\n', 0, cite.start()) + 1
            if sid not in docs:
                add('g', rel, 'manifest에 없는 출처: ' + sid, True, n)
            elif docs[sid].get('status') == 'gone' and not re.search(r'(출처 사라짐|source removed) \d{4}-\d{2}-\d{2}', cite.group(3) or ''):
                add('h', rel, '사라진 출처 표시 없음: ' + sid, True, n)
        if is_page and rel[:-3] not in indexed:
            add('i', rel, '색인에 없음', True)
        if not is_index_part(p, wiki) and folder in prof['fact_dirs'] + prof['other_dirs'] and p.stem != slug(p.name):
            add('j', rel, '파일 이름이 슬러그 형식이 아님', True)
        if is_page and len(raw) > 8000 and not re.search(r'^## (?:지금 모습|Current picture)\s*$', text, re.M):
            add('k', rel, '8,000자 초과 쪽에 지금 모습 구역 없음', True)
    return dict(errors=sum(r['severity'] == 'error' for r in result), warnings=sum(r['severity'] == 'warning' for r in result), issues=result)


def format_text(result):
    lines = []
    for issue in result['issues']:
        label = '오류' if issue['severity'] == 'error' else '경고'
        location = issue['path'] + (':' + str(issue['line']) if issue.get('line') is not None else '')
        lines.append('{} ({}) {}: {}'.format(label, issue['rule'], location, issue['message']))
    lines.append('오류 {} · 경고 {}'.format(result['errors'], result['warnings']))
    return '\n'.join(lines)
