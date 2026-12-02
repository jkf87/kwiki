from pathlib import Path
from .paths import resource
from . import state
START = '<!-- kwiki:start -->'
END = '<!-- kwiki:end -->'


def render(wiki, target=None):
    body = resource('templates', 'AGENTS.snippet.md', '자료 질문은 위키의 SKILL.md와 _index.md부터 읽고 출처를 인용하세요. 변경 자료는 `kwiki sync`로 처리하세요.').replace('{{WIKI}}', str(wiki)).replace('{{wiki}}', str(wiki)).replace('<wiki>', str(wiki))
    # 템플릿이 표시를 포함해도 한 쌍만 둔다.
    body = body.replace(START, '').replace(END, '').strip()
    block = START + '\n' + body + '\n' + END
    if target:
        p = Path(target)
        old = p.read_text(encoding='utf-8') if p.exists() else ''
        if START in old and END in old:
            a, rest = old.split(START, 1)
            _, z = rest.split(END, 1)
            new = a + block + z
        elif START in old or END in old:
            raise ValueError('AGENTS 표시 쌍이 불완전합니다')
        else:
            new = old.rstrip() + '\n\n' + block + '\n'
        state.atomic(p, new)
    return block
