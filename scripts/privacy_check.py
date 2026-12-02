#!/usr/bin/env python3
"""공개 전 민감 문자열 검사. 사용자별 금칙어는 deny 파일로 받는다."""
import argparse
import ipaddress
import re
from pathlib import Path

PATTERNS = {
    'email': re.compile(r'[A-Za-z0-9_.+%-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}'),
    'home': re.compile('/' + r'(?:Users|home)/[^\s/<>]+'),
    'key': re.compile(r'\b(?:sk' + r'-[A-Za-z0-9_-]+|gh[po]_[A-Za-z0-9]+|[0-9a-fA-F]{32}\.[A-Za-z0-9_-]+)\b'),
    'ip': re.compile(r'(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w.])|(?<![\w:])(?:[0-9a-fA-F]{0,4}:){2,7}[0-9a-fA-F]{0,4}(?![\w:])')
}


def inspect(root, deny=()):
    root = Path(root)
    paths = [root] if root.is_file() else sorted(p for p in root.rglob('*') if p.is_file() and not p.is_symlink() and '.git' not in p.relative_to(root).parts and '__pycache__' not in p.parts)
    findings = []
    for p in paths:
        try:
            text = p.read_bytes().decode('utf-8')
        except (UnicodeError, OSError):
            continue
        for n, line in enumerate(text.splitlines(), 1):
            for kind, pattern in PATTERNS.items():
                for m in pattern.finditer(line):
                    s = m.group()
                    if kind == 'email' and (s.lower() == 'noreply@anthropic.com' or s.rsplit('@', 1)[-1].lower() in ('example.com', 'example.org')):
                        continue
                    if kind == 'ip':
                        try:
                            ip = ipaddress.ip_address(s)
                        except ValueError:
                            continue
                        networks = [ipaddress.ip_network((n, bits)) for n, bits in ((167772160, 8), (2886729728, 12), (3232235520, 16), (1681915904, 10))] + [ipaddress.ip_network((int('fc' + '0' * 30, 16), 7))]
                        if not any(ip.version == net.version and ip in net for net in networks):
                            continue
                    findings.append((str(p), n, kind))
                    break
            if any(word.casefold() in line.casefold() for word in deny if word):
                findings.append((str(p), n, 'deny'))
    return findings


def main():
    p = argparse.ArgumentParser()
    p.add_argument('folder'); p.add_argument('--deny-file')
    a = p.parse_args()
    deny = Path(a.deny_file).read_text(encoding='utf-8').splitlines() if a.deny_file else []
    hits = inspect(a.folder, deny)
    for file, line, kind in hits:
        print('{}:{}:{}'.format(file, line, kind))
    return int(bool(hits))


if __name__ == '__main__':
    raise SystemExit(main())
