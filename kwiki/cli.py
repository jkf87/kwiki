"""kwiki 명령행. 모델 호출은 하지 않는다."""
import argparse
import datetime
import json
import sys
import time
from pathlib import Path
from . import state, paths, manifest, batches, queue, lock, lint, index, retire, evalk, hooks, agents_md, slug, mechmerge


def init(wiki, docs=None, profile=None, lang='ko', include=None, exclude=None, batch_docs=None, batch_kb=None):
    wiki = Path(wiki).expanduser().resolve()
    existing = state.read(wiki / '.kwiki/config.json', {})
    roots, opts = [], {}
    for spec in docs or []:
        name, sep, raw = str(spec).partition('=')
        root = str(Path(raw if sep else name).expanduser().resolve())
        name = name if sep else Path(root).name
        if not name or '/' in name or ':' in name or name in ('.', '..'):
            raise ValueError('문서 루트 이름 오류')
        if root in opts or name in [o['name'] for o in opts.values()]:
            raise ValueError('문서 폴더 이름은 서로 달라야 합니다')
        roots.append(root)
        opts[root] = dict(name=name, include=[], exclude=[])
    if not docs:
        roots = existing.get('docs', [])
        opts = {r: dict(name=existing.get('docs_opts', {}).get(r, {}).get('name', Path(r).name),
                        include=list(existing.get('docs_opts', {}).get(r, {}).get('include', [])),
                        exclude=list(existing.get('docs_opts', {}).get(r, {}).get('exclude', []))) for r in roots}
    for key, patterns in (('include', include), ('exclude', exclude)):
        if patterns is not None:
            for value in opts.values():
                value[key] = []
        for spec in patterns or []:
            name, sep, pattern = spec.partition(':')
            if not sep:
                if len(roots) != 1:
                    raise ValueError('여러 루트의 글롭에는 NAME:이 필요합니다')
                pattern, name = name, opts[roots[0]]['name']
            targets = [o for o in opts.values() if o['name'] == name]
            if not targets or not pattern or Path(pattern).is_absolute() or '..' in Path(pattern).parts:
                raise ValueError('문서 글롭 또는 루트 이름 오류')
            targets[0][key].append(pattern)
    for value in (batch_docs, batch_kb):
        if value is not None and value <= 0:
            raise ValueError('배치 크기는 양수여야 합니다')
    if any(Path(p) == wiki or Path(p) in wiki.parents or wiki in Path(p).parents for p in roots):
        raise ValueError('위키와 문서 폴더는 서로 포함할 수 없습니다')
    for folder in ('batches', 'normalized', 'staging'):
        (wiki / '.kwiki' / folder).mkdir(parents=True, exist_ok=True)
    with state.mutex(wiki):
        cfgpath = wiki / '.kwiki/config.json'
        if cfgpath.exists():
            if docs is not None or include is not None or exclude is not None or batch_docs is not None or batch_kb is not None:
                cfg = state.read(cfgpath)
                cfg.update(docs=roots, docs_opts=opts)
                if batch_docs is not None: cfg['batch_docs'] = batch_docs
                if batch_kb is not None: cfg['batch_kb'] = batch_kb
                state.write(cfgpath, cfg)
                (wiki / '.kwiki/scan_cursor.json').unlink(missing_ok=True)
            if profile is None:
                return wiki
        updating = cfgpath.exists()
        profile = profile or 'generic'
        fallback = '---\n' + '\n'.join(k + ': ' + ('[' + ', '.join(v) + ']' if isinstance(v, list) else v) for k, v in dict(paths.DEFAULT_PROFILE, name=profile).items()) + '\n---\n자료의 사실과 날짜를 구분하세요.\n'
        p = Path(profile).expanduser()
        if p.is_file():
            text = p.read_text(encoding='utf-8')
        elif profile in ('generic', 'deal', 'course', 'research', 'agent-memory'):
            text = paths.resource('profiles', profile + '.md', fallback)
        else:
            raise ValueError('알 수 없는 프로필')
        prof = dict(paths.DEFAULT_PROFILE, **paths.frontmatter(text))
        if updating:
            previous = wiki / '.kwiki/profile.md'
            if previous.exists():
                state.atomic(wiki / '.kwiki/profile.md.bak', previous.read_text(encoding='utf-8'))
            state.atomic(previous, text)
            return wiki
        if not roots:
            raise ValueError('새 위키에는 --docs가 필요합니다')
        for folder in prof['fact_dirs'] + prof['other_dirs']:
            target = (wiki / folder).resolve()
            if wiki not in target.parents:
                raise ValueError('프로필 폴더 경로 오류')
            target.mkdir(parents=True, exist_ok=True)
        defaults = {'SKILL.md': paths.resource('templates', 'wiki_SKILL.md', '# 위키 읽는 법\n\nSKILL.md와 _index.md부터 읽고 모든 사실에 [source_id | as-of]를 인용하세요.\n\n' + paths.WARNING), '_index.md': '# 위키 색인\n', 'escalations.md': paths.resource('templates', 'escalations.md', '# 확인할 문제\n')}
        replacements = {'PROFILE': prof['name'], 'DATE': datetime.date.today().isoformat(),
                        'WIKI': wiki.name, 'DOCS': ', '.join(Path(root).name for root in roots)}
        for name, content in defaults.items():
            if name in ('SKILL.md', 'escalations.md'):
                for key, value in replacements.items():
                    content = content.replace('{{' + key + '}}', value)
            if not (wiki / name).exists():
                state.atomic(wiki / name, content)
        state.atomic(wiki / '.kwiki/profile.md', text)
        state.write(wiki / '.kwiki/manifest.json', {'docs': {}})
        state.atomic(wiki / '.kwiki/queue.offset', '0')
        for name in ('queue.jsonl', 'log.jsonl'):
            if not (wiki / '.kwiki' / name).exists():
                state.atomic(wiki / '.kwiki' / name, '')
        state.append(wiki / '.kwiki/log.jsonl', {'ts': time.time(), 'command': 'init'})
        state.write(cfgpath, dict(version=1, profile=prof['name'], docs=roots, docs_opts=opts, redact=True, lang=lang, max_file_kb=100, batch_docs=batch_docs or 8, batch_kb=batch_kb or 200, lock_ttl_min=30, transcripts=False, auto_sync=False))
    return wiki


def status(wiki):
    counts = {}
    all_batches = batches.listing(wiki)
    for b in all_batches:
        counts[b['status']] = counts.get(b['status'], 0) + 1
    docs = state.read(wiki / '.kwiki/manifest.json', {'docs': {}})['docs']
    return dict(queue=len(queue.pending(wiki)), batches=counts, active_batches=[b for b in all_batches if b['status'] != 'merged'], skipped=[dict(source_id=s, reason=d.get('skip_reason')) for s, d in docs.items() if d['status'] == 'skipped'], lock=state.read(wiki / '.kwiki/lock'), pending=state.read(wiki / '.kwiki/pending'), last_sync=state.read(wiki / '.kwiki/last_sync.json'), lint=lint.check(wiki))


def sync_text(wiki, all_batches, initial_offset):
    cfg = state.read(wiki / '.kwiki/config.json')
    latest = {e['source_id']: e for e in queue.events(wiki)[initial_offset:] if 'source_id' in e}
    counts = {kind: sum(e['kind'] == kind for e in latest.values()) for kind in ('new', 'changed', 'deleted')}
    docs = state.read(wiki / '.kwiki/manifest.json', {'docs': {}})['docs']
    skipped = sum(d.get('status') == 'skipped' for d in docs.values())
    bc = {stage: sum(b['status'] == stage for b in all_batches) for stage in ('open', 'claimed', 'extracted')}
    if cfg['lang'] == 'en':
        lines = [
            'kwiki sync: new {new} · changed {changed} · deleted {deleted} · skipped {skipped}'.format(skipped=skipped, **counts),
            'Batches: open {open} · claimed {claimed} · extracted {extracted}'.format(**bc),
            'Tasks (see the kwiki skill SKILL.md and prompts/ for details):',
            '1. extract  — for each batch, `kwiki next` → read normalized sources → draft in .kwiki/staging/<batch>/ → `kwiki done <id> --stage extracted`',
            '2. merge    — `kwiki lock acquire` → put drafts into wiki pages (one page per entity, CONFLICT for conflicts, SUPERSEDED for replaced values) → `kwiki done <id> --stage merged`. For deleted batches, `kwiki retire <id>`',
            '3. resolve  — solve up to 10 valuable questions from open_questions/',
            '4. analyze  — compare edited pages with original sources, inspect contradictions across documents, update escalations.md',
            '5. organize — merge duplicates, split large pages, `kwiki index`, `kwiki lint` → `kwiki lock release`']
    else:
        lines = [
            'kwiki sync: 새 문서 {new} · 바뀐 문서 {changed} · 지운 문서 {deleted} · 건너뜀 {skipped}'.format(skipped=skipped, **counts),
            '배치: 열림 {open} · 집음 {claimed} · extract 끝 {extracted}'.format(**bc),
            '할 일 (자세한 지침은 kwiki 스킬의 SKILL.md 와 prompts/):',
            '1. extract  — 배치마다 `kwiki next` → 정규화본을 읽고 .kwiki/staging/<batch>/ 에 초안 → `kwiki done <id> --stage extracted`',
            '2. merge    — `kwiki lock acquire` → 초안을 위키 본문에 넣기(같은 개체는 한 쪽, 충돌은 CONFLICT, 바뀐 값은 SUPERSEDED) → `kwiki done <id> --stage merged`. 지운 문서 배치는 `kwiki retire <id>`',
            '3. resolve  — open_questions/ 에서 값진 질문부터 최대 10개',
            '4. analyze  — 이번에 손댄 쪽을 원문과 대조, 문서 사이 모순, escalations.md',
            '5. organize — 중복 합치기, 큰 쪽 나누기, `kwiki index`, `kwiki lint` → `kwiki lock release`']
    skipped_docs = [(sid, item.get('skip_reason')) for sid, item in docs.items() if item.get('status') == 'skipped']
    detail = [('Skipped: ' if cfg['lang'] == 'en' else '건너뜀: ') + '{} — {}'.format(sid, reason) for sid, reason in skipped_docs[:10]]
    if len(skipped_docs) > 10:
        detail.append('…{} more, see kwiki status'.format(len(skipped_docs) - 10) if cfg['lang'] == 'en' else '…외 {}건, kwiki status 참고'.format(len(skipped_docs) - 10))
    lines[1:1] = detail
    return '\n'.join(lines)


def status_text(result):
    def local_time(value):
        return time.strftime('%Y-%m-%d %H:%M', time.localtime(value)) if value is not None else '없음'

    counts = result['batches']
    lines = ['대기열 {}건'.format(result['queue']),
             '배치: 열림 {} · 집음 {} · extract 끝 {} · merged {}'.format(*(counts.get(s, 0) for s in ('open', 'claimed', 'extracted', 'merged')))]
    lines += ['  {} · {} · {} · 문서 {}개 · {}'.format(b['id'], b['kind'], b['status'], len(b['docs']), b.get('claimed_by') or '-') for b in result.get('active_batches', [])]
    lines.append('건너뜀 {}건'.format(len(result['skipped'])))
    lines += ['  {} — {}'.format(d['source_id'], d['reason']) for d in result['skipped']]
    held = result['lock']
    pending = result['pending']
    lines += ['잠금: ' + ('{} (pid {}) · {}'.format(held['agent'], held['pid'], local_time(held.get('ts'))) if held else '없음'),
              'pending: ' + ('{}건 · {}'.format(pending['count'], local_time(pending.get('ts'))) if pending else '없음'),
              '마지막 sync: ' + (local_time(result['last_sync']['ts']) if result['last_sync'] else '없음'),
              'lint: 오류 {} · 경고 {}'.format(result['lint']['errors'], result['lint']['warnings'])]
    return '\n'.join(lines)


def parser():
    p = argparse.ArgumentParser(prog='kwiki', description='에이전트 지식 위키의 기계적 작업')
    p.add_argument('--wiki')
    sub = p.add_subparsers(dest='command', required=True)
    def command(name):
        s = sub.add_parser(name)
        s.add_argument('--wiki', default=argparse.SUPPRESS)
        return s
    s = command('init'); s.add_argument('target'); s.add_argument('--docs', action='append'); s.add_argument('--include', action='append'); s.add_argument('--exclude', action='append'); s.add_argument('--batch-docs', type=int); s.add_argument('--batch-kb', type=int); s.add_argument('--profile'); s.add_argument('--lang', choices=['ko', 'en'], default='ko')
    s = command('slug'); s.add_argument('names', nargs='+')
    s = command('scan'); s.add_argument('--quick', action='store_true')
    command('ingest'); command('sync')
    s = command('next'); s.add_argument('--agent', default='agent')
    s = command('done'); s.add_argument('batch_id'); s.add_argument('--stage', choices=['extracted', 'merged'], required=True)
    s = command('retire'); s.add_argument('batch_id')
    s = command('lock'); s.add_argument('action', choices=['acquire', 'release', 'status']); s.add_argument('--agent', default='agent'); s.add_argument('--force', action='store_true')
    s = command('status'); s.add_argument('--json', action='store_true')
    s = command('lint'); s.add_argument('--json', action='store_true'); s.add_argument('--strict', action='store_true')
    s = command('merge-staged'); s.add_argument('--batch', action='append'); s.add_argument('--dry-run', action='store_true'); s.add_argument('--report'); s.add_argument('--agent', default='merge-staged')
    command('index')
    s = command('eval'); s.add_argument('--questions', required=True); s.add_argument('--k', type=int, default=3); s.add_argument('--answers'); s.add_argument('--json', action='store_true'); g = s.add_mutually_exclusive_group(); g.add_argument('--prepare', action='store_true'); g.add_argument('--score', action='store_true')
    s = command('hooks'); s.add_argument('action', choices=['install', 'uninstall', 'show']); s.add_argument('--settings'); s.add_argument('--scope', choices=['project', 'user'], default='project'); s.add_argument('--events'); s.add_argument('--diff', action='store_true')
    s = command('hook'); s.add_argument('event', choices=list(hooks.EVENTS.values()))
    s = command('agents-md'); s.add_argument('--write')
    return p


def main(argv=None):
    args = parser().parse_args(argv)
    wiki = None
    if args.command == 'hooks' and args.events is not None:
        unknown = set(args.events.split(',')) - set(hooks.EVENTS.values())
        if unknown:
            print('모르는 사건 이름: ' + ', '.join(sorted(unknown)), file=sys.stderr)
            return 2
    try:
        if args.command == 'init':
            result = str(init(args.target, args.docs, args.profile, args.lang, args.include, args.exclude, args.batch_docs, args.batch_kb))
        elif args.command == 'slug':
            result = '\n'.join(slug.slug(name) for name in args.names)
        elif args.command == 'eval':
            result = evalk.evaluate(args.questions, args.answers or str(Path(args.questions).parent / 'answers'), args.k, args.prepare)
            if not args.json:
                result = evalk.table(result)
        else:
            wiki = paths.find(args.wiki)
            c = args.command
            if c == 'hook':
                try:
                    raw = sys.stdin.read()
                    payload = json.loads(raw) if raw.strip() else {}
                    if not isinstance(payload, dict):
                        raise ValueError('훅 JSON 객체 필요')
                    result = hooks.run(wiki, args.event, payload)
                except Exception as exc:
                    state.append(wiki / '.kwiki/log.jsonl', {'ts': time.time(), 'command': 'hook', 'error': str(exc)})
                    return 0
            elif c == 'scan': result = {'queued': manifest.scan(wiki, args.quick)}
            elif c in ('ingest', 'sync'):
                initial_offset = queue.offset(wiki)
                result = batches.ingest(wiki)
                if c == 'sync':
                    active = [b for b in result if b['status'] != 'merged']
                    state.write(wiki / '.kwiki/last_sync.json', {'ts': time.time()})
                    if not active and not queue.pending(wiki) and not any(d.get('status') == 'skipped' for d in state.read(wiki / '.kwiki/manifest.json', {'docs': {}})['docs'].values()):
                        (wiki / '.kwiki/pending').unlink(missing_ok=True)
                        result = '할 일 없음' if state.read(wiki / '.kwiki/config.json')['lang'] == 'ko' else 'Nothing to do'
                    else:
                        result = sync_text(wiki, result, initial_offset)
            elif c == 'next':
                result = batches.claim(wiki, args.agent) or {'id': None, 'message': '열린 배치 없음'}
            elif c == 'done': result = batches.done(wiki, args.batch_id, args.stage)
            elif c == 'retire': result = retire.retire(wiki, args.batch_id)
            elif c == 'lock': result = lock.operate(wiki, args.action, args.agent, args.force)
            elif c == 'status':
                result = status(wiki)
                if not args.json:
                    result = status_text(result)
            elif c == 'lint':
                result = lint.check(wiki, args.strict)
                print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else lint.format_text(result))
                return int(bool(result['errors']))
            elif c == 'merge-staged':
                result, code = mechmerge.merge(wiki, args.batch, args.dry_run, args.report, args.agent)
                print(json.dumps(result, ensure_ascii=False, indent=2))
                return code
            elif c == 'index': result = {'groups': index.build(wiki)}
            elif c == 'hooks': result = hooks.settings(wiki, args.action, args.settings, args.scope, args.events, args.diff)
            elif c == 'agents-md': result = agents_md.render(wiki, args.write)
            if c != 'hook':
                state.append(wiki / '.kwiki/log.jsonl', {'ts': time.time(), 'command': c})
        if result is not None or args.command in ('done', 'next', 'retire', 'lock'):
            print(result if isinstance(result, str) else json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:
        if args.command == 'hook':
            if wiki:
                try:
                    state.append(wiki / '.kwiki/log.jsonl', {'ts': time.time(), 'command': 'hook', 'error': str(exc)})
                except Exception:
                    pass
            return 0
        print(str(exc), file=sys.stderr)
        return 1
