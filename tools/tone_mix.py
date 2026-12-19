# -*- coding: utf-8 -*-
r"""말투·호칭 섞임 전수(12-19 2차, 하스피 «말투검사 뭐한거야») — 70% 문턱 없앰 · 당신/너 호칭 · [안내] 괄호 밖만
  대화(dlg)·화자 묶음마다 주 높임 단계·주 호칭 → 벗어난 줄 전부 work/tone_dev.tsv
  (묶음, 주 단계, 주 호칭, id, 줄 단계, 줄 호칭, EN, KO)
  python tools/tone_mix.py"""
import collections, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE); import tone_scan as T
LV = {'합쇼': '존대', '해요': '존대', '하오': '하오', '반말': '반말', '하게': '반말'}
NEO = re.compile(r'(^|[^가-힣])(너|너는|넌|너를|널|너의|네가|너도|너한테|너에게|너랑|너와|네)(?=[\s,.!?…]|$)')


def info(t):
    t = re.sub(r'\[[^\]]*\]', '', t)
    lv = set(LV[x] for x in T.line_styles(t)); pro = set()
    if '당신' in t: pro.add('당신')
    if NEO.search(t): pro.add('너')
    return lv, pro


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    spk = json.load(open(os.path.join(ROOT, 'work', 'speakers.json'), encoding='utf-8'))
    rows = {l.split('\t')[0]: l.rstrip('\n').split('\t') for l in list(open(os.path.join(ROOT, 'data', 'kotor_ko.tsv'), encoding='utf-8'))[1:]}
    grp = collections.defaultdict(list)
    for i, r in rows.items():
        if len(r) < 4 or not re.search('[가-힣]', r[3]): continue
        for dlg, role, s in spk.get(i[1:], [])[:1]:
            lv, pro = info(r[3])
            grp[(dlg, 'PC' if role == 'pc' else T.who(dlg, s))].append((i, lv, pro, r[2], r[3]))
    out = []; ng = 0
    for (dlg, w), L in sorted(grp.items()):
        c = collections.Counter(x for _, lv, _, _, _ in L for x in lv)
        p = collections.Counter(x for _, _, pro, _, _ in L for x in pro)
        if not c: continue
        mlv = c.most_common(1)[0][0]; mpro = p.most_common(1)[0][0] if p else ''
        dev = [(i, lv, pro, e, k) for i, lv, pro, e, k in L if (lv and mlv not in lv) or (lv and len(lv) > 1) or (pro and mpro and mpro not in pro) or len(pro) > 1]
        if dev: ng += 1
        for i, lv, pro, e, k in dev:
            out.append('\t'.join([dlg + ':' + w, mlv + '%d/%d' % (c[mlv], len(L)), mpro, i, '/'.join(sorted(lv)), '/'.join(sorted(pro)), e, k]))
    open(os.path.join(ROOT, 'work', 'tone_dev.tsv'), 'w', encoding='utf-8').write('묶음\t주단계\t주호칭\tid\t줄단계\t줄호칭\tEN\tKO\n' + '\n'.join(out) + '\n')
    print('벗어난 줄', len(out), '· 묶음', ng)


if __name__ == '__main__':
    main()
