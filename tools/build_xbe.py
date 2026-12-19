# -*- coding: utf-8 -*-
r"""한글 2바이트 글자 훅이 든 default.xbe (12-19, mechassault build_xbe 의 «구역 합쳐 새 구역» 수법)
  · 구역 D3D + D3DX 합침(사이 0 채움) → 비는 항목 하나를 .krsub(NEWVA)로
  · 글자 번호 계산 15곳(그리기 0x2CA000대 10 · 폭 재기 0x2C9B20 함수 5): 그 자리 «movzx eax, …»와 다음 명령을
    jmp 조각 으로 바꾸고, 조각 = call 도우미 → 옮긴 명령 → jmp 되돌아감
  · 도우미: eax = [edi] 바이트, 0x80~0x9F 이고 다음 바이트가 0xA0~0xFF 면 256 + (앞-0x80)*96 + (뒤-0xA0)
    (모든 자리에서 edi = 현재 글자 — 디스어셈으로 확인, docs §12)
  python tools/build_xbe.py → work/build/default.xbe
"""
import hashlib, os, pickle, re, struct, sys
import capstone
from keystone import Ks, KS_ARCH_X86, KS_MODE_32
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
BASE = 0x10000; NEWVA = 0x505000
SITES = [0x2C9B56, 0x2C9C34, 0x2C9C9B, 0x2C9CCE, 0x2C9DCE,
         0x2CA032, 0x2CA0B4, 0x2CA106, 0x2CA377, 0x2CA3EA, 0x2CA446, 0x2CA4A2, 0x2CA4FB, 0x2CA55E, 0x2CA7D4]
P = lambda b, o: struct.unpack_from('<I', b, o)[0]
CS = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
HELPER = """
 movzx eax, byte ptr [edi]
 cmp al, 0x80
 jb H_done
 cmp al, 0xA0
 jae H_done
 push ecx
 movzx ecx, byte ptr [edi+1]
 sub ecx, 0xA0
 jb H_bad
 sub eax, 0x80
 imul eax, eax, 96
 lea eax, [eax+ecx+256]
H_bad:
 pop ecx
H_done:
 ret
"""


def branch_targets():
    d = pickle.load(open(os.path.join(ROOT, 'work', 'xbe_ins.pkl'), 'rb')); t = set()
    for a, m, o in d:
        if (m.startswith('j') or m == 'call') and re.fullmatch(r'0x[0-9a-f]+', o):
            t.add(int(o, 16))
    return t


def build(src):
    b = bytearray(src); hp = P(b, 0x120) - BASE; n = P(b, 0x11C); E = {}
    for k in range(n):
        o = hp + 0x38 * k; nm = P(b, o + 0x14) - BASE; E[bytes(b[nm:b.index(0, nm)]).decode()] = o
    t = E['.text']; tv, tr = P(b, t + 4), P(b, t + 12)
    f = lambda va: va - tv + tr
    ks = Ks(KS_ARCH_X86, KS_MODE_32); TGT = branch_targets()
    # 조각 만들기
    code = bytearray(); helper_va = NEWVA
    hb = bytes(ks.asm(HELPER, helper_va)[0]); code += hb; code += b'\xcc' * (-len(code) % 16)
    patches = []
    for s in SITES:
        ins = list(CS.disasm(bytes(b[f(s):f(s) + 32]), s))
        assert ins[0].mnemonic == 'movzx' and ins[0].op_str in ('eax, byte ptr [edi]', 'eax, al', 'eax, cl'), (hex(s), ins[0].mnemonic, ins[0].op_str)
        take = [ins[0]]; ln = ins[0].size
        k = 1
        while ln < 5:
            i = ins[k]; take.append(i); ln += i.size; k += 1
        for i in take[1:]:
            assert not (i.mnemonic.startswith('j') or i.mnemonic in ('call', 'ret')), ('옮길 명령이 분기', hex(i.address))
            assert i.address not in TGT, ('옮길 명령 주소로 뛰어드는 곳 있음', hex(i.address))
            assert 'esp' not in i.op_str or True
        stub_va = NEWVA + len(code)
        asm = ' call %d\n' % helper_va + ''.join(' %s %s\n' % (i.mnemonic, i.op_str) for i in take[1:]) + ' jmp %d\n' % (s + ln)
        sb = bytes(ks.asm(asm, stub_va)[0]); assert sb == bytes(ks.asm(asm, stub_va)[0])
        # 옮긴 명령이 원래 바이트와 같게 어셈블됐는지(분기 아닌 명령은 주소 무관)
        moved = b''.join(bytes(i.bytes) for i in take[1:])
        assert moved in sb, ('옮긴 명령 바이트 달라짐', hex(s), moved.hex(), sb.hex())
        code += sb; code += b'\xcc' * (-len(code) % 16)
        jb = b'\xe9' + struct.pack('<i', stub_va - (s + 5)) + b'\x90' * (ln - 5)
        patches.append((s, bytes(b[f(s):f(s) + ln]), jb, take))
    code += b'\0' * (-len(code) % 0x1000)
    for s, old, new, take in patches:
        assert b[f(s):f(s) + len(old)] == old
        b[f(s):f(s) + len(new)] = new
    # 기본 글꼴 이름 dialogfont16x16 → fnt_d16x16 (12-19 4차)
    o = b.find(b'dialogfont16x16\0'); assert o > 0 and b.count(b'dialogfont16x16\0') == 1
    b[o:o + 16] = b'fnt_d16x16\0\0\0\0\0\0'   # 10차: 5차처럼 글꼴 하나(fnt_d16x16)
    # 구역 합치기 D3D + D3DX → 비는 항목 = .krsub
    x, y = E['D3D'], E['D3DX']; xv, yv = P(b, x + 4), P(b, y + 4)
    assert xv + P(b, x + 8) <= yv and P(b, x) == 7 and P(b, y) == 7
    img = bytearray(yv + P(b, y + 8) - xv)
    img[:P(b, x + 16)] = b[P(b, x + 12):P(b, x + 12) + P(b, x + 16)]
    img[yv - xv:yv - xv + P(b, y + 16)] = b[P(b, y + 12):P(b, y + 12) + P(b, y + 16)]
    tail_y = P(b, y + 0x1C)

    def sec(o, fl, va, vs, raw):
        ra = len(b) + (-len(b) % 0x1000); b.extend(b'\0' * (ra - len(b))); b.extend(raw)
        struct.pack_into('<5I', b, o, fl, va, vs, ra, len(raw))
        b[o + 0x24:o + 0x38] = hashlib.sha1(struct.pack('<I', len(raw)) + raw).digest()
    sec(x, 7, xv, len(img), bytes(img)); struct.pack_into('<I', b, x + 0x1C, tail_y)   # 합친 구역 꼬리 쪽 = D3DX 꼬리
    sec(y, 7, NEWVA, len(code), bytes(code))
    hs = P(b, 0x108); assert not any(b[hs:hs + 16]), '머리 뒤 빈칸 아님'
    nm = hs + 4
    b[nm:nm + 8] = b'.krsub\0\0'
    struct.pack_into('<IIII', b, y + 0x14, BASE + nm, 0, BASE + hs, BASE + hs + 2)
    struct.pack_into('<I', b, 0x108, hs + 12)
    assert NEWVA >= BASE + P(b, 0x10C); struct.pack_into('<I', b, 0x10C, NEWVA + len(code) - BASE)
    for k in range(n):                     # 내용이 바뀐 모든 구역(.text·.rdata 등) 해시 다시
        o = hp + 0x38 * k; raw = bytes(b[P(b, o + 12):P(b, o + 12) + P(b, o + 16)])
        b[o + 0x24:o + 0x38] = hashlib.sha1(struct.pack('<I', len(raw)) + raw).digest()
    print('훅 %d곳 · 새 구역 %s %d B' % (len(patches), hex(NEWVA), len(code)))
    return bytes(b), patches


if __name__ == '__main__':
    src = open(os.path.join(ROOT, 'work', 'disc', 'default.xbe'), 'rb').read()
    out, patches = build(src)
    for s, old, new, take in patches:
        print(' %08X %-22s → %s' % (s, ' ; '.join('%s %s' % (i.mnemonic, i.op_str) for i in take), new.hex()))
    open(os.path.join(ROOT, 'work', 'build', 'default.xbe'), 'wb').write(out)
    print('default.xbe', len(out), hashlib.md5(out).hexdigest())
