"""원자적 상태 저장과 짧은 상호배제."""
import contextlib
import json
import os
import tempfile
import time
from pathlib import Path


def read(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except FileNotFoundError:
        return default


def write(path, value):
    atomic(path, json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def atomic(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix='.tmp-')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


@contextlib.contextmanager
def mutex(wiki, timeout=12):
    path = Path(wiki) / '.kwiki/state.lock'
    start = time.monotonic()
    while True:
        try:
            fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.write(fd, str(time.time()).encode())
            identity = os.fstat(fd).st_ino
            os.close(fd)
            break
        except FileExistsError:
            try:
                if time.time() - path.stat().st_mtime > 10:
                    path.unlink()
                    continue
            except FileNotFoundError:
                continue
            if time.monotonic() - start > timeout:
                raise RuntimeError('상태 잠금 대기 시간 초과')
            time.sleep(.02)
    try:
        yield
    finally:
        try:
            if path.stat().st_ino == identity:
                path.unlink()
        except FileNotFoundError:
            pass


def append(path, value):
    data = (json.dumps(value, ensure_ascii=False) + '\n').encode()
    fd = os.open(str(path), os.O_CREAT | os.O_APPEND | os.O_WRONLY, 0o600)
    try:
        if os.write(fd, data) != len(data):
            raise OSError('짧은 추가 쓰기')
    finally:
        os.close(fd)
