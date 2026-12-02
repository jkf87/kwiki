import datetime
import time
from pathlib import Path
from . import state
from .batches import batch_path
from .paths import pages
from .lint import CITE, prose


def retire(wiki, bid):
    path = batch_path(wiki, bid)
    b = state.read(path)
    if not b or b['kind'] != 'deleted':
        raise ValueError('deleted 배치가 아닙니다')
    cfg = state.read(wiki / '.kwiki/config.json')
    label = 'source removed' if cfg['lang'] == 'en' else '출처 사라짐'
    stamp = datetime.date.today().isoformat()
    def replace(m):
        if m.group(1).strip() in b['docs'] and not any(x in (m.group(3) or '') for x in ('출처 사라짐', 'source removed')):
            return m.group(0)[:-1].rstrip() + ' | ' + label + ' ' + stamp + ']'
        return m.group(0)
    review = []
    docs = state.read(wiki / '.kwiki/manifest.json', {'docs': {}})['docs']
    for p in pages(wiki, include_indexes=True):
        if p == wiki / 'decisions.md':
            continue
        text = p.read_text(encoding='utf-8')
        new = CITE.sub(replace, text)
        if new != text:
            state.atomic(p, new)
        citations = list(CITE.finditer(prose(new)))
        if any(c.group(1).strip() in b['docs'] for c in citations):
            live = [c for c in citations if c.group(1).strip() not in b['docs'] and c.group(1).strip() in docs and docs[c.group(1).strip()].get('status') != 'gone' and not docs[c.group(1).strip()].get('deleted') and not any(label in (c.group(3) or '') for label in ('출처 사라짐', 'source removed'))]
            if not live:
                review.append(str(p.resolve()))
    with state.mutex(wiki):
        m = state.read(wiki / '.kwiki/manifest.json')
        for sid in b['docs']:
            item = m['docs'].get(sid)
            if item and not Path(item['path']).exists():
                item.update(status='gone', done_at=time.time())
        state.write(wiki / '.kwiki/manifest.json', m)
        b['status'] = 'merged'
        state.write(path, b)
        return dict(b, review_pages=review)
