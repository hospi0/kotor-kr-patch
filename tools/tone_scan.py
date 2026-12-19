# -*- coding: utf-8 -*-
r"""말투 조사(읽기만, 12-19) — work/speakers.json + data/kotor_ko.tsv
  화자 = Speaker 태그(비면 대화 파일 주인), 동료는 이름 하나로 묶음. 문장 끝마다 말투를 가름:
  합쇼(습니다·ㅂ니까·십시오) · 해요(…요) · 하오(…오·소·구려) · 하게(…네·게·는가·나?) · 반말(그 밖)
  → work/tone_speaker.tsv(화자별 분포) · work/tone_odd.tsv(화자 주 말투와 다른 줄)
  python tools/tone_scan.py"""
import collections, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)

COMP = {'k_hcar_dialog': 'carth', 'k_hbas_dialog': 'bastila', 'k_hjuh_dialog': 'juhani', 'k_hjol_dialog': 'jolee',
        'k_hhkd_dialog': 'hk47', 'k_hcan_dialog': 'canderous', 'k_hmis_dialog': 'mission', 'k_hzaa_dialog': 'zaalbar',
        'k_ht3m_dialog': 't3m4', 'cand': 'canderous', 'sta_bastila': 'bastila', 'darthmalak400': 'malak',
        'sta_45darthmalak': 'malak', 't3m4': 't3m4', 'hk47': 'hk47'}


def who(dlg, spk):
    s = spk or dlg
    return COMP.get(s, s)


def style(sent):
    s = re.sub(r'[\s.!?…~\-"\')\]*]+$', '', sent)
    if not re.search(r'[가-힣]$', s):
        return None
    if re.search(r'(니다|니까|십시오)$', s) and not re.search(r'(아니다|아니까)$', s):
        return '합쇼'
    if re.search(r'(요|죠|지요|세요)$', s):
        return '해요'
    if re.search(r'(소|오|구려|시오|리다|이다마는)$', s) and not re.search(r'(거든|보오|와요)$', s) and re.search(r'[소오]$|구려$', s):
        return '하오'
    if re.search(r'(는가|겠나|하게|하세|구먼|일세|네|게|라네|다네|는군|았나|었나|었네|겠네|하네|있나|없나)$', s):
        return '하게'
    return '반말'


def line_styles(k):
    k = k.replace('\\n', ' ')
    k = re.sub(r'\[[^\]]*\]|\*[^*]*\*|<[^>]*>', ' ', k)
    out = []
    for sent in re.split(r'(?<=[.!?])\s+', k):
        if re.search(r'(\.\.\.|…|,)\s*$', sent.strip()) or len(re.findall('[가-힣]', sent)) < 3:
            continue                       # 말줄임·쉼표로 끝난 조각·짧은 감탄은 말투 판정에서 뺌
        st = style(sent.strip())
        if st:
            out.append(st)
    return out


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    spk = json.load(open(os.path.join(ROOT, 'work', 'speakers.json'), encoding='utf-8'))
    rows = {l.split('\t')[0]: l.rstrip('\n').split('\t') for l in list(open(os.path.join(ROOT, 'data', 'kotor_ko.tsv'), encoding='utf-8'))[1:]}
    dups = collections.defaultdict(list)          # 같은 문장 묶음: 대표 id ← 다른 번호
    p = os.path.join(ROOT, 'data', 'tlk_dups.tsv')
    for l in list(open(p, encoding='utf-8'))[1:]:
        c = l.rstrip('\n').split('\t')
        if len(c) >= 2:
            dups[c[1] if c[1].startswith('T') else 'T' + c[1]].append(c[0])
    per = collections.defaultdict(collections.Counter); lines = collections.defaultdict(list)
    for i, r in rows.items():
        if len(r) < 4 or not re.search('[가-힣]', r[3]):
            continue
        refs = spk.get(i[1:], [])
        if not refs:
            continue
        dlg, role, s = refs[0]
        w = 'PC→' + dlg if role == 'pc' else who(dlg, s)
        st = line_styles(r[3])
        if not st:
            continue
        per[w].update(st); lines[w].append((i, st, r[2], r[3]))
    rep = []; odd = []
    for w, c in per.items():
        tot = sum(c.values()); main_st, n = c.most_common(1)[0]
        rep.append((tot, w, main_st, n / tot, dict(c)))
        if tot >= 8 and n / tot >= 0.6:
            for i, st, en, ko in lines[w]:
                if main_st not in st or len(set(st)) > 1 and st[-1] != main_st:
                    odd.append((w, main_st, i, '/'.join(st), en, ko))
    rep.sort(key=lambda t: -t[0])
    with open(os.path.join(ROOT, 'work', 'tone_speaker.tsv'), 'w', encoding='utf-8', newline='') as o:
        o.write('문장수\t화자\t주 말투\t비율\t분포\n')
        for r in rep:
            o.write('%d\t%s\t%s\t%.2f\t%s\n' % r)
    with open(os.path.join(ROOT, 'work', 'tone_odd.tsv'), 'w', encoding='utf-8', newline='') as o:
        o.write('화자\t주 말투\tid\t이 줄\tEN\tKO\n')
        for r in odd:
            o.write('\t'.join(r) + '\n')
    print('화자 %d · 주 말투와 다른 줄 %d → work/tone_odd.tsv' % (len(rep), len(odd)))
    for r in rep[:45]:
        print('%5d %-22s %s %.2f %s' % r)


if __name__ == '__main__':
    main()
