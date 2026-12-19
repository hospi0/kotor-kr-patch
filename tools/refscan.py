# -*- coding: utf-8 -*-
r"""tlk 번호 참조 모으기(2026-12-18) — GFF(survey_gff.json) + 2DA 칸 + NCS 정수 상수 + xbe 명령 즉치값
  → work/refs.json {번호: [출처…]} · work/unused.tsv(어디서도 안 가리키는 tlk 줄)
  ⚠2DA·NCS·xbe 는 «정수면 다 참조로 침»(넉넉하게) — 안 쓰는 줄 후보는 빼도 되는 줄의 «아래쪽 추정»
  python tools/refscan.py"""
import sys, os, json, pickle, struct, re, collections
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE); import aurora, capstone


def twoda(d):
    """2DA V2.b → 칸 문자열들"""
    assert d[:9] == b'2DA V2.b\n', d[:9]
    p = d.index(b'\0', 9); cols = d[9:p].split(b'\t')[:-1] if d[9:p].endswith(b'\t') else d[9:p].split(b'\t'); p += 1
    nr, = struct.unpack_from('<I', d, p); p += 4
    for _ in range(nr): p = d.index(b'\t', p) + 1
    nc = len(cols); offs = struct.unpack_from('<%dH' % (nr * nc), d, p); p += 2 * nr * nc
    ds, = struct.unpack_from('<H', d, p); p += 2; data = d[p:p + ds]
    return cols, [data[o:data.index(b'\0', o)] for o in offs]


def main():
    W = os.path.join(ROOT, 'work')
    T = aurora.tlk(os.path.join(W, 'disc', [f for f in os.listdir(os.path.join(W, 'disc')) if f.lower() == 'dialog.tlk'][0]))
    N = len(T); src = collections.defaultdict(set)
    S = json.load(open(os.path.join(W, 'survey_gff.json'), encoding='utf-8'))
    for k in S['refs']: src[int(k)].add('gff')
    R = pickle.load(open(os.path.join(W, 'res_2da_ncs.pkl'), 'rb'))
    for h, (w, n, tn, d) in R.items():
        if tn == '2da':
            try: cols, cells = twoda(d)
            except Exception as e: print('2da 못 읽음', n, e); continue
            for c in cells:
                if c.isdigit() and int(c) < N: src[int(c)].add('2da')
        elif tn == 'ncs':
            for m in re.finditer(rb'\x04\x03(....)', d, re.S):
                v = struct.unpack('>i', m.group(1))[0]
                if 0 <= v < N: src[v].add('ncs')
    xbe = open(os.path.join(W, 'disc', 'default.xbe'), 'rb').read()
    cs = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32); cs.skipdata = True
    base = struct.unpack_from('<I', xbe, 0x104)[0]; hp = struct.unpack_from('<I', xbe, 0x120)[0] - base
    for i in range(struct.unpack_from('<I', xbe, 0x11C)[0]):
        fl, va, vs, ra, rs, na = struct.unpack_from('<6I', xbe, hp + 56 * i)
        if not fl & 4: continue
        for ins in cs.disasm(xbe[ra:ra + rs], va):
            for tok in re.findall(r'\b(0x[0-9a-f]+|\d+)\b', ins.op_str):
                v = int(tok, 0)
                if 0 < v < N: src[v].add('xbe')
    for i in range(struct.unpack_from('<I', xbe, 0x11C)[0]):          # 데이터 섹션 u32 (strref 표)
        fl, va, vs, ra, rs, na = struct.unpack_from('<6I', xbe, hp + 56 * i)
        if fl & 4: continue
        for o in range(ra, ra + rs - 3, 4):
            v, = struct.unpack_from('<I', xbe, o)
            if 0 < v < N: src[v].add('xbe_data')
    used = {i for i in src}
    rows = [(i, s.decode('latin1')) for i, (f, snd, s) in enumerate(T) if s.strip() and i not in used]
    json.dump({str(k): sorted(v) for k, v in src.items()}, open(os.path.join(W, 'refs.json'), 'w'))
    with open(os.path.join(W, 'unused.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        for i, s in rows: f.write('T%d\t%s\n' % (i, s.replace('\n', '\\n')))
    only = collections.Counter(next(iter(v)) for v in src.values() if len(v) == 1)
    print('tlk', N, '· 참조된 번호', len(used), '(출처 하나뿐:', dict(only), ') · 글 있는데 참조 없는 줄', len(rows), '· 바이트', sum(len(s) for i, s in rows))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); main()
