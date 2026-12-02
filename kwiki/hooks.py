import json
import difflib
import shlex
import sys
import time
from pathlib import Path
from . import state, manifest, queue
from .paths import ROOT

EVENTS = {'PostToolUse': 'post-tool-use', 'SessionStart': 'session-start', 'UserPromptSubmit': 'user-prompt-submit', 'Stop': 'stop', 'SessionEnd': 'session-end'}


def settings(wiki, action, path=None, scope='project', events=None, diff=False):
    selected = set(EVENTS.values()) if events is None else set(events.split(','))
    unknown = selected - set(EVENTS.values())
    if unknown:
        raise ValueError('모르는 사건 이름: ' + ', '.join(sorted(unknown)))
    p = Path(path).expanduser() if path else (Path.home() / '.claude/settings.json' if scope == 'user' else Path.cwd() / '.claude/settings.json')
    old = p.read_text(encoding='utf-8') if p.exists() else '{}'
    try:
        data = json.loads(old)
    except (ValueError, UnicodeError) as exc:
        raise ValueError('settings JSON을 읽을 수 없습니다: ' + str(exc))
    if not isinstance(data, dict) or not isinstance(data.get('hooks', {}), dict):
        raise ValueError('settings/hooks는 객체여야 합니다')
    hooks = data.setdefault('hooks', {})
    def ours(command):
        try:
            parts = shlex.split(command)
            return any(Path(s).name == 'kwiki' and parts[i + 1:i + 2] == ['hook'] for i, s in enumerate(parts)) and '--wiki' in parts and parts[parts.index('--wiki') + 1] == str(wiki)
        except (ValueError, IndexError):
            return False
    # 구조 검사는 수정 전에 전부 수행한다.
    for items in hooks.values():
        if not isinstance(items, list) or any(not isinstance(i, dict) or not isinstance(i.get('hooks', []), list) or any(not isinstance(h, dict) for h in i.get('hooks', [])) for i in items):
            raise ValueError('hooks 항목 형식 오류')
    for event, items in list(hooks.items()):
        retained = []
        for item in items:
            remaining = [h for h in item.get('hooks', []) if not ours(h.get('command', ''))]
            if remaining or not item.get('hooks'):
                retained.append(dict(item, hooks=remaining) if item.get('hooks') else item)
        hooks[event] = retained
    if action != 'uninstall':
        for event, name in EVENTS.items():
            if name not in selected:
                continue
            cmd = shlex.join(['python3', str(ROOT / 'bin/kwiki'), 'hook', name, '--wiki', str(wiki)])
            entry = {'hooks': [{'type': 'command', 'command': cmd, 'timeout': 5}]}
            if event == 'PostToolUse':
                entry['matcher'] = 'Write|Edit|MultiEdit|NotebookEdit'
            hooks.setdefault(event, []).append(entry)
    if action == 'show':
        if diff:
            if json.loads(old) == data:
                return '바뀔 것 없음'
            before = old
            if before and not before.endswith('\n'):
                before += '\n'
            after = json.dumps(data, ensure_ascii=False, indent=2) + '\n'
            return ''.join(difflib.unified_diff(before.splitlines(True), after.splitlines(True), fromfile=str(p), tofile=str(p) + ' (merged)')) or '바뀔 것 없음'
        return data
    if p.exists():
        state.atomic(p.with_name(p.name + '.kwiki-bak-' + str(time.time_ns())), old)
    state.write(p, data)
    return data


def injection(wiki):
    cfg = state.read(wiki / '.kwiki/config.json')
    count = len(queue.pending(wiki))
    if cfg['lang'] == 'en':
        msg = 'kwiki: A knowledge wiki is available (' + str(wiki) + '). Read SKILL.md and _index.md first for source questions and cite sources.'
        if count:
            msg += ' Queue: ' + str(count) + ' (`kwiki sync`).'
        if count and cfg['auto_sync']:
            msg += ' Run `kwiki sync` first in this session.'
    else:
        msg = 'kwiki: 지식 위키가 있습니다(' + str(wiki) + '). 자료에 관한 질문은 위키의 SKILL.md·_index.md부터 읽고 출처를 인용해 답하세요.'
        if count:
            msg += ' 대기열 ' + str(count) + '건(`kwiki sync`).'
        if count and cfg['auto_sync']:
            msg += ' 이 세션에서 먼저 `kwiki sync` 를 처리하세요.'
    return msg


def run(wiki, event, payload, budget=1.5):
    deadline = time.monotonic() + budget
    cfg = state.read(wiki / '.kwiki/config.json')
    if event == 'post-tool-use':
        inp = payload.get('tool_input', {})
        raw = inp.get('file_path') or inp.get('notebook_path')
        if raw:
            p = Path(raw).expanduser().resolve()
            sid = manifest.source_id(cfg, p)
            if sid is not None and p.is_file():
                # Metadata only; ingestion computes the content hash.
                st = p.stat()
                with state.mutex(wiki, timeout=.05):
                    signature = [st.st_size, st.st_mtime_ns]
                    if not any(e.get('source_id') == sid and e.get('signature') == signature for e in queue.pending(wiki)):
                        docs = state.read(wiki / '.kwiki/manifest.json', {'docs': {}})['docs']
                        queue.add(wiki, 'changed' if sid in docs else 'new', sid, p, 'hook', signature=signature)
    elif event in ('session-start', 'user-prompt-submit'):
        checkpoint = state.read(wiki / '.kwiki/hook_scan.json', {})
        if event == 'session-start' or time.time() - checkpoint.get('ts', 0) >= 60:
            manifest.quick_hook_scan(wiki, deadline, cfg)
            state.write(wiki / '.kwiki/hook_scan.json', {'ts': time.time()})
        return injection(wiki)
    elif event in ('stop', 'session-end'):
        if cfg.get('transcripts') and payload.get('transcript_path'):
            path = Path(payload['transcript_path'])
            session = str(payload.get('session_id') or path)
            with state.mutex(wiki, timeout=.05):
                used = state.read(wiki / '.kwiki/transcripts.json', [])
                if session not in used and path.is_file():
                    sid = 'transcript/' + __import__('hashlib').sha256(session.encode()).hexdigest()[:16]
                    if not any(e.get('source_id') == sid for e in queue.events(wiki)):
                        queue.add(wiki, 'transcript', sid, path, 'hook')
                    used.append(session)
                    state.write(wiki / '.kwiki/transcripts.json', used)
        count = len(queue.pending(wiki))
        if count:
            state.write(wiki / '.kwiki/pending', {'count': count, 'ts': time.time()})
    return None
