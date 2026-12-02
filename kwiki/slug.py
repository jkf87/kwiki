"""원문 이름과 위키 파일 이름에 쓰는 슬러그."""


def slug(name):
    name = str(name)
    dot = name.rfind('.')
    if dot > name.rfind('/'):
        name = name[:dot]
    return '-'.join(''.join(c if c.isalnum() else ' ' for c in name.lower()).split())
