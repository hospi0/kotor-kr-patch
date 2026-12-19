# -*- coding: utf-8 -*-
r"""화자 표(12-19) — 모든 dlg 의 EntryList(NPC 줄: Speaker 태그, 비면 대화 주인)·ReplyList(주인공 줄)
  → work/speakers.json: {strref: [[dlg, 'npc'|'pc', speaker 태그]]}
  · 다른 dlg 에도 같은 번호가 나올 수 있어 목록으로 둠
  python tools/speakers.py"""
import collections, glob, json, os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE); import aurora


def dlg_lines(d):
    so, sc, fo, fc, lo, lc, fdo, fds, fio, fis, lio, lis = struct.unpack_from('<12I', d, 8)
    labels = [d[lo + 16 * i:lo + 16 * i + 16].rstrip(b'\0').decode('latin1') for i in range(lc)]
    out = []
    for si in range(sc):
        typ, di, n = struct.unpack_from('<3I', d, so + 12 * si)
        idx = [di] if n == 1 else [struct.unpack_from('<I', d, fio + di + 4 * k)[0] for k in range(n)]
        f = {}
        for i in idx:
            t, li, v = struct.unpack_from('<3I', d, fo + 12 * i)
            f[labels[li]] = (t, v)
        if 'Text' not in f or f['Text'][0] != 12:
            continue
        sref = struct.unpack_from('<I', d, fdo + f['Text'][1] + 4)[0]
        if sref == 0xFFFFFFFF:
            continue
        if 'RepliesList' in f:
            spk = ''
            if 'Speaker' in f and f['Speaker'][0] == 10:
                m, = struct.unpack_from('<I', d, fdo + f['Speaker'][1]); spk = d[fdo + f['Speaker'][1] + 4:fdo + f['Speaker'][1] + 4 + m].decode('latin1')
            out.append((sref, 'npc', spk))
        elif 'EntriesList' in f:
            out.append((sref, 'pc', ''))
    return out


def main():
    W = os.path.join(ROOT, 'work'); seen = set(); res = []
    R = aurora.Res(os.path.join(W, 'disc', 'chitin.key'), os.path.join(W, 'disc'))
    for (n, t), (b, i) in R.k.res.items():
        if aurora.tname(t) == 'dlg':
            res.append((n, R.bif(b).get(i)))
    for p in glob.glob(os.path.join(W, 'disc', '**', '*.*'), recursive=True):
        if p.lower().endswith(('.rim', '.erf', '.mod')) and 'SWRC' not in p:
            try: r = aurora.Rim(p)
            except Exception: continue
            for (n, t), d in r.res.items():
                if aurora.tname(t) == 'dlg':
                    res.append((n, d))
    m = collections.defaultdict(list); bad = 0
    for n, d in res:
        n = n.decode('latin1') if isinstance(n, bytes) else n
        try: L = dlg_lines(d)
        except Exception: bad += 1; continue
        for sref, role, spk in L:
            k = (n, role, spk.lower())
            if k not in m[sref]: m[sref].append(k)
    json.dump(m, open(os.path.join(W, 'speakers.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    print('dlg %d개(못 읽음 %d) · 번호 %d개 · npc %d · pc %d' % (len(res), bad, len(m),
          sum(1 for v in m.values() if any(x[1] == 'npc' for x in v)), sum(1 for v in m.values() if any(x[1] == 'pc' for x in v))))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); main()
