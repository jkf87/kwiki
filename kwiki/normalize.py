import shutil
import subprocess
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from .paths import warning
from . import redact, state


def convert(path):
    path = Path(path)
    ext = path.suffix.lower()
    if ext in ('.txt', '.md', '.csv'):
        data = path.read_bytes()
        for enc in ('utf-8-sig', 'cp949', 'latin-1'):
            try:
                return data.decode(enc)
            except UnicodeError:
                pass
    if ext in ('.docx', '.hwpx'):
        with zipfile.ZipFile(path) as z:
            infos = z.infolist()
            if len(infos) > 5000 or sum(i.file_size for i in infos) > 50 * 1024 * 1024:
                raise ValueError('압축 크기 또는 항목 수 상한 초과')
            names = sorted(i.filename for i in infos if (ext == '.docx' and i.filename == 'word/document.xml') or (ext == '.hwpx' and i.filename.startswith('Contents/section') and i.filename.endswith('.xml')))
            if not names:
                raise ValueError('문서 본문 XML 없음')
            out = []
            for name in names:
                data = z.read(name)
                safe = data.replace(b'\x00', b'').upper()
                if b'<!DOCTYPE' in safe or b'<!ENTITY' in safe:
                    raise ValueError('XML 엔티티 금지')
                tree = ET.fromstring(data)
                for elem in tree.iter():
                    if elem.tag.rsplit('}', 1)[-1] == 'p':
                        text = ''.join(''.join(e.itertext()) for e in elem.iter() if e.tag.rsplit('}', 1)[-1] == 't')
                        if text:
                            out.append(text)
            return '\n'.join(out)
    tool = {'.pdf': 'pdftotext', '.hwp': 'hwp5txt'}.get(ext)
    if tool:
        if not shutil.which(tool):
            raise ValueError('변환 도구 없음: ' + tool)
        args = [tool, str(path), '-'] if ext == '.pdf' else [tool, str(path)]
        try:
            return subprocess.run(args, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30).stdout.decode('utf-8')
        except (OSError, subprocess.SubprocessError, UnicodeError) as exc:
            raise ValueError('변환 실패: ' + str(exc)) from exc
    raise ValueError('지원하지 않는 확장자: ' + ext)


def document(path, sid, sha, lang='ko', wiki=None):
    text = '---\nsource_id: ' + sid + '\nformat: ' + Path(path).suffix + '\nsha256: ' + sha + '\n---\n\n' + warning(lang) + '\n\n' + convert(path)
    if wiki is None or state.read(wiki / '.kwiki/config.json', {}).get('redact', True):
        text, counts = redact.redact(text)
        if counts and wiki is not None:
            state.append(wiki / '.kwiki/log.jsonl', {'source_id': sid, 'redacted': counts})
    return text


def retryable(item):
    reason = item.get('skip_reason') or ''
    if '지원하지 않는 확장자' in reason:
        return False
    return item.get('status') == 'skipped' and any(label in reason for label in ('변환 도구 없음', '도구 없음', '변환 실패'))
