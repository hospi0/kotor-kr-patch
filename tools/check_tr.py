# -*- coding: utf-8 -*-
r"""받은 번역 검사(읽기만, 12-19 fs2 check_tr 를 옮김) — 원문(my files/tsv)과 ID·EN 일치, 빈 번역, 토큰 보존.
  토큰: \n 개수 · <CUSTOMn> · <FullName>·<FirstName>·단추(<abutton> 등) 그 밖 <…> · %s·%d · [태그] 개수
  그 밖: 한자·가나 · 영어 낱말 남음(토큰 밖) · 같은 EN 의 [태그] 표기 갈림
  python tools/check_tr.py [번역 폴더]  → work/check_tr.tsv
"""
import collections, glob, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
ANGLE = re.compile(r'<[A-Za-z][A-Za-z0-9 /]*>')
PRINTF = re.compile(r'%[-+0-9.]*[sdifu]|%%')


def toks(s):
    return {'줄바꿈': s.count('\\n'), '꺾쇠': sorted(ANGLE.findall(s)), 'printf': sorted(PRINTF.findall(s)),
            '대괄호': s.count('[')}


def load(folder):
    tr = collections.OrderedDict()
    for p in sorted(glob.glob(os.path.join(folder, '*.tsv'))):
        for n, ln in enumerate(list(open(p, encoding='utf-8-sig'))[1:], 2):
            c = ln.rstrip('\r\n').split('\t')
            if c and c[0]:
                tr[c[0]] = (os.path.basename(p), n, c)
    return tr


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    folder = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'my files', '번역')
    src = load(os.path.join(ROOT, 'my files', 'tsv'))
    tr = load(folder)
    out = []; cnt = collections.Counter()
    for i, (_, _, c) in src.items():
        if i not in tr:
            out.append((i, '빠짐', '', '', '')); cnt['빠짐'] += 1; continue
        f, n, t = tr[i]
        if len(t) != 4:
            out.append((i, '열 %d' % len(t), f, '', '')); cnt['열'] += 1; continue
        if t[2] != c[2]:
            out.append((i, '원문 바뀜', f, c[2][:80], t[2][:80])); cnt['원문 바뀜'] += 1
        k = t[3]
        if not k.strip():
            out.append((i, '빈 번역', f, c[2], '')); cnt['빈 번역'] += 1; continue
        a, b = toks(c[2]), toks(k)
        for key in a:
            if a[key] != b[key]:
                out.append((i, '토큰 ' + key, f, c[2], k)); cnt['토큰 ' + key] += 1
        if re.search(r'[\u3040-\u30ff\u4e00-\u9fff]', k):
            out.append((i, '한자·가나', f, c[2], k)); cnt['한자·가나'] += 1
        rest = ANGLE.sub(' ', k)
        if re.search(r'[가-힣]', k) and re.search(r'[A-Za-z]{3,}', rest):
            out.append((i, '영어 섞임', f, c[2], k)); cnt['영어 섞임'] += 1
        if not re.search(r'[가-힣]', k) and re.search(r'[A-Za-z]{3,}', rest):
            out.append((i, '영어 그대로', f, c[2], k)); cnt['영어 그대로'] += 1
    for i in tr:
        if i not in src:
            out.append((i, '원문에 없는 ID', tr[i][0], '', '')); cnt['원문에 없는 ID'] += 1
    with open(os.path.join(ROOT, 'work', 'check_tr.tsv'), 'w', encoding='utf-8', newline='') as o:
        o.write('ID\t문제\t파일\tEN\tKO\n')
        for r in out:
            o.write('\t'.join(r) + '\n')
    print('번역 %d줄 · ' % len(tr) + ' · '.join('%s %d' % kv for kv in cnt.most_common()))


if __name__ == '__main__':
    main()
