"""Conservative mechanical merge of extracted document batches."""
import collections
import datetime
import json
from pathlib import Path
import re
from . import state, lock, batches, lint
from .slug import slug
REF = re.compile(r'(?<!\[)\[[^\[\]\n]+?\s\|\s[^\[\]\n]+?\](?!\])')
TAIL = re.compile(r'(?:\s*\[[^\[\]\n]+?\s\|\s[^\[\]\n]+?\])+\s*$')


def split(text):
    lines = text.splitlines(keepends=True)
    if lines and lines[0].strip() == '---':
        end = next((i for i in range(1, len(lines)) if lines[i].strip() == '---'), None)
        if end is None:
            raise ValueError('Unclosed frontmatter')
        return lines[1:end], lines[end+1:]
    return [], lines

def fields(front):
    return dict((m.group(1), m.group(2)) for line in front if (m := re.match(r'^([\w-]+):\s*(.*?)\s*$', line)))

def scalar(value):
    try:
        return json.loads(value)
    except (ValueError, TypeError):
        return str(value).strip('\"\'')

def aliases(front):
    value = fields(front).get('aliases', '[]')
    try:
        result = json.loads(value)
        if isinstance(result, list):
            return [str(x) for x in result]
    except ValueError:
        pass
    # YAML flow lists with quoted commas and optional bare items.
    import csv
    return [x.strip().strip('\"\'') for x in next(csv.reader([value.strip('[]')], skipinitialspace=True)) if x.strip()]

def fact(line):
    raw = line.rstrip('\r\n')
    m = TAIL.search(raw)
    return (raw[:m.start()], REF.findall(m.group())) if m else (raw, [])

def update_front(front, name, value):
    for i, line in enumerate(front):
        if line.startswith(name + ':'):
            front[i] = f'{name}: {value}\n'
            return
    front.append(f'{name}: {value}\n')

def entity_text(old, draft, stem, types, required=()):
    front, body = split(old)
    df, db = split(draft)
    existing = bool(old)
    if not existing:
        front, body = df[:], db[:]
    f = fields(front)
    for key, default in [('title', json.dumps(stem, ensure_ascii=False)), ('type', 'entity')]:
        if key not in f:
            update_front(front, key, default)
    if not existing and scalar(fields(front)['type']) not in types:
        update_front(front, 'type', 'entity')
    update_front(front, 'updated', datetime.date.today().isoformat())
    for key in required:
        if key not in fields(front):
            update_front(front, key, json.dumps(scalar(fields(df).get(key, '')), ensure_ascii=False))
    aa = list(dict.fromkeys(aliases(front) + aliases(df)))
    if aa or 'aliases' in fields(front) or 'aliases' in fields(df):
        update_front(front, 'aliases', json.dumps(aa, ensure_ascii=False))
    if existing:
        section = None
        for line in db:
            if line.startswith('## '):
                section = line.rstrip('\r\n')
            if not line.startswith('- '):
                continue
            text, refs = fact(line)
            match = next((i for i, x in enumerate(body) if x.startswith('- ') and fact(x)[0] == text), None)
            if match is not None:
                have = fact(body[match])[1]
                missing = [r for r in refs if r not in have]
                if missing:
                    original = body[match]
                    body[match] = original.rstrip('\r\n') + ' ' + ' '.join(missing) + ('\n' if original.endswith('\n') else '')
                continue
            if section is None:
                at = next((i for i,x in enumerate(body) if x.startswith('## ')), len(body))
            else:
                start = next((i for i,x in enumerate(body) if x.rstrip('\r\n') == section), None)
                if start is None:
                    body.extend(['\n', section + '\n'])
                    start = len(body)-1
                at = next((i for i in range(start+1,len(body)) if body[i].startswith('## ')),len(body))
            if at and not body[at-1].endswith('\n'):
                body[at-1] += '\n'
            body.insert(at, line if line.endswith('\n') else line+'\n')
    return '---\n' + ''.join(front) + '---\n' + ''.join(body)

def verify(draft, output):
    target = collections.defaultdict(set)
    for line in output.splitlines():
        if line.startswith('- '):
            text, refs = fact(line)
            target[text].update(refs)
    for line in draft.splitlines():
        if line.startswith('- '):
            text, refs = fact(line)
            if text not in target or not set(refs) <= target[text]:
                raise ValueError('read-back missing fact/source: ' + line)

def report(wiki, result, dirs, target, contents):
    result['folders'] = {}
    result['entities'] = []
    result['multi_root'] = []
    result['over_limit'] = []
    result['over_8000_chars'] = []
    pages = []
    for folder in dirs:
        files = sorted(p for p in contents if p.relative_to(wiki).parts[0] == folder)
        result['folders'][folder] = {'pages': len(files), 'total_kb': sum(len(contents[p].encode()) for p in files)/1024}
        for p in files:
            text = contents[p]
            rel = p.relative_to(wiki).as_posix()
            if len(text.encode()) > state.read(wiki/'.kwiki/config.json')['max_file_kb']*1000: result['over_limit'].append(rel)
            if len(text) > 8000: result['over_8000_chars'].append(rel)
            if folder != target: continue
            front,_ = split(text)
            docs = sorted({r[1:-1].split(' | ')[0] for r in REF.findall(text)})
            agents = sorted({d.split('/')[0] for d in docs})
            entry = {'page': rel, 'document_count':len(docs), 'roots':agents, 'lines':len(text.splitlines())}
            result['entities'].append(entry)
            if len(agents)>1: result['multi_root'].append(entry)
            names = {slug(scalar(fields(front).get('title',p.stem))), *map(slug,aliases(front))} - {''}
            pages.append((p.stem,rel,names))
    # Connected groups; preserve the exact criteria and pairs for review.
    parent = list(range(len(pages)))
    def root(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]]; i=parent[i]
        return i
    edges=[]
    for i,(a,pa,na) in enumerate(pages):
        for j in range(i+1,len(pages)):
            b,pb,nb=pages[j]; reasons=[]
            if a!=b and (('-'+a+'-') in ('-'+b+'-') or ('-'+b+'-') in ('-'+a+'-')): reasons.append('hyphen_boundary_slug')
            if na & nb: reasons.append('title_alias_slug_overlap')
            if reasons:
                parent[root(j)] = root(i)
                edges.append({'pages':[pa,pb],'criteria':reasons})
    groups=collections.defaultdict(list)
    for i,p in enumerate(pages): groups[root(i)].append(p[1])
    result['dup_candidates']=[{'pages':ps,'criteria':sorted({r for e in edges if e['pages'][0] in ps for r in e['criteria']}),'matches':[e for e in edges if e['pages'][0] in ps]} for ps in groups.values() if len(ps)>1]
    checked = lint.check(wiki, exclude=('decisions.md',))
    result['lint'] = {'errors': checked['errors'], 'warnings': checked['warnings'],
                      'error_types': dict(collections.Counter(x['rule'] for x in checked['issues'] if x['severity'] == 'error'))}


def merge(wiki, selected=None, dry_run=False, report_path=None, agent='merge-staged'):
    prof = lint.profile(wiki)
    dirs = list(dict.fromkeys(prof['fact_dirs'] + prof['other_dirs']))
    if not prof['fact_dirs']:
        raise ValueError('fact_dirs must contain a target folder')
    for folder in dirs:
        if Path(folder).is_absolute() or len(Path(folder).parts) != 1 or folder in ('.', 'decisions.md') or folder.startswith('.'):
            raise ValueError('unsafe profile folder')
    target = prof['fact_dirs'][0]
    result = dict(batches=[], ambiguous=[], ignored=[], skipped=[], new_pages=0, added_pages=0, dry_run=dry_run)
    for folder in dirs:
        if (wiki / folder).is_symlink():
            raise ValueError('symlink profile folder: ' + folder)
    if report_path:
        report_path = Path(report_path).expanduser().resolve()
        if report_path == wiki / 'decisions.md' or report_path.with_suffix('.md') == wiki / 'decisions.md':
            raise ValueError('report cannot overwrite decisions.md')
        if report_path.suffix == '.md':
            raise ValueError('report path must differ from its .md summary')
    owned = False
    code = 0
    contents = {}
    created, added = set(), set()
    try:
        # Dry runs must not even refresh an existing lock or write a log/report.
        if dry_run:
            held = state.read(wiki / '.kwiki/lock')
            if held and held['agent'] != agent:
                raise ValueError('잠금 사용 중: ' + held['agent'])
        else:
            with state.mutex(wiki):
                held = state.read(wiki / '.kwiki/lock')
                if held and held['agent'] != agent:
                    raise ValueError('잠금 사용 중: ' + held['agent'])
                if not held:
                    import os, time
                    state.write(wiki / '.kwiki/lock', dict(agent=agent, pid=os.getpid(), ts=time.time()))
                    owned = True
        contents = {p: p.read_text(encoding='utf-8') for folder in dirs
                    for p in (wiki / folder).rglob('*.md')
                    if not p.is_symlink() and not any((wiki / parent).is_symlink() for parent in p.relative_to(wiki).parents if parent != Path('.'))}
        available = batches.listing(wiki)
        if selected and set(selected) - {b['id'] for b in available}:
            raise ValueError('unknown batch: ' + ', '.join(sorted(set(selected) - {b['id'] for b in available})))
        manifest = state.read(wiki / '.kwiki/manifest.json', {'docs': {}})['docs']
        for batch in available:
            bid = batch['id']
            if selected and bid not in selected:
                continue
            reason = None
            if batch['kind'] != 'docs': reason = 'kind: ' + batch['kind']
            elif batch['status'] != 'extracted': reason = 'status: ' + batch['status']
            elif any(batch.get('sources', {}).get(sid, {}).get('change') == 'changed'
                     or manifest.get(sid, {}).get('change') == 'changed' for sid in batch['docs']):
                reason = 'change: changed (agent merge required)'
            if reason:
                result['skipped'].append(dict(batch=bid, reason=reason))
                continue
            if not dry_run:
                lock.operate(wiki, 'acquire', agent)
            staging = wiki / '.kwiki/staging' / bid
            if not staging.is_dir():
                raise ValueError('missing staging: ' + bid)
            checked = []
            for src in sorted(staging.rglob('*')):
                if not src.is_file(): continue
                rel = src.relative_to(staging)
                if len(rel.parts) != 2 or rel.parts[0] not in dirs or src.suffix != '.md' or src.is_symlink():
                    result['ignored'].append(dict(batch=bid, path=rel.as_posix()))
                    continue
                dst = wiki / rel
                if dst.is_symlink() or dst.parent.is_symlink():
                    raise ValueError('symlink destination: ' + str(rel))
                draft = src.read_text(encoding='utf-8')
                if rel.parts[0] == target and dst not in contents:
                    df, _ = split(draft)
                    names = {slug(scalar(fields(df).get('title', ''))), *map(slug, aliases(df))} - {''}
                    candidates = [p for p, text in sorted(contents.items()) if p.parent == wiki / target
                                  and (src.stem in set(map(slug, aliases(split(text)[0]))) or p.stem in names)]
                    if len(candidates) == 1: dst = candidates[0]
                    elif len(candidates) > 1:
                        result['ambiguous'].append(dict(batch=bid, draft=rel.as_posix(), candidates=[p.relative_to(wiki).as_posix() for p in candidates]))
                old = contents.get(dst, '')
                if rel.parts[0] == target:
                    text = entity_text(old, draft, src.stem, prof['page_types'], prof['required_frontmatter'])
                elif dst not in contents:
                    text = draft
                else:
                    # Preserve a single frontmatter block; append only new body lines.
                    front, body = split(old)
                    df, db = split(draft)
                    for key, value in fields(df).items():
                        if key not in fields(front): update_front(front, key, value)
                    have = set(''.join(body).splitlines())
                    additions = []
                    for line in ''.join(db).splitlines():
                        if line not in have:
                            additions.append(line); have.add(line)
                    text = ('---\n' + ''.join(front) + '---\n' if front else '') + ''.join(body)
                    if additions: text += ('' if text.endswith('\n') else '\n') + '\n'.join(additions) + '\n'
                verify(draft, text)
                # Existing body lines may only gain citation suffixes.
                actual_lines = text.splitlines()
                for line in split(old)[1]:
                    raw = line.rstrip('\r\n')
                    if raw not in actual_lines and not (raw.startswith('- ') and any(x.startswith(raw + ' ') and fact(x)[0] == fact(raw)[0] and set(fact(raw)[1]) <= set(fact(x)[1]) for x in actual_lines)):
                        raise ValueError('old line changed: ' + raw)
                if len(text.encode()) > state.read(wiki / '.kwiki/config.json')['max_file_kb'] * 1000:
                    raise ValueError('file size limit: ' + str(rel))
                if dst not in contents:
                    created.add(dst)
                elif dst not in created and text != old:
                    added.add(dst)
                result['new_pages'], result['added_pages'] = len(created), len(added)
                if not dry_run:
                    state.atomic(dst, text)
                    verify(draft, dst.read_text(encoding='utf-8'))
                contents[dst] = text
                checked.append((draft, dst))
            for draft, dst in checked:
                verify(draft, contents[dst] if dry_run else dst.read_text(encoding='utf-8'))
            if not dry_run: batches.done(wiki, bid, 'merged')
            result['batches'].append(dict(id=bid, files=len(checked), read_back='passed'))
    except Exception as exc:
        result['error'] = str(exc)
        code = 1
    finally:
        if owned: lock.operate(wiki, 'release', agent)
    report(wiki, result, dirs, target, contents)
    if report_path and not dry_run:
        destination = Path(report_path).expanduser().resolve()
        if destination == wiki / 'decisions.md' or destination.with_suffix('.md') == wiki / 'decisions.md':
            raise ValueError('report cannot overwrite decisions.md')
        state.atomic(destination, json.dumps(result, ensure_ascii=False, indent=2) + '\n')
        state.atomic(destination.with_suffix('.md'), '# Mechanical merge\n\n' + '\n'.join('- ' + key + ': ' + json.dumps(value, ensure_ascii=False) for key, value in result.items()) + '\n')
    return result, code
