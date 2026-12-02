"""Secret detection without returning secret values to callers."""
import re
from collections import Counter

PATTERNS = [(name, re.compile(pattern, flags)) for name, pattern, flags in [
    ('private_key', r'-----BEGIN ([A-Z0-9 ]*PRIVATE KEY)-----.*?-----END \1-----', re.S),
    ('anthropic', r'\bsk-ant-[A-Za-z0-9_-]+', 0),
    ('openai', r'\bsk-[A-Za-z0-9_-]{20,}', 0),
    ('github', r'\b(?:gh[pos]_|github_pat_)[A-Za-z0-9_]{20,}', 0),
    ('aws', r'\bAKIA[0-9A-Z]{16}\b', 0),
    ('google', r'\bAIza[0-9A-Za-z_-]{35}\b', 0),
    ('slack', r'\bxox[baprs]-[A-Za-z0-9-]+', 0),
    ('huggingface', r'\bhf_[A-Za-z0-9]{30,}\b', 0),
    ('gitlab', r'\bglpat-[A-Za-z0-9_-]+', 0),
    ('jwt', r'\beyJ[A-Za-z0-9_-]*\.eyJ[A-Za-z0-9_-]*\.[A-Za-z0-9_-]+', 0),
    ('bearer', r'\bBearer\s+(?P<value>[A-Za-z0-9_\-+/.=]{20,})', re.I),
    ('telegram', r'\b\d{8,10}:[A-Za-z0-9_-]{35}\b', 0),
    ('assignment', r'(?<![\w-])(?:password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key|비밀번호|암호)[\"\']?\s*[:=]\s*[\"\']?(?P<value>[A-Za-z0-9_\-+/=.]{12,})', re.I),
]]


def _matches(text):
    spans = []
    for kind, pattern in PATTERNS:
        for match in pattern.finditer(text):
            start, end = match.span('value') if 'value' in pattern.groupindex else match.span()
            value = text[start:end]
            if kind == 'assignment' and not (re.search('[A-Za-z]', value) and re.search('[0-9]', value)):
                continue
            if any(start < b and end > a for a, b, _ in spans):
                continue
            spans.append((start, end, kind))
    return sorted(spans)


def redact(text):
    counts = Counter()
    for start, end, kind in reversed(_matches(text)):
        text = text[:start] + '[REDACTED:' + kind + ']' + text[end:]
        counts[kind] += 1
    return text, dict(counts)


def find(text):
    return [(text.count('\n', 0, start) + 1, kind) for start, _, kind in _matches(text)]
