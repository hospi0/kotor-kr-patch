# -*- coding: utf-8 -*-
r"""default.xbe 읽기·가상주소 변환·디스어셈 (2026-12-15)"""
import struct, os
import capstone
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = open(os.path.join(ROOT, "work", "disc", "default.xbe"), 'rb').read()
BASE = struct.unpack_from('<I', D, 0x104)[0]
SECS = []
for i in range(struct.unpack_from('<I', D, 0x11C)[0]):
    fl, va, vs, ra, rs, na = struct.unpack_from('<IIIIII', D, struct.unpack_from('<I', D, 0x120)[0] - BASE + i * 56)
    SECS.append((va, vs, ra, rs))
CS = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)


def v2f(va):
    for v, vs, ra, rs in SECS:
        if v <= va < v + rs: return ra + va - v


def f2v(o):
    for v, vs, ra, rs in SECS:
        if ra <= o < ra + rs: return v + o - ra


def rd(va, n): o = v2f(va); return D[o:o + n]
def u32(va): return struct.unpack('<I', rd(va, 4))[0]
def cstr(va, n=80): return rd(va, n).split(b'\0')[0].decode('latin1')


def dis(va, n=0x80):
    out = []
    for i in CS.disasm(rd(va, n), va):
        s = '%08X  %-8s %s' % (i.address, i.mnemonic, i.op_str)
        for tok in i.op_str.replace(',', ' ').split():
            try:
                x = int(tok, 16)
                if 0x11000 <= x < 0x400000 and v2f(x) and all(32 <= c < 127 for c in rd(x, 4)): s += '   ; "%s"' % cstr(x, 60)
            except ValueError: pass
        out.append(s)
    return '\n'.join(out)


def refs(va):
    p = struct.pack('<I', va); out = []; i = D.find(p)
    while i >= 0:
        v = f2v(i)
        if v: out.append(v)
        i = D.find(p, i + 1)
    return out


def func_start(va):
    """간단: 앞쪽 CC/C3 뒤 push ebp 또는 sub esp 등 — 거꾸로 훑어 패딩 뒤 첫 바이트"""
    o = v2f(va)
    while o > 0 and not (D[o - 1] in (0xCC, 0x90) and D[o - 2] in (0xCC, 0x90, 0xC3)) and not (D[o - 1] == 0xC3 and D[o] in (0x55, 0x83, 0x56, 0x53, 0x51, 0x6A, 0x8B, 0x81, 0xA1)):
        o -= 1
    return f2v(o)
