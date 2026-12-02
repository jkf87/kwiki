import fnmatch
import hashlib
import os
import time
from functools import lru_cache
from pathlib import Path
from . import state, queue


def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()


def path_match(path, pattern):
    """Anchored POSIX glob: * stays in one segment; ** matches zero or more."""
    parts, pats = tuple(str(path).split('/')), tuple(pattern.split('/'))
    @lru_cache(None)
    def match(i, j):
        if j == len(pats):
            return i == len(parts)
        if pats[j] == '**':
            return match(i, j + 1) or (i < len(parts) and match(i + 1, j))
        return i < len(parts) and fnmatch.fnmatchcase(parts[i], pats[j]) and match(i + 1, j + 1)
    return match(0, 0)


def source_id(config, path, matches=None):
    """Return the first eligible root's ID without enumerating the disk."""
    path = Path(path).absolute()
    roots = [Path(p) for p in config['docs']]
    for root in roots:
        try:
            rel = path.relative_to(root)
        except ValueError:
            continue
        if any(part.startswith('.') for part in rel.parts) or any(
                (root / Path(*rel.parts[:i])).is_symlink() for i in range(1, len(rel.parts) + 1)):
            continue
        opts = config.get('docs_opts', {}).get(str(root), {})
        includes = opts.get('include', [])
        if includes and not any(path_match(rel.as_posix(), pat) for pat in includes):
            continue
        if any(path_match(rel.as_posix(), pat) for pat in opts.get('exclude', [])):
            continue
        return (opts.get('name', root.name) + '/' if len(roots) > 1 else '') + rel.as_posix()
    return None


def _candidates(root, patterns):
    # Traverse each directory once, carrying only viable glob states.
    patterns = [tuple(p.split('/')) for p in patterns or ['**/*']]
    def closure(states):
        result = set(states)
        for k, j in list(states):
            while j < len(patterns[k]) and patterns[k][j] == '**':
                j += 1
                result.add((k, j))
        return result
    def walk(base, states):
        try:
            with os.scandir(base) as entries:
                entries = sorted(entries, key=lambda e: e.name)
        except FileNotFoundError:
            return
        for entry in entries:
            if entry.name.startswith('.') or entry.is_symlink():
                continue
            nxt = set()
            for k, j in states:
                pat = patterns[k]
                if j < len(pat):
                    if pat[j] == '**':
                        nxt.add((k, j))
                    elif fnmatch.fnmatchcase(entry.name, pat[j]):
                        nxt.add((k, j + 1))
            nxt = closure(nxt)
            if not nxt:
                continue
            if entry.is_dir(follow_symlinks=False):
                if any(j < len(patterns[k]) for k, j in nxt):
                    yield from walk(entry.path, nxt)
            elif entry.is_file(follow_symlinks=False) and any(j == len(patterns[k]) for k, j in nxt):
                yield Path(entry.path)
    yield from walk(root, closure({(k, 0) for k in range(len(patterns))}))


def sources(config):
    seen = set()
    prior_roots = []
    for raw in dict.fromkeys(config['docs']):
        root = Path(raw)
        opts = config.get('docs_opts', {}).get(raw, {})
        overlapping = any(root == earlier or earlier in root.parents for earlier in prior_roots)
        for p in _candidates(root, opts.get('include', [])):
            if p in seen:
                continue
            if overlapping:
                sid = source_id(config, p)
            else:
                # Enumeration already checked includes, hidden paths and symlinks.
                rel = p.relative_to(root).as_posix()
                sid = None if any(path_match(rel, pat) for pat in opts.get('exclude', [])) else (
                    (opts.get('name', root.name) + '/' if len(config['docs']) > 1 else '') + rel)
            if sid is not None:
                seen.add(p)
                yield sid, p
        prior_roots.append(root)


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


def quick_hook_scan(wiki, deadline, cfg=None):
    """훅은 메타데이터만 훑고 커서를 남긴다. 본문 해시는 ingest가 확정한다."""
    cfg = cfg if cfg is not None else state.read(wiki / '.kwiki/config.json')
    with state.mutex(wiki, timeout=.05):
        checkpoint = state.read(wiki / '.kwiki/scan_cursor.json', {})
        cursor = checkpoint.get('cursor')
        signatures = checkpoint.get('signatures', {})
        waiting = bool(cursor)
        finished = True
        last = None
        pending = {(e.get('source_id'), tuple(e.get('signature', []))) for e in queue.pending(wiki)}
        docs = state.read(wiki / '.kwiki/manifest.json', {'docs': {}})['docs']
        seen = set()
        for sid, p in sources(cfg):
            seen.add(sid)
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
                if not sid.startswith('transcript/') and sid not in seen and old.get('status') != 'gone' and not old.get('deleted'):
                    if not any(e.get('source_id') == sid and e.get('kind') == 'deleted' for e in queue.pending(wiki)):
                        queue.add(wiki, 'deleted', sid, old['path'], 'hook')
        state.write(wiki / '.kwiki/scan_cursor.json', {'cursor': new_cursor, 'signatures': signatures})
