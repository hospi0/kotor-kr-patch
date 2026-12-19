# -*- coding: utf-8 -*-
r"""KOTOR(오딧세이 엔진) 묶음·글 읽기 (2026-12-18)
  KEY V1 / BIFF V1 / RIM V1.0 / ERF·MOD V1.0 / TLK V3.0
  python tools/aurora.py key <chitin.key> <bif 폴더>        — 자원 목록
  python tools/aurora.py get <chitin.key> <bif 폴더> <이름.확장자> <출력>"""
import os, struct, sys

TYPES = {1: 'bmp', 3: 'tga', 4: 'wav', 6: 'plt', 7: 'ini', 10: 'txt', 2002: 'mdl', 2009: 'nss', 2010: 'ncs', 2012: 'are',
         2013: 'set', 2014: 'ifo', 2015: 'bic', 2016: 'wok', 2017: '2da', 2018: 'tlk', 2022: 'txi', 2023: 'git', 2024: 'bti',
         2025: 'uti', 2026: 'btc', 2027: 'utc', 2029: 'dlg', 2030: 'itp', 2031: 'btt', 2032: 'utt', 2033: 'dds', 2035: 'uts',
         2036: 'ltr', 2037: 'gff', 2038: 'fac', 2039: 'bte', 2040: 'ute', 2041: 'btd', 2042: 'utd', 2043: 'btp', 2044: 'utp',
         2045: 'dft', 2046: 'gic', 2047: 'gui', 2048: 'css', 2049: 'ccs', 2050: 'btm', 2051: 'utm', 2052: 'dwk', 2053: 'pwk',
         2054: 'btg', 2055: 'utg', 2056: 'jrl', 2057: 'sav', 2058: 'utw', 2059: '4pc', 2060: 'ssf', 2061: 'hak', 2062: 'nwm',
         2063: 'bik', 2064: 'ndb', 2065: 'ptm', 2066: 'ptt', 3000: 'lyt', 3001: 'vis', 3002: 'rim', 3003: 'pth', 3004: 'lip',
         3005: 'bwm', 3006: 'txb', 3007: 'tpc', 3008: 'mdx', 3009: 'rsv', 3010: 'sig', 3011: 'xbx', 9997: 'erf', 9998: 'bif', 9999: 'key'}
EXT = {v: k for k, v in TYPES.items()}


def tname(t): return TYPES.get(t, 't%d' % t)


class Key:
    def __init__(self, path):
        d = self.d = open(path, 'rb').read(); assert d[:8] == b'KEY V1  ', d[:8]
        nb, nk, ob, ok = struct.unpack_from('<4I', d, 8)
        self.bifs = []
        for i in range(nb):
            sz, no, nl, dr = struct.unpack_from('<IIHH', d, ob + 12 * i)
            self.bifs.append(d[no:no + nl].rstrip(b'\0').decode('latin1').replace('\\', '/'))
        self.res = {}                                   # (이름, 형) → (bif 번호, 자원 번호)
        for i in range(nk):
            nm = d[ok + 22 * i:ok + 22 * i + 16].rstrip(b'\0').decode('latin1').lower()
            t, rid = struct.unpack_from('<HI', d, ok + 22 * i + 16)
            self.res[(nm, t)] = (rid >> 20, rid & 0xFFFFF)


class Bif:
    def __init__(self, path):
        self.f = open(path, 'rb'); h = self.f.read(20); assert h[:8] == b'BIFFV1  ', h[:8]
        nv, nf, ov = struct.unpack_from('<3I', h, 8); self.f.seek(ov); t = self.f.read(16 * nv)
        self.ent = {}
        for i in range(nv):
            rid, off, sz, ty = struct.unpack_from('<4I', t, 16 * i); self.ent[rid & 0xFFFFF] = (off, sz, ty)

    def get(self, idx):
        off, sz, ty = self.ent[idx]; self.f.seek(off); return self.f.read(sz)


class Rim:
    """RIM V1.0 / ERF·MOD V1.0 → {(이름, 형): 바이트}"""
    def __init__(self, path):
        d = open(path, 'rb').read(); self.magic = d[:8]; self.res = {}
        if d[:8] == b'RIM V1.0':
            n, ok = struct.unpack_from('<II', d, 12)
            for i in range(n):
                nm = d[ok + 32 * i:ok + 32 * i + 16].rstrip(b'\0').decode('latin1').lower()
                t, rid, off, sz = struct.unpack_from('<IIII', d, ok + 32 * i + 16)
                self.res[(nm, t)] = d[off:off + sz]
        else:
            assert d[4:8] == b'V1.0', d[:8]
            nl, ls, n, ol, ok, orl = struct.unpack_from('<6I', d, 8)
            for i in range(n):
                nm = d[ok + 24 * i:ok + 24 * i + 16].rstrip(b'\0').decode('latin1').lower()
                rid, t = struct.unpack_from('<IH', d, ok + 24 * i + 16)
                off, sz = struct.unpack_from('<II', d, orl + 8 * rid)
                self.res[(nm, t)] = d[off:off + sz]


def tlk(path):
    """[(깃발, 소리 이름, 글 바이트)]"""
    b = open(path, 'rb').read(); assert b[:8] == b'TLK V3.0'
    n, so = struct.unpack_from('<II', b, 12); out = []
    for i in range(n):
        fl, snd, vv, vp, off, ln, sl = struct.unpack_from('<I16sIIIIf', b, 20 + i * 40)
        out.append((fl, snd.rstrip(b'\0').decode('latin1'), b[so + off:so + off + ln] if fl & 1 else b''))
    return out


class Res:
    """chitin.key + bif 폴더 → 이름으로 꺼내기"""
    def __init__(self, key, root):
        self.k = Key(key); self.root = root; self.cache = {}

    def bif(self, i):
        if i not in self.cache: self.cache[i] = Bif(os.path.join(self.root, self.k.bifs[i]))
        return self.cache[i]

    def get(self, name, t):
        b, r = self.k.res[(name.lower(), EXT[t] if isinstance(t, str) else t)]; return self.bif(b).get(r)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if sys.argv[1] == 'key':
        k = Key(sys.argv[2])
        for (nm, t), (b, r) in sorted(k.res.items()): print('%-16s %-4s %s' % (nm, tname(t), k.bifs[b]))
    elif sys.argv[1] == 'get':
        R = Res(sys.argv[2], sys.argv[3]); n, e = sys.argv[4].rsplit('.', 1); open(sys.argv[5], 'wb').write(R.get(n, e))
