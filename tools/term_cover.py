# -*- coding: utf-8 -*-
r"""용어 빠짐 검사(읽기만, 12-19) — data/glossary.tsv 의 원어가 EN 에 있는데 KO(data/kotor_ko.tsv)에 «표기»가 없는 줄.
  대명사·생략일 수도 있으니 후보일 뿐. 줄마다 «원어 자리 근처 한글 낱말»을 세어 다른 표기 후보를 낸다.
  python tools/term_cover.py  → work/term_cover.tsv
"""
import collections, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import apply_glossary

def main():
    sys.stdout.reconfigure(encoding='utf-8')
    rows = [l.rstrip('\n').split('\t') for l in list(open(os.path.join(ROOT, 'data', 'kotor_ko.tsv'), encoding='utf-8'))[1:]]
    rows = [r for r in rows if len(r) == 4 and re.search('[가-힣]', r[3])]
    g = apply_glossary.load_glossary()
    seen = set(); out = []; summ = []
    for word, kind, ko, var in g:
        if word.lower() in seen:
            continue
        seen.add(word.lower())
        pat = re.compile(r'(?<![A-Za-z])%s(?![A-Za-z])' % re.escape(word), re.I if word[0].islower() else 0)
        L = [r for r in rows if pat.search(r[2])]
        miss = [r for r in L if ko.replace(' ', '') not in r[3].replace(' ', '')]
        if not miss:
            continue
        c = collections.Counter(w for r in miss for w in set(re.findall(r'[가-힣]{2,}', r[3])))
        summ.append((len(miss), len(L), word, ko, ' '.join('%s(%d)' % x for x in c.most_common(6))))
        for r in miss:
            out.append((word, ko, r[0], r[2], r[3]))
    summ.sort(key=lambda t: -t[0])
    with open(os.path.join(ROOT, 'work', 'term_cover.tsv'), 'w', encoding='utf-8', newline='') as o:
        o.write('원어\t표기\tid\tEN\tKO\n')
        for r in out:
            o.write('\t'.join(r) + '\n')
    for s in summ:
        print('%4d/%4d %-16s %-10s | %s' % s)

if __name__ == '__main__':
    main()
