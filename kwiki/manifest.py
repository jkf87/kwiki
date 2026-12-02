import hashlib
import os
import time
from pathlib import Path
from . import state, queue


def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()


def sources(config):
    roots = [Path(p) for p in config['docs']]
    for root in roots:
        if not root.exists():
            continue
        for base, dirs, files in os.walk(str(root)):
            dirs[:] = sorted(d for d in dirs if not d.startswith('.') and not Path(base, d).is_symlink())
            for name in sorted(files):
                p = Path(base, name)
                if name.startswith('.') or p.is_symlink():
                    continue
                sid = p.relative_to(root).as_posix()
                if len(roots) > 1:
                    sid = root.name + '/' + sid
                yield sid, p


def scan(wiki, quick=False, deadline=None, only=None, via='scan'):
    cfg = state.read(wiki / '.kwiki/config.json')
    snapshot = state.read(wiki / '.kwiki/manifest.json', {'docs': {}})['docs']
    observed, seen, complete = {}, set(), True
    # 해시는 잠금 밖에서 계산한다. 저장 직전 메타데이터를 다시 비교한다.
    for sid, p in sources(cfg):
        if deadline and time.monotonic() >= deadline:
            complete = False
            break
        seen.add(sid)
        if only and p.resolve() != only:
            continue
        try:
            st = p.stat()
            old = snapshot.get(sid, {})
            unchanged = quick and old.get('status') != 'gone' and old.get('size') == st.st_size and old.get('mtime') == st.st_mtime
            sha = old.get('sha256') if unchanged else digest(p)
            observed[sid] = (p, st, sha)
        except FileNotFoundError:
            continue
    with state.mutex(wiki, timeout=.1 if deadline else 12):
        m = state.read(wiki / '.kwiki/manifest.json', {'docs': {}})
        docs, count = m['docs'], 0
        pending_events = queue.pending(wiki)
        pending_hashes = {(e.get('source_id'), e.get('sha256'), e.get('kind')) for e in pending_events}
        pending_deleted = {e.get('source_id') for e in pending_events if e.get('kind') == 'deleted'}
        for sid, (p, st, sha) in observed.items():
            try:
                now = p.stat()
            except FileNotFoundError:
                continue
            if now.st_size != st.st_size or now.st_mtime_ns != st.st_mtime_ns:
                continue
            old = docs.get(sid, {})
            changed = old.get('sha256') != sha or old.get('status') == 'gone' or old.get('deleted')
            if changed:
                kind = 'changed' if old and old.get('status') != 'gone' else 'new'
                if (sid, sha, kind) not in pending_hashes:
                    queue.add(wiki, kind, sid, p, via, sha256=sha)
                    count += 1
                old['change'] = kind
                if old.get('sha256') != sha:
                    old['previous_normalized'] = old.get('normalized')
                old.update(status='pending', batch=None, skip_reason=None, deleted=False)
            old.update(path=str(p), sha256=sha, size=st.st_size, mtime=st.st_mtime)
            docs[sid] = old
        if complete and only is None:
            for sid, item in docs.items():
                if sid not in seen and not sid.startswith('transcript/') and item.get('status') != 'gone' and not item.get('deleted'):
                    if sid not in pending_deleted:
                        queue.add(wiki, 'deleted', sid, item['path'], via)
                        count += 1
                    item.update(deleted=True, batch=None)
        state.write(wiki / '.kwiki/manifest.json', m)
    return count


def quick_hook_scan(wiki, deadline):
    """훅은 메타데이터만 훑고 커서를 남긴다. 본문 해시는 ingest가 확정한다."""
    cfg = state.read(wiki / '.kwiki/config.json')
    with state.mutex(wiki, timeout=.05):
        checkpoint = state.read(wiki / '.kwiki/scan_cursor.json', {})
        cursor = checkpoint.get('cursor')
        signatures = checkpoint.get('signatures', {})
        waiting = bool(cursor)
        finished = True
        last = None
        pending = {(e.get('source_id'), tuple(e.get('signature', []))) for e in queue.pending(wiki)}
        docs = state.read(wiki / '.kwiki/manifest.json', {'docs': {}})['docs']
        for sid, p in sources(cfg):
            if time.monotonic() >= deadline - .05:
                finished = False
                break
            if waiting:
                if sid == cursor:
                    waiting = False
                continue
            st = p.stat()
            sig = [st.st_size, st.st_mtime_ns]
            old = docs.get(sid, {})
            if signatures.get(sid) != sig and not (old.get('size') == st.st_size and old.get('mtime') == st.st_mtime and not old.get('deleted')):
                if (sid, tuple(sig)) not in pending:
                    queue.add(wiki, 'changed' if old else 'new', sid, p, 'hook', signature=sig)
            signatures[sid] = sig
            last = sid
        # 순회 중 삭제된 커서는 다음 회차에 처음부터 시작한다.
        new_cursor = None if finished else last or cursor
        if finished:
            for sid, old in docs.items():
                if time.monotonic() >= deadline - .05:
                    break
                if not Path(old['path']).exists() and old.get('status') != 'gone' and not old.get('deleted'):
                    if not any(e.get('source_id') == sid and e.get('kind') == 'deleted' for e in queue.pending(wiki)):
                        queue.add(wiki, 'deleted', sid, old['path'], 'hook')
        state.write(wiki / '.kwiki/scan_cursor.json', {'cursor': new_cursor, 'signatures': signatures})
