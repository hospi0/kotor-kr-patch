# -*- coding: utf-8 -*-
r"""이름 표기 갈림 검출(읽기만, 12-19) — 원문 대문자 낱말마다 그 줄들의 한글 낱말을 모아
  «가장 많은 표기»와 자모 편집 거리 1~3 인 다른 낱말(조사 떼고)을 갈림 후보로 낸다.
  python tools/name_variants.py [번역 폴더]  (기본: data/kotor_ko.tsv 가 있으면 그것, 없으면 my files/번역)
  → work/name_variants.tsv
"""
import collections, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import check_tr

CHO = 'ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ'; JUNG = 'ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ'; JONG = ' ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ'
JOSA = re.compile(r'(?:들|님|의|은|는|이|가|을|를|에게서|에게|에서|에|와|과|로|으로|도|만|한테|께|이야|야|이여|여|라고|이라고|라는|이라는)+$')
STOP = set("I A The This That These Those We You He She It They Our Your My His Her Its Their If When Then And But Or So As At In On Of To For By With From Not No Yes What Who Why How Where There Here Mr OK".split())


def jamo(w):
    o = []
    for ch in w:
        c = ord(ch) - 0xAC00
        if 0 <= c < 11172:
            o += [CHO[c // 588], JUNG[c % 588 // 28]] + ([JONG[c % 28]] if c % 28 else [])
        else:
            o.append(ch)
    return o


def dist(a, b):
    a, b = jamo(a), jamo(b)
    p = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        q = [i]
        for j, y in enumerate(b, 1):
            q.append(min(p[j] + 1, q[j - 1] + 1, p[j - 1] + (x != y)))
        p = q
    return p[-1]


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    p = sys.argv[1] if len(sys.argv) > 1 else None
    if p is None and os.path.exists(os.path.join(ROOT, 'data', 'kotor_ko.tsv')):
        rows = [l.rstrip('\n').split('\t') for l in list(open(os.path.join(ROOT, 'data', 'kotor_ko.tsv'), encoding='utf-8'))[1:]]
    else:
        rows = [t[2] for t in check_tr.load(p or os.path.join(ROOT, 'my files', '번역')).values()]
    rows = [r for r in rows if len(r) == 4 and re.search('[가-힣]', r[3])]
    occ = collections.defaultdict(list)
    for r in rows:
        for w in set(re.findall(r"[A-Z][a-z][A-Za-z'\-]+", r[2])):
            if w not in STOP:
                occ[w].append(r)
    out = []
    for w, L in occ.items():
        if len(L) < 3:
            continue
        c = collections.Counter()
        for r in L:
            for x in set(JOSA.sub('', x) or x for x in re.findall(r'[가-힣]{2,}', r[3])):
                c[x] += 1
        top = [x for x, n in c.most_common(3)]
        if not top:
            continue
        std = None
        for x in top:                      # 표기 = 상위 후보 중 원어와 같은 글자 수에 가까운 것(대충)
            std = x; break
        n0 = c[std]
        if n0 < max(3, len(L) * 0.3):
            continue
        var = [(x, n) for x, n in c.items() if x != std and n >= 1 and 1 <= dist(std, x) <= (2 if len(std) <= 3 else 3)
               and not x.startswith(std) and not std.startswith(x)]
        var.sort(key=lambda t: -t[1])
        if var:
            out.append((len(L), w, std, n0, ' '.join('%s(%d)' % v for v in var[:8])))
    out.sort(key=lambda t: -t[0])
    with open(os.path.join(ROOT, 'work', 'name_variants.tsv'), 'w', encoding='utf-8', newline='') as o:
        o.write('줄수\t원어\t표기\t표기 줄\t갈림 후보\n')
        for r in out:
            o.write('%d\t%s\t%s\t%d\t%s\n' % r)
    print('후보 %d개 → work/name_variants.tsv' % len(out))


if __name__ == '__main__':
    main()
