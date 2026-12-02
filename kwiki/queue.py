import json
import time
from . import state


def events(wiki):
    path = wiki / '.kwiki/queue.jsonl'
    if not path.exists():
        return []
    result = []
    for line in path.read_text(encoding='utf-8').splitlines():
        try:
            result.append(json.loads(line))
        except ValueError:
            result.append({'kind': 'invalid'})
    return result


def offset(wiki):
    p = wiki / '.kwiki/queue.offset'
    return int(p.read_text() or '0') if p.exists() else 0


def pending(wiki):
    return events(wiki)[offset(wiki):]


def add(wiki, kind, source_id, path, via='cli', **extra):
    item = dict(ts=time.time(), kind=kind, source_id=source_id, path=str(path), via=via)
    item.update(extra)
    state.append(wiki / '.kwiki/queue.jsonl', item)
