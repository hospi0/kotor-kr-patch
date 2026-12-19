# -*- coding: utf-8 -*-
r"""xbased 스테이트(.hxs) → 램 평면 덤프 (2026-12-17)
  머리 0x115~ 구역표 0x20 B(이름 4 · 판 4 · 위치 8 · 크기 8 · crc …). «RAM » 구역 = u32 램 크기(64MB) · u32 조각 0x10000 ·
  조각마다 u8 깃발 — 0 = 빈 조각(뒤 없음) · 1 = u32 길이 + zlib
  python tools/hxs.py <slot.hxs> <출력.bin>"""
import struct, sys, zlib


def ram(d):
    o = d.find(b'RAM ', 0x100, 0x400); ver, off, size = struct.unpack_from('<IQQ', d, o + 4)
    p = off; total, chunk = struct.unpack_from('<II', d, p); p += 8; out = bytearray()
    while len(out) < total:
        fl = d[p]; p += 1
        if fl == 0: out += bytes(chunk); continue                     # 0 = 빈 조각(길이 없음)
        if fl == 2: out += d[p:p + chunk]; p += chunk; continue       # 2 = 압축 안 한 조각(2026-12-17 세가 GT)
        assert fl == 1, (hex(p), fl)
        n = struct.unpack_from('<I', d, p)[0]; p += 4; out += zlib.decompress(d[p:p + n]); p += n
    assert len(out) == total and p <= off + size, (len(out), total, hex(p), hex(off + size))
    return bytes(out)


if __name__ == '__main__':
    r = ram(open(sys.argv[1], 'rb').read()); open(sys.argv[2], 'wb').write(r); print(len(r))


class XMem:
    """«VM  » 구역: u32 크기 · u32 개수 · (가상 쪽, 물리 쪽, 깃발) 12 B — 램 덤프와 같이 써서 가상 주소 읽기"""
    def __init__(self, hxs):
        d = open(hxs, 'rb').read(); self.r = ram(d)
        o = d.find(b'VM  ', 0x100, 0x400); ver, off, size = struct.unpack_from('<IQQ', d, o + 4)
        tot, n = struct.unpack_from('<II', d, off); self.m = {}
        for k in range(n):                                              # 앞쪽 목록(이미지 등)
            va, pa, fl = struct.unpack_from('<III', d, off + 8 + 12 * k); self.m[va & ~0xFFF] = pa & ~0xFFF
        q = off + 8 + 12 * n + 0x4000                                   # 쪽마다 깃발 1 B(16384) 뒤 = 물리 쪽 → 가상 쪽 u32 배열(MechAssault 실측)
        for i, va in enumerate(struct.unpack_from('<16384I', d, q)):
            if va and va != 0xFFFFFFFF: self.m.setdefault(va & ~0xFFF, i << 12)

    def read(self, va, n):
        out = bytearray()
        while n > 0:
            k = min(n, 0x1000 - (va & 0xFFF)); pa = self.m.get(va & ~0xFFF)
            out += self.r[pa + (va & 0xFFF):pa + (va & 0xFFF) + k] if pa is not None else bytes(k); va += k; n -= k
        return bytes(out)

    def u32(self, va): return struct.unpack('<I', self.read(va, 4))[0]
