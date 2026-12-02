import re
from pathlib import Path
from . import state


def evaluate(questions, answers, k=3, prepare=False):
    if k < 1:
        raise ValueError('k는 1 이상이어야 합니다')
    qs = state.read(questions)['questions']
    answers = Path(answers)
    answers.mkdir(parents=True, exist_ok=True)
    judgments = state.read(answers / 'judgments.json', {})
    rows = []
    for q in qs:
        qid = q['id']
        if not re.fullmatch(r'[A-Za-z0-9_-]+', qid):
            raise ValueError('안전하지 않은 문항 ID')
        if prepare:
            for n in range(1, k + 1):
                p = answers / (qid + '.run' + str(n) + '.md')
                if not p.exists():
                    state.atomic(p, '')
            continue
        runs = []
        for n in range(1, k + 1):
            p = answers / (qid + '.run' + str(n) + '.md')
            runs.append(p.read_text(encoding='utf-8') if p.exists() else '')
        hits, judged, unscored = [], 0, 0
        for item in q['key']:
            patterns = item.get('match', [])
            if patterns:
                scores = [any(re.search(pat, text, re.I) for pat in patterns) for text in runs]
            else:
                judged += 1
                scores = [judgments.get(item['id'], {}).get(str(n)) for n in range(1, k + 1)]
                if any(s is None for s in scores):
                    unscored += 1
            hits.append(scores)
        total = len(hits)
        run_hits = [sum(h[n] is True for h in hits) for n in range(k)]
        rows.append(dict(id=qid, total=total, all_hits=sum(all(s is True for s in h) for h in hits),
                         run_hits=run_hits, judged=judged, unscored=unscored))
    if prepare:
        return {'instructions': '각 run을 독립 실행하고 위키만 읽어 빈 답안지에 답하세요. 가능하면 run마다 새 서브에이전트를 사용하세요.', 'questions': len(qs), 'k': k}
    total = sum(r['total'] for r in rows)
    all_hits = sum(r['all_hits'] for r in rows)
    run_hits = [sum(r['run_hits'][n] for r in rows) for n in range(k)]
    for r in rows:
        r['recall_k'] = r['all_hits'] / r['total'] if r['total'] else 0
        r['mean_recall'] = sum(r['run_hits']) / (k * r['total']) if r['total'] else 0
    return dict(questions=rows, total=total, all_hits=all_hits, recall_k=all_hits / total if total else 0,
                mean_recall=sum(run_hits) / (k * total) if total else 0, run_hits=run_hits,
                judged=sum(r['judged'] for r in rows), unscored=sum(r['unscored'] for r in rows), k=k)


def table(result):
    if 'instructions' in result:
        return result['instructions']
    lines = ['| 문항 | 항목 | Recall^k | run 평균 recall | 판정자 채점 | 미채점 |', '|---|---:|---:|---:|---:|---:|']
    for r in result['questions'] + [dict(result, id='전체')]:
        lines.append('| {id} | {total} | {recall_k:.3f} | {mean_recall:.3f} | {judged} | {unscored} |'.format(**r))
    return '\n'.join(lines)
