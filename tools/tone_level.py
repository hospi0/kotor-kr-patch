# -*- coding: utf-8 -*-
r"""높임 단계 갈림(읽기만, 12-19) — 같은 대화(dlg)·같은 화자 안에서 높임 단계가 튀는 줄.
  단계: 존대(합쇼·해요) · 하오 · 반말(반말·하게). 화자 주 단계 ≥ 70% 이고 그 줄이 «전부» 다른 단계일 때만.
  → work/tone_level.tsv (dlg·화자·주 단계·줄 단계·id·EN·KO)
  python tools/tone_level.py"""
import collections, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE); import tone_scan as T
LV = {'합쇼': '존대', '해요': '존대', '하오': '하오', '반말': '반말', '하게': '반말'}


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    spk = json.load(open(os.path.join(ROOT, 'work', 'speakers.json'), encoding='utf-8'))
    rows = {l.split('\t')[0]: l.rstrip('\n').split('\t') for l in list(open(os.path.join(ROOT, 'data', 'kotor_ko.tsv'), encoding='utf-8'))[1:]}
    grp = collections.defaultdict(list)
    for i, r in rows.items():
        if len(r) < 4 or not re.search('[가-힣]', r[3]):
            continue
        for dlg, role, s in spk.get(i[1:], [])[:1]:
            lv = [LV[x] for x in T.line_styles(r[3])]
            if lv:
                grp[(dlg, 'PC' if role == 'pc' else T.who(dlg, s))].append((i, lv, r[2], r[3]))
    out = []
    for (dlg, w), L in grp.items():
        c = collections.Counter(x for _, lv, _, _ in L for x in lv)
        main, n = c.most_common(1)[0]
        if sum(c.values()) < 4 or n / sum(c.values()) < 0.7:
            continue
        for i, lv, en, ko in L:
            if main not in lv:
                out.append((dlg, w, main, '/'.join(sorted(set(lv))), i, en, ko))
    out.sort()
    with open(os.path.join(ROOT, 'work', 'tone_level.tsv'), 'w', encoding='utf-8', newline='') as o:
        o.write('dlg\t화자\t주 단계\t줄 단계\tid\tEN\tKO\n')
        for r in out:
            o.write('\t'.join(r) + '\n')
    print('튀는 줄 %d · 대화 %d개 → work/tone_level.tsv' % (len(out), len({(r[0], r[1]) for r in out})))


if __name__ == '__main__':
    main()
