# -*- coding: utf-8 -*-
r"""글 위치 전수 조사(2026-12-18) — chitin.key 의 bif + 디스크 모든 rim·erf·mod 안 GFF(대사·아이템·인물·화면…)
  → work/survey_gff.json: refs(tlk 번호 → 참조 수) · direct(GFF 안 직접 글) · exostr(영어 같은 CExoString 필드)
  · 2da·ncs 는 work/res_cache 로만 모아 둠(번호 참조는 따로 셈)
  python tools/survey.py"""
import sys, os, glob, collections, hashlib, json, re, pickle
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE); import aurora, gff
GFFT = {'uti', 'utc', 'utp', 'utd', 'ute', 'utm', 'utt', 'utw', 'uts', 'dlg', 'gui', 'are', 'git', 'ifo', 'jrl', 'fac', 'itp', 'bic'}


def main():
    W = os.path.join(ROOT, 'work'); res = {}
    def add(where, n, t, d):
        h = hashlib.md5(d).hexdigest()
        if h not in res: res[h] = (where, n, aurora.tname(t), d)
    R = aurora.Res(os.path.join(W, 'disc', 'chitin.key'), os.path.join(W, 'disc'))
    for (n, t), (b, i) in R.k.res.items():
        if aurora.tname(t) in GFFT | {'2da', 'ncs'}: add(R.k.bifs[b], n, t, R.bif(b).get(i))
    for p in glob.glob(os.path.join(W, 'disc', '**', '*.*'), recursive=True):
        if p.lower().endswith(('.rim', '.erf', '.mod')) and 'SWRC' not in p:
            try: r = aurora.Rim(p)
            except Exception as e: print('묶음 못 읽음', p, e); continue
            for (n, t), d in r.res.items():
                if aurora.tname(t) in GFFT | {'2da', 'ncs'}: add(os.path.relpath(p, os.path.join(W, 'disc')).replace('\\', '/'), n, t, d)
    print('고유 자원', len(res), collections.Counter(v[2] for v in res.values()).most_common(), flush=True)
    refs = collections.Counter(); direct = []; exostr = collections.Counter(); bad = []
    for h, (w, n, tn, d) in res.items():
        if tn not in GFFT: continue
        try: sig, fs = gff.walk(d)
        except Exception as e: bad.append((w, n, tn, str(e))); continue
        for lab, t, v in fs:
            if t == 12:
                sref, subs = v
                if sref != 0xFFFFFFFF: refs[sref] += 1
                for sid, s in subs:
                    if s.strip(): direct.append((w, n, tn, lab, sid, s.decode('latin1')))
            elif t == 10 and v.strip() and re.search(rb'[a-z]{2,} [a-z]{2,}', v):
                exostr[tn + '.' + lab] += 1
    json.dump({'refs': refs, 'direct': direct, 'exostr': exostr, 'bad': bad}, open(os.path.join(W, 'survey_gff.json'), 'w'), ensure_ascii=False)
    pickle.dump({h: v for h, v in res.items() if v[2] in ('2da', 'ncs')}, open(os.path.join(W, 'res_2da_ncs.pkl'), 'wb'))
    print('GFF 참조 번호', len(refs), '· 직접 글', len(direct), '· 못 읽음', len(bad))
    print('직접 글 종류', collections.Counter((x[2], x[3]) for x in direct).most_common(20))
    print('영어 같은 CExoString 필드', exostr.most_common(20))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); main()
