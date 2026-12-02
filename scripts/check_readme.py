#!/usr/bin/env python3
"""README 문장·제목·숫자 검사.

    python3 scripts/check_readme.py README.md --sources examples NOTICE [이전 README 등]

숫자 출처에 이전 README 를 넣으려면 `git show <커밋>:README.md > old.md` 로 꺼내 --sources 에 더한다.

검사 세 가지. 하나라도 걸리면 종료코드 1.
1. 긴 문장: 설명 문장 25어절 초과, 번호 목록(절차) 문장 20어절 초과.
   표 칸, 코드 블록, `출처:` 줄은 세지 않는다. 인라인 코드 한 덩이는 한 어절로 센다.
2. 제목: 한글 제목과 Exhibit 제목이 평서문(…다)으로 끝나지 않음. 25어절 초과.
   허용 목록(문서 이름, Executive summary, English summary)은 건너뛴다.
3. 숫자: README 의 숫자 가운데 --sources 어디에도 없는 것.
   Exhibit 번호와 번호 목록의 번호는 세지 않는다.
"""
import argparse
import re
import sys
from pathlib import Path

ALLOWED_TITLES = {'kwiki', 'Executive summary', 'English summary'}
NUMBER = re.compile(r'\d+(?:[.,]\d+)*')
FENCE = re.compile(r'^\s*(```|~~~)')
LIST_NUM = re.compile(r'^\s*\d+\.\s+')
LIST_BULLET = re.compile(r'^\s*[-*]\s+')
EXHIBIT = re.compile(r'^\*\*Exhibit\s+\d+\.\s*(.*?)\*\*\s*$')
HANGUL = re.compile(r'[가-힣]')


def tokens(text):
    return {m.group(0).replace(',', '').rstrip('.') for m in NUMBER.finditer(text)}


def read_sources(paths):
    found = set()
    for raw in paths:
        p = Path(raw)
        files = [p] if p.is_file() else sorted(f for f in p.rglob('*') if f.is_file())
        for f in files:
            try:
                found |= tokens(f.read_text(encoding='utf-8'))
            except (UnicodeError, OSError):
                continue
    return found


def plain(line):
    line = re.sub(r'`[^`]*`', 'CODE', line)                 # 인라인 코드는 한 어절
    line = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', line)    # 링크는 보이는 글만
    line = re.sub(r'<[^>]+>', '', line)                     # HTML 태그
    return line.replace('**', '').strip()


def sentences(text):
    return [s.strip() for s in re.split(r'(?<=[.?!])\s+', text) if s.strip()]


def check(readme, sources):
    long_sentences, bad_titles = [], []
    prose_numbers = set()
    in_code = False
    for no, line in enumerate(Path(readme).read_text(encoding='utf-8').splitlines(), 1):
        if FENCE.match(line):
            in_code = not in_code
            continue
        if in_code:
            prose_numbers |= tokens(line)
            continue
        stripped = line.strip()
        if not stripped or stripped == '---' or stripped.startswith('<a '):
            continue
        exhibit = EXHIBIT.match(stripped)
        if stripped.startswith('#') or exhibit:
            title = exhibit.group(1) if exhibit else stripped.lstrip('#').strip()
            prose_numbers |= tokens(title)
            words = plain(title).split()
            if title in ALLOWED_TITLES:
                continue
            ending = re.sub(r'[)\s.]+$', '', plain(title))
            if HANGUL.search(title) and not ending.endswith('다'):
                bad_titles.append((no, '평서문으로 끝나지 않음', title))
            if len(words) > 25:
                bad_titles.append((no, '25어절 초과', title))
            continue
        numbered = bool(LIST_NUM.match(line))
        body = LIST_NUM.sub('', line) if numbered else LIST_BULLET.sub('', line)
        prose_numbers |= tokens(body)
        if stripped.startswith('|') or stripped.startswith('출처:'):
            continue
        limit = 20 if numbered else 25
        for sentence in sentences(plain(body)):
            count = len(sentence.split())
            if count > limit:
                long_sentences.append((no, count, limit, sentence))
    missing = sorted(prose_numbers - sources, key=lambda s: (len(s), s))
    return long_sentences, bad_titles, missing


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('readme')
    ap.add_argument('--sources', nargs='+', required=True)
    args = ap.parse_args(argv)
    long_sentences, bad_titles, missing = check(args.readme, read_sources(args.sources))
    for no, count, limit, sentence in long_sentences:
        print('긴 문장 %s:%d: %d어절(한도 %d): %s' % (args.readme, no, count, limit, sentence))
    for no, why, title in bad_titles:
        print('제목 %s:%d: %s: %s' % (args.readme, no, why, title))
    for number in missing:
        print('숫자 %s: 출처에 없음: %s' % (args.readme, number))
    print('긴 문장 %d · 제목 %d · 출처에 없는 숫자 %d' % (len(long_sentences), len(bad_titles), len(missing)))
    return 1 if long_sentences or bad_titles or missing else 0


if __name__ == '__main__':
    sys.exit(main())
