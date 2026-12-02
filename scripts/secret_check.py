#!/usr/bin/env python3
"""Print locations and categories only, never secret values."""
import argparse
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kwiki.redact import find


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('wiki', type=Path)
    parser.add_argument('--state', action='store_true')
    args = parser.parse_args()
    files = {p for p in args.wiki.rglob('*.md') if '.kwiki' not in p.relative_to(args.wiki).parts and p.is_file()}
    if args.state:
        for name in ('normalized', 'staging', 'batches'):
            files.update(p for p in (args.wiki / '.kwiki' / name).rglob('*') if p.is_file())
    found = False
    for path in sorted(files):
        for line, kind in find(path.read_text(encoding='utf-8', errors='replace')):
            print(f'{path}:{line}:{kind}')
            found = True
    if not found:
        print(f'비밀 0건 (파일 {len(files)}개)')
    return int(found)


if __name__ == '__main__':
    sys.exit(main())
