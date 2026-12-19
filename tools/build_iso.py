# -*- coding: utf-8 -*-
"""원본 XISO 사본 끝에 바뀐 파일을 붙이고 폴더 항목(시작 섹터·크기)만 고침 (12-19, mechassault build_iso 옮김)
  python tools/build_iso.py <원본 iso> <출력 iso> — work/build/ 의 default.xbe · dialog.tlk · miniglobaldx.rim · subglobaldx.rim"""
import os, shutil, struct, sys, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xiso import Xiso, entry_offsets
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W = lambda *p: os.path.join(ROOT, 'work', *p)
REPL = [('default.xbe', W('build', 'default.xbe'), W('disc', 'default.xbe')),
        ('dialog.tlk', W('build', 'dialog.tlk'), W('disc', 'dialog.tlk')),
        ('rimsxbox\\miniglobaldx.rim', W('build', 'miniglobaldx.rim'), W('disc', 'rimsxbox', 'miniglobaldx.rim')),
        ('rimsxbox\\subglobaldx.rim', W('build', 'subglobaldx.rim'), W('disc', 'rimsxbox', 'subglobaldx.rim')),
        ('dataxbox\\gui.bif', W('build', 'gui.bif'), W('disc', 'dataxbox', 'gui.bif')),
        ('chitin.key', W('build', 'chitin.key'), W('disc', 'chitin.key'))]
import glob as _g                         # 12-19: 한글 자막을 구운 동영상(tools/movsub.py → work/build/movies/)
for _m in sorted(_g.glob(W('build', 'movies', '*.xmv'))):
    _n = os.path.basename(_m); REPL.append(('movies\\' + _n, _m, W('movies', _n)))
src, dst = sys.argv[1:3]; assert os.path.abspath(src) != os.path.abspath(dst)
x = Xiso(src); E = entry_offsets(x); F = x.files()
size = os.path.getsize(src); assert size % 2048 == 0
shutil.copyfile(src, dst); end = size; done = []
with open(dst, 'r+b') as f:
    for path, newp, oldp in REPL:
        new = open(newp, 'rb').read(); old = open(oldp, 'rb').read()
        key = [k for k in F if k.lower() == path.lower()]; assert len(key) == 1, (path, key[:3]); key = key[0]
        eo = E[key]; o, n = F[key]; x.f.seek(o); assert n == len(old) and x.f.read(n) == old, ('원본이 다름', path)
        f.seek(end); f.write(new + b'\0' * (-len(new) % 2048))
        f.seek(eo + 4); f.write(struct.pack('<II', end // 2048, len(new)))
        end += len(new) + (-len(new) % 2048); done.append((key, new))
a, b = Xiso(src).files(), Xiso(dst).files()
y = Xiso(dst)
for key, new in done:
    o, n = b[key]; y.f.seek(o); assert y.f.read(n) == new, key
assert set(a) == set(b) and all(a[k] == b[k] for k in a if k not in dict(done))
print('바뀐 파일', len(done), '· ISO', os.path.getsize(dst))
