import hashlib
import time
from pathlib import Path
from .slug import slug
from . import state, queue, manifest, normalize


def batch_path(wiki, bid):
    if not __import__('re').fullmatch(r'b-[a-f0-9]{16}', bid):
        raise ValueError('배치 ID 형식 오류')
    return wiki / '.kwiki/batches' / (bid + '.json')


def listing(wiki):
    return [state.read(p) for p in sorted((wiki / '.kwiki/batches').glob('*.json'))]


def ingest(wiki):
    manifest.scan(wiki)
    cfg = state.read(wiki / '.kwiki/config.json')
    snapshot = state.read(wiki / '.kwiki/manifest.json', {'docs': {}})
    events = queue.events(wiki)
    start = queue.offset(wiki)
    latest = {e['source_id']: n for n, e in enumerate(events[start:], start) if 'source_id' in e}
    retries = {sid for sid, item in snapshot['docs'].items() if normalize.retryable(item) and not item.get('deleted')}
    candidates = dict(latest)
    candidates.update({sid: None for sid in sorted(retries) if sid not in latest})
    prepared = {}
    # 외부 변환과 큰 파일 읽기는 상태 잠금 밖에서 실행한다.
    for sid, n in candidates.items():
        e = events[n] if n is not None else {'kind': snapshot['docs'][sid].get('change', 'new')}
        if e['kind'] == 'deleted':
            continue
        item = snapshot['docs'].get(sid)
        try:
            if item is None and e['kind'] == 'transcript':
                item = dict(path=e['path'], sha256=manifest.digest(e['path']), status='pending', size=0, mtime=0)
            if item is None:
                continue
            sha = item['sha256']
            if item.get('status') == 'done' or (item.get('status') == 'skipped' and sid not in retries):
                prepared[sid] = dict(item)
                continue
            if e['kind'] == 'transcript':
                from .paths import warning
                body = Path(item['path']).read_text(encoding='utf-8')
                text = '---\nsource_id: ' + sid + '\nformat: transcript\nsha256: ' + sha + '\n---\n\n' + warning(cfg['lang']) + '\n\n' + body
            else:
                text = normalize.document(item['path'], sid, sha, cfg['lang'], wiki=wiki)
            if manifest.digest(item['path']) != sha:
                # 변환 중 바뀐 원문은 다음 ingest에서 새 해시로 처리한다.
                continue
            slug = hashlib.sha256((sid + ':' + sha).encode()).hexdigest()[:24] + '.md'
            target = wiki / '.kwiki/normalized' / slug
            state.atomic(target, text)
            prepared[sid] = dict(item, status='pending', normalized=str(target.resolve()), skip_reason=None, normalized_size=len(text.encode()))
        except Exception as exc:
            if item is not None:
                prepared[sid] = dict(item, status='skipped', skip_reason=str(exc))
    with state.mutex(wiki):
        m = state.read(wiki / '.kwiki/manifest.json', {'docs': {}})
        current_events = queue.events(wiki)
        offset = queue.offset(wiki)
        # 실패한 재시도는 사건을 늘리지 않고, 성공 때만 기존 사건을 쓰거나 한 번 추가한다.
        for sid in sorted(retries):
            item = m['docs'].get(sid)
            result = prepared.get(sid)
            if not item or not result or item.get('status') != 'skipped' or item.get('sha256') != result['sha256'] or item.get('deleted'):
                continue
            if result['status'] == 'skipped':
                item['skip_reason'] = result['skip_reason']
                continue
            duplicate = any(e.get('source_id') == sid and e.get('sha256') == result['sha256'] for e in current_events[offset:] if e.get('kind') != 'deleted')
            if not duplicate:
                queue.add(wiki, item.get('change', 'new'), sid, item['path'], 'cli', sha256=item['sha256'])
            item.update(result)
        events = current_events = queue.events(wiki)
        latest = {e['source_id']: n for n, e in enumerate(events[offset:], offset) if 'source_id' in e}
        existing = listing(wiki)
        covered = {n for b in existing for n in b.get('events', [])}
        scheduled = {(sid, sha): b for b in existing if b['kind'] != 'deleted' for sid, sha in b.get('hashes', {}).items()}
        groups, current, kb, kind = [], [], 0, None
        stop = len(events)
        for n in range(offset, len(events)):
            e = current_events[n]
            if n in covered or 'source_id' not in e or latest.get(e['source_id']) != n:
                continue
            sid = e['source_id']
            item = m['docs'].get(sid)
            newkind = 'deleted' if e['kind'] == 'deleted' else 'transcript' if e['kind'] == 'transcript' else 'docs'
            if newkind != 'deleted':
                normalized = prepared.get(sid)
                if not normalized or (item and item.get('sha256') != normalized['sha256']):
                    stop = n
                    break
                if item is None:
                    item = dict(normalized)
                    m['docs'][sid] = item
                elif item.get('status') not in ('done', 'skipped'):
                    item.update(normalized)
                if item.get('status') in ('done', 'skipped'):
                    continue
                prev = scheduled.get((sid, item['sha256']))
                if prev:
                    item['batch'] = prev['id']
                    if prev['status'] == 'merged':
                        item.update(status='done', done_at=time.time())
                    continue
            elif item is None or not item.get('deleted'):
                continue
            size = item.get('normalized_size', 0) if newkind != 'deleted' else 0
            if current and (newkind != kind or len(current) >= cfg['batch_docs'] or kb + size > cfg['batch_kb'] * 1000):
                groups.append((kind, current))
                current, kb = [], 0
            kind = newkind
            current.append((n, sid, item.get('sha256')))
            kb += size
        if current:
            groups.append((kind, current))
        for kind, group in groups:
            bid = 'b-' + hashlib.sha256(','.join(str(n) for n, _, _ in group).encode()).hexdigest()[:16]
            b = dict(id=bid, kind=kind, docs=[sid for _, sid, _ in group], events=[n for n, _, _ in group],
                     hashes={sid: h for _, sid, h in group}, status='open', claimed_by=None, claimed_at=None,
                     sources={sid: {key: m['docs'][sid].get(key) for key in ('path', 'normalized', 'sha256', 'change', 'previous_normalized')} for _, sid, _ in group})
            state.write(wiki / '.kwiki/batches' / (bid + '.json'), b)
            (wiki / '.kwiki/staging' / bid).mkdir(parents=True, exist_ok=True)
        for b in listing(wiki):
            for sid in b['docs']:
                item = m['docs'].get(sid)
                if item and item.get('sha256') == b.get('hashes', {}).get(sid) and b['status'] != 'merged':
                    item['batch'] = b['id']
                    saved = b.get('sources', {}).get(sid, {})
                    if saved.get('normalized'):
                        item['normalized'] = saved['normalized']
        state.write(wiki / '.kwiki/manifest.json', m)
        state.atomic(wiki / '.kwiki/queue.offset', str(max(offset, stop)))
    return listing(wiki)


def claim(wiki, agent):
    with state.mutex(wiki):
        cfg = state.read(wiki / '.kwiki/config.json')
        for b in listing(wiki):
            if b['status'] == 'open' or (b['status'] == 'claimed' and time.time() - (b['claimed_at'] or 0) > cfg['lock_ttl_min'] * 60):
                b.update(status='claimed', claimed_by=agent, claimed_at=time.time())
                state.write(wiki / '.kwiki/batches' / (b['id'] + '.json'), b)
                result = dict(b)
                m = state.read(wiki / '.kwiki/manifest.json', {'docs': {}})
                result['sources'] = b.get('sources') or {sid: {key: m['docs'].get(sid, {}).get(key) for key in ('path', 'normalized', 'sha256', 'change', 'previous_normalized')} for sid in b['docs']}
                for sid, source in result['sources'].items():
                    source['slug'] = slug(sid)
                    source['change'] = source.get('change') or m['docs'].get(sid, {}).get('change', 'new')
                    for key in ('path', 'normalized', 'previous_normalized'):
                        value = source.get(key)
                        if value:
                            path = Path(value)
                            path = path if path.is_absolute() else wiki / path
                            source[key] = str(path.resolve()) if key != 'previous_normalized' or path.is_file() else None
                        else:
                            source[key] = None
                    if source['change'] != 'changed':
                        source['previous_normalized'] = None
                result['staging'] = str(wiki / '.kwiki/staging' / b['id'])
                return result
    return None


def done(wiki, bid, stage):
    with state.mutex(wiki):
        p = batch_path(wiki, bid)
        b = state.read(p)
        if b is None:
            raise ValueError('배치 없음')
        if b['kind'] == 'deleted':
            raise ValueError('deleted 배치는 retire를 사용하세요')
        if stage == 'merged' and not state.read(wiki / '.kwiki/lock'):
            import sys
            lang = state.read(wiki / '.kwiki/config.json')['lang']
            print('Warning: wiki write lock is not held.' if lang == 'en' else '경고: 위키 쓰기 잠금이 잡혀 있지 않습니다.', file=sys.stderr)
        if b['status'] == 'merged':
            return b
        if stage == 'merged' and b['status'] != 'extracted':
            raise ValueError('extracted 단계가 먼저 필요합니다')
        if stage == 'merged':
            m = state.read(wiki / '.kwiki/manifest.json')
            for sid in b['docs']:
                item = m['docs'][sid]
                if item['sha256'] == b['hashes'][sid] and not item.get('deleted'):
                    item.update(status='done', done_at=time.time(), batch=bid)
            state.write(wiki / '.kwiki/manifest.json', m)
        b['status'] = stage
        state.write(p, b)
        return b
