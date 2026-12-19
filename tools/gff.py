# -*- coding: utf-8 -*-
r"""GFF V3.2 읽기 (2026-12-18) — 필드를 (경로, 라벨, 형, 값)으로 훑기
  형 10 CExoString · 12 CExoLocString(strref + 언어별 글) · 14 Struct · 15 List"""
import struct


def walk(d):
    """[(라벨, 형, 값)] — 12 는 (strref, [(언어id, 바이트)])"""
    sig = d[:8]
    if sig[4:8] != b'V3.2': raise ValueError('GFF 아님 %r' % sig)
    so, sc, fo, fc, lo, lc, fdo, fds, fio, fis, lio, lis = struct.unpack_from('<12I', d, 8)
    labels = [d[lo + 16 * i:lo + 16 * i + 16].rstrip(b'\0').decode('latin1') for i in range(lc)]
    out = []

    def field(i):
        if i >= fc: raise ValueError('필드 번호 밖 %d/%d' % (i, fc))
        t, li, v = struct.unpack_from('<3I', d, fo + 12 * i)
        lab = labels[li]
        if t == 10:
            n, = struct.unpack_from('<I', d, fdo + v); out.append((lab, t, d[fdo + v + 4:fdo + v + 4 + n]))
        elif t == 12:
            tot, sref, cnt = struct.unpack_from('<3I', d, fdo + v); p = fdo + v + 12; subs = []
            if cnt > 64: raise ValueError('언어 수 이상 %d' % cnt)
            for _ in range(cnt):
                sid, n = struct.unpack_from('<II', d, p); subs.append((sid, d[p + 8:p + 8 + n])); p += 8 + n
            out.append((lab, t, (sref, subs)))
        elif t == 14:
            struc(v)
        elif t == 15:
            n, = struct.unpack_from('<I', d, lio + v)
            if n > lis // 4: raise ValueError('목록 개수 이상 %d' % n)
            for k in range(n): struc(struct.unpack_from('<I', d, lio + v + 4 + 4 * k)[0])
        elif t in (4, 5):
            out.append((lab, t, v))

    seen = set()

    def struc(si):
        if si in seen: return
        if si >= sc: raise ValueError('구조 번호 밖 %d/%d' % (si, sc))
        seen.add(si)
        typ, di, n = struct.unpack_from('<3I', d, so + 12 * si)
        if n == 1: field(di)
        else:
            for k in range(n): field(struct.unpack_from('<I', d, fio + di + 4 * k)[0])

    struc(0)
    return sig, out


def structs(d):
    """[(구조 번호, {라벨: (형, 값)})] — 한 구조 안 필드끼리 묶어 봄(GUI TEXT·STRREF 짝 판정용)"""
    so, sc, fo, fc, lo, lc, fdo, fds, fio, fis, lio, lis = struct.unpack_from('<12I', d, 8)
    labels = [d[lo + 16 * i:lo + 16 * i + 16].rstrip(b'\0').decode('latin1') for i in range(lc)]
    out = []
    for si in range(sc):
        typ, di, n = struct.unpack_from('<3I', d, so + 12 * si)
        idx = [di] if n == 1 else [struct.unpack_from('<I', d, fio + di + 4 * k)[0] for k in range(n)]
        f = {}
        for i in idx:
            t, li, v = struct.unpack_from('<3I', d, fo + 12 * i)
            if t == 10:
                m, = struct.unpack_from('<I', d, fdo + v); v = d[fdo + v + 4:fdo + v + 4 + m]
            f[labels[li]] = (t, v)
        out.append((si, f))
    return out
