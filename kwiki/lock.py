import os
import time
from . import state


def operate(wiki, action, agent='agent', force=False):
    with state.mutex(wiki):
        p = wiki / '.kwiki/lock'
        old = state.read(p)
        if action == 'status':
            return old
        cfg = state.read(wiki / '.kwiki/config.json')
        stale = old and time.time() - old['ts'] > cfg['lock_ttl_min'] * 60
        if action == 'acquire':
            if old and old['agent'] == agent:
                old['ts'] = time.time()
                state.write(p, old)
                return old
            if old and not stale and not force:
                raise ValueError('잠금 사용 중: ' + old['agent'])
            old = dict(agent=agent, pid=os.getpid(), ts=time.time())
            state.write(p, old)
            return old
        if old and old['agent'] != agent and not force and not stale:
            raise ValueError('다른 에이전트 잠금: ' + old['agent'])
        if p.exists():
            p.unlink()
        return None
