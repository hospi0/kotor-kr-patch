# -*- coding: utf-8 -*-
r"""dialog.tlk → 번역 TSV (2026-12-18)
  my files/tsv/kotor_NNN.tsv (UTF-8, 18KB 단위, 머리줄 포함) — 열: id · 음성 · EN · KO
  · id = T<strref>(같은 영어 문장이 여러 번호에 있으면 첫 번호만, 나머지는 data/tlk_dups.tsv — 빌더가 같은 번역을 넣음)
  · 줄바꿈은 \n 두 글자로 · 빈 줄·«not actual text to be translated» 표시 줄은 뺌(data/tlk_skip.tsv)
  · <CUSTOM0>·<FullName>·<abutton> 같은 <…> 토큰은 그대로 둬야 함, [Persuade] 같은 […] 꼬리표는 번역
  python tools/extract.py"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE); import aurora
LIMIT = 18 * 1024


def esc(s): return s.replace('\\', '\\\\').replace('\n', '\\n').replace('\t', '\\t')


def write_split(outdir, stem, head, rows):
    os.makedirs(outdir, exist_ok=True)
    for f in os.listdir(outdir):
        if f.startswith(stem + '_') and f.endswith('.tsv'): os.remove(os.path.join(outdir, f))
    files, cur, size = [], [], len(head.encode('utf-8'))
    for r in rows:
        n = len(r.encode('utf-8'))
        if cur and size + n > LIMIT: files.append(cur); cur, size = [], len(head.encode('utf-8'))
        cur.append(r); size += n
    if cur: files.append(cur)
    for k, rs in enumerate(files, 1):
        open(os.path.join(outdir, '%s_%03d.tsv' % (stem, k)), 'w', encoding='utf-8', newline='\n').write(head + ''.join(rs))
    return len(files)


def main():
    import json, glob
    refs = set(json.load(open(os.path.join(ROOT, 'work', 'refs.json'))))          # tools/refscan.py
    done = set()                                                                    # 이미 번역한 줄(data/ko/*.tsv)
    for f in glob.glob(os.path.join(ROOT, 'data', 'ko', '*.tsv')):
        for l in open(f, encoding='utf-8').read().split('\n')[1:]:
            if l.strip() and l.split('\t')[3:4] != ['']: done.add(l.split('\t')[0])
    T = aurora.tlk(os.path.join(ROOT, 'work', 'disc', 'dialog.tlk'))
    first, rows, dups, skip = {}, [], [], []
    for i, (fl, snd, b) in enumerate(T):
        s = b.decode('latin1')
        if not s.strip(): continue
        if 'not actual text to be translated' in s: skip.append('T%d\t%s\n' % (i, esc(s))); continue
        if s in first: dups.append('T%d\tT%d\n' % (i, first[s])); continue
        first[s] = i; rows.append((i, 'T%d\t%s\t%s\t\n' % (i, snd, esc(s))))
    open(os.path.join(ROOT, 'data', 'tlk_dups.tsv'), 'w', encoding='utf-8', newline='\n').write('# 같은 영어 문장 번호\t번역을 가져올 번호\n' + ''.join(dups))
    open(os.path.join(ROOT, 'data', 'tlk_skip.tsv'), 'w', encoding='utf-8', newline='\n').write('# 번역하지 않는 줄(원문 그대로)\n' + ''.join(skip))
    grp = {i: [i] for i, r in rows}
    for l in dups:
        a, b = l.split(); grp[int(b[1:])].append(int(a[1:]))
    unused = [r for i, r in rows if not any(str(x) in refs for x in grp[i])]
    out = [r for i, r in rows if any(str(x) in refs for x in grp[i]) and 'T%d' % i not in done]
    open(os.path.join(ROOT, 'data', 'tlk_unused.tsv'), 'w', encoding='utf-8', newline='\n').write('# 어디서도 번호를 안 가리키는 줄(번역 TSV 에서 뺌, refscan.py)\n' + ''.join(unused))
    extra = open(os.path.join(ROOT, 'data', 'extra_en.tsv'), encoding='utf-8').read()          # gui·dlg 직접 글
    rows = out + [l + '\n' for l in extra.split('\n') if l.strip()]
    print('안 쓰는 줄 %d · 이미 번역 %d · 직접 글 %d' % (len(unused), len(done), extra.count('\n')))
    n = write_split(os.path.join(ROOT, 'my files', 'tsv'), 'kotor', 'id\t음성\tEN\tKO\n', rows)
    print('번역 줄 %d · 같은 문장 %d · 뺀 줄 %d · TSV %d개' % (len(rows), len(dups), len(skip), n))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); main()
