# -*- coding: utf-8 -*-
r"""글·글꼴 자원 빌드(12-19)
  · dialog.tlk: data/kotor_ko.tsv(T<번호>) + data/tlk_dups.tsv(같은 영어 문장 → 대표 번호 번역) → 2바이트 한글 부호(data/charmap.tsv)
    표에 없는 글자는 빌드 실패. 번역 없는 번호는 원문 그대로.
  · rimsxbox/miniglobaldx.rim·subglobaldx.rim: 글꼴 txb 두 개 교체 — 원본 바이트 그대로 두고 새 자원은 끝에 붙여 위치·크기만 고침
  python tools/build_data.py → work/build/dialog.tlk · miniglobaldx.rim · subglobaldx.rim
"""
import os, re, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE); import aurora
DIALOG_AS_BODY = False
GUI_FONT_TO_BODY = True
MENU_FONT = 'fnt_console'      # 12-19 6차: 메뉴 글꼴 이름 → fnt_console 자리에 16px 메뉴용 한글 글꼴(본문 19px 은 작은 칸에서 안 그려짐·겹침)     # 12-19 4차: gui 의 글꼴 이름 dialogfont16x16 → fnt_d16x16 (dialogfont 객체만 한글 텍스처를 못 그림)
SINGLE_FONT = True             # 12-19 10차: 5차(글꼴 하나로 전부 = 다 나옴)로 되돌림 — gui 의 dialogfont16x16·fnt_console 전부 → fnt_d16x16, 그 자리에 16px 메뉴 치수 한글 글꼴
#   (6~9차: 한글 큰 글꼴이 둘이면 fnt_d16x16 텍스처 객체 폭이 111 로 들어가 폭 1px = 줄무늬, 스테이트 t8·t9 같은 값)
MINI_HIDE_FONTS = True         # 12-19 18차: miniglobaldx 엔 한글 글꼴 안 넣고 원래 글꼴 항목을 숨김(상주 메모리 1.24MB 줄임)
GUI_PAD = 16384               # 캐시 gui.bif 와 크기가 달라야 새로 복사됨(9차 4096, 10·11차 8192, 12차~ 12288, 12-21 카메라 정렬 16384)
GUI_STRREF = {}
DISC = os.path.join(ROOT, 'work', 'disc'); OUT = os.path.join(ROOT, 'work', 'build')


def unesc(s):
    return re.sub(r'\\(.)', lambda m: {'n': '\n', 't': '\t', '\\': '\\'}.get(m.group(1), '\\' + m.group(1)), s)


def charmap():
    m = {}
    for l in list(open(os.path.join(ROOT, 'data', 'charmap.tsv'), encoding='utf-8'))[1:]:
        c, h, n = l.rstrip('\n').split('\t'); m[c] = bytes.fromhex(h)
    return m


# 12-21 하스피(스위치 1편 «<A>을 눌러» → «A를»): A·B·X·Y 단추 토큰은 받침 없는 글자(에이·비·엑스·와이) → 뒤 조사를 받침 없는 꼴로
#  (번역 표뿐 아니라 보충·전용 번역까지 다 거치도록 대사 파일을 만드는 마지막 자리에서) · whbutton·blbutton 은 기종마다 그림이 달라 그대로
BTN_JOSA_K = [('을(를)', '를'), ('을', '를'), ('은', '는'), ('이', '가'), ('과', '와'), ('으로', '로'), ('이나', '나'), ('이라', '라')]


def button_josa(t):
    for a, b in BTN_JOSA_K:
        t = re.sub(r'(<[abxy]button>)' + re.escape(a) + (r'(?![가-힣])' if a in ('을', '은', '이', '과') else ''), r'\1' + b, t)
    return t


def encode(s, cm, sid):
    s = button_josa(s)                         # 12-21 단추 토큰 뒤 조사
    out = bytearray()
    for ch in s:
        if ord(ch) < 0x80:
            out.append(ord(ch))
        elif ch in cm:
            out += cm[ch]
        else:
            sys.exit('⛔글꼴 밖 글자 %r (%s)' % (ch, sid))
    return bytes(out)


def build_tlk():
    cm = charmap()
    ko = {}
    for l in list(open(os.path.join(ROOT, 'data', 'kotor_ko.tsv'), encoding='utf-8'))[1:]:
        c = l.rstrip('\n').split('\t')
        if len(c) >= 4 and c[0].startswith('T'):
            ko[int(c[0][1:])] = c[3]
    import glob as _g                      # 12-19: «안 쓰는 줄»로 뺐지만 실제로 쓰이는 줄(메뉴·직업 설명 등) — Claude 번역
    for p in sorted(_g.glob(os.path.join(ROOT, 'data', 'ko', 'unused_ko_*.tsv'))):
        for l in list(open(p, encoding='utf-8'))[1:]:
            c = l.rstrip('\n').split('\t')
            if len(c) >= 2 and c[0].startswith('T') and c[1]:
                assert int(c[0][1:]) not in ko, ('번역 겹침', c[0]); ko[int(c[0][1:])] = c[1]
    for l in list(open(os.path.join(ROOT, 'data', 'tlk_dups.tsv'), encoding='utf-8'))[1:]:
        c = l.rstrip('\n').split('\t')
        if len(c) >= 2 and c[0].startswith('T'):
            a, b = int(c[0][1:]), int(c[1][1:])
            if b in ko and a not in ko:
                ko[a] = ko[b]
    b = open(os.path.join(DISC, 'dialog.tlk'), 'rb').read(); assert b[:8] == b'TLK V3.0'
    lang, n, so = struct.unpack_from('<III', b, 8)
    ents = bytearray(b[20:20 + 40 * n]); pool = bytearray(); done = 0
    for i in range(n):
        fl, snd, vv, vp, off, ln, sl = struct.unpack_from('<I16sIIIIf', ents, 40 * i)
        s = b[so + off:so + off + ln] if fl & 1 else b''
        if i in ko and fl & 1:
            s = encode(unesc(ko[i]).rstrip(' ') if not s.endswith(b' ') else unesc(ko[i]), cm, 'T%d' % i); done += 1
        struct.pack_into('<II', ents, 40 * i + 28, len(pool), len(s))
        pool += s
    # 12-19: gui 에 직접 박힌 글(G 줄) → tlk 끝에 새 항목, gui 의 STRREF(-1)를 그 번호로(gui_strref)
    gl = []
    for l in list(open(os.path.join(ROOT, 'data', 'kotor_ko.tsv'), encoding='utf-8'))[1:]:
        c = l.rstrip('\n').split('\t')
        if len(c) >= 4 and c[0].startswith('G') and re.search('[가-힣]', c[3]):
            gl.append((c[0], c[2], c[3]))
    tail = bytearray()
    for k, (gid, en, kt) in enumerate(gl):
        s = encode(unesc(kt), cm, gid); GUI_STRREF[en] = n + k
        e = bytearray(ents[0:40]); struct.pack_into('<I16sIIIIf', e, 0, 1, b'', 0, 0, len(pool), len(s), 0.0)
        tail += e; pool += s
    n2 = n + len(gl)
    out = bytearray(b[:20] + bytes(ents) + bytes(tail) + bytes(pool))
    struct.pack_into('<II', out, 12, n2, 20 + 40 * n2)
    out = bytes(out); n = n2
    assert so == 20 + 40 * (n - len(gl))
    open(os.path.join(OUT, 'dialog.tlk'), 'wb').write(out)
    # 왕복: 다시 읽어 개수·번역 줄 확인
    t = aurora.tlk(os.path.join(OUT, 'dialog.tlk')); assert len(t) == n
    print('dialog.tlk 문자열 %d · 번역 넣음 %d · %d B' % (n, done, len(out)))


# 12-21 하스피 제보 «A 버튼과 글자 사이가 너무 넓다»(1·2편): 카메라 화면 LBL_RETURN(110~562) 가운데 정렬(18) — 한글이 짧아 단추(LBL_A 78~110)와 벌어짐
#  → 왼쪽 정렬(17, 세로 가운데 그대로) + 칸 시작을 단추 바로 오른쪽(114). 함수는 2편 build_data.gff_extent 그대로(EXTENT·TEXT 정수 값 제자리)
GUI_EXTENT = {'computercamera': {('LBL_RETURN', 'LEFT'): (110, 114), ('LBL_RETURN', 'WIDTH'): (452, 448), ('LBL_RETURN', 'ALIGNMENT'): (18, 17)}}


def gff_extent(d, base, edits):
    """GFF(bytearray d, 시작 base) 안 TAG 가 붙은 구조의 EXTENT 정수 값만 제자리로 — 칸마다 정확히 한 번"""
    so, sc, fo, fc, lo, lc, fdo, fdl, fio, fil, lio, lil = struct.unpack_from('<12I', d, base + 8)
    labels = [bytes(d[base + lo + 16 * i:base + lo + 16 * i + 16]).rstrip(b'\0').decode() for i in range(lc)]
    def fields(si):
        t, o, n = struct.unpack_from('<iII', d, base + so + 12 * si)
        return [o] if n == 1 else list(struct.unpack_from('<%dI' % n, d, base + fio + o))
    def get(fi): return struct.unpack_from('<III', d, base + fo + 12 * fi)
    done = {}
    def walk(si, tag):
        fl = fields(si); mytag = tag
        for fi in fl:
            t, l, v = get(fi)
            if labels[l] == 'TAG' and t == 10:
                n = struct.unpack_from('<I', d, base + fdo + v)[0]; mytag = bytes(d[base + fdo + v + 4:base + fdo + v + 4 + n]).decode('latin1')
        for fi in fl:
            t, l, v = get(fi)
            if t == 14:
                if labels[l] in ('EXTENT', 'TEXT'):                 # 12-21: TEXT 안 ALIGNMENT 도(정수 값 제자리)
                    for fj in fields(v):
                        t2, l2, v2 = get(fj); key = (mytag, labels[l2])
                        if key in edits:
                            old, new = edits[key]; assert t2 == 5 and v2 == old, (key, t2, v2)
                            struct.pack_into('<i', d, base + fo + 12 * fj + 8, new); done[key] = done.get(key, 0) + 1
                else: walk(v, mytag)
            elif t == 15:
                n = struct.unpack_from('<I', d, base + lio + v)[0]
                for x in struct.unpack_from('<%dI' % n, d, base + lio + v + 4): walk(x, mytag)
    walk(0, '')
    assert set(done) == set(edits) and all(c == 1 for c in done.values()), done
    return len(done)


def gui_extent(g):
    """gui.bif(bytearray) 안 GUI_EXTENT 의 GUI 자원마다 gff_extent"""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import aurora
    key = aurora.Key(os.path.join(DISC, 'chitin.key')); nv, nf, vo = struct.unpack_from('<III', g, 8); ne = 0
    for nm, ed in GUI_EXTENT.items():
        ri = key.res[(nm, 2047)][1]
        ent = [(off, sz) for k_ in range(nv) for rid, off, sz, typ in [struct.unpack_from('<IIII', g, vo + 16 * k_)] if rid & 0xFFFFF == ri]
        assert len(ent) == 1 and g[ent[0][0]:ent[0][0] + 4] == b'GUI ', (nm, ent)
        ne += gff_extent(g, ent[0][0], ed)
    return ne


def gui_strref(g):
    """gui.bif(bytearray) 안 GUI GFF 의 TEXT 구조체: TEXT(CExoString) 가 GUI_STRREF 키와 같고 STRREF=-1 이면 새 번호로(제자리 4B)"""
    nv, nf, vo = struct.unpack_from('<III', g, 8); hit = 0; seen = set()
    for k in range(nv):
        rid, off, sz, typ = struct.unpack_from('<IIII', g, vo + 16 * k)
        if g[off:off + 4] != b'GUI ': continue
        so, sc, fo, fc, lo, lc, fdo, fdc, fio, fic, lio, lic = struct.unpack_from('<12I', g, off + 8)
        lab = [bytes(g[off + lo + 16 * i:off + lo + 16 * i + 16]).rstrip(b'\0').decode() for i in range(lc)]
        for s_ in range(sc):
            st, dd, cnt = struct.unpack_from('<III', g, off + so + 12 * s_)
            idx = [dd] if cnt == 1 else [struct.unpack_from('<I', g, off + fio + dd + 4 * j)[0] for j in range(cnt)] if cnt > 1 else []
            f = {}
            for i in idx:
                t, li, v = struct.unpack_from('<III', g, off + fo + 12 * i); f[lab[li]] = (i, t, v)
            if 'TEXT' in f and 'STRREF' in f and f['TEXT'][1] == 10 and f['STRREF'][1] == 4:
                o = off + fdo + f['TEXT'][2]; n = struct.unpack_from('<I', g, o)[0]; txt = bytes(g[o + 4:o + 4 + n]).decode('latin1')
                if txt in GUI_STRREF and f['STRREF'][2] == 0xFFFFFFFF:
                    struct.pack_into('<I', g, off + fo + 12 * f['STRREF'][0] + 8, GUI_STRREF[txt]); hit += 1; seen.add(txt)
    miss = set(GUI_STRREF) - seen
    assert not miss, ('gui 직접 글 못 찾음', miss)
    return hit


def rim_replace(name, repl):
    d = bytearray(open(os.path.join(DISC, 'rimsxbox', name), 'rb').read()); assert d[:8] == b'RIM V1.0'
    n, ok = struct.unpack_from('<II', d, 12); hit = 0
    for i in range(n):
        nm = d[ok + 32 * i:ok + 32 * i + 16].rstrip(b'\0').decode('latin1').lower()
        t, rid, off, sz = struct.unpack_from('<IIII', d, ok + 32 * i + 16)
        key = '%s.%s' % (nm, aurora.tname(t))
        if key in repl:
            new = repl[key]; d += b'\0' * (-len(d) % 16); pos = len(d); d += new
            struct.pack_into('<II', d, ok + 32 * i + 24, pos, len(new)); hit += 1
    assert hit == len(repl), (name, hit)
    open(os.path.join(OUT, name), 'wb').write(d)
    r = aurora.Rim(os.path.join(OUT, name))
    for k, v in repl.items():
        nm, e = k.rsplit('.', 1); assert r.res[(nm, aurora.EXT[e])] == v
    print(name, '교체', hit, '·', len(d), 'B')


def main():
    os.makedirs(OUT, exist_ok=True)
    build_tlk()
    repl = {n + '.txb': open(os.path.join(OUT, n + '.txb'), 'rb').read() for n in ('fnt_d16x16', 'dialogfont16x16')}
    repl['fnt_d16x16.txb'] = open(os.path.join(OUT, 'fnt_d16x16_dxt1.txb'), 'rb').read()   # 9차 DXT1
    if MENU_FONT == 'fnt_console':         # fnt_console 자리 = 메뉴용 한글 글꼴(원래 메뉴 글꼴 작은 대문자 + 한글 13px, 16px 수치)
        repl['fnt_console.txb'] = open(os.path.join(OUT, 'fnt_console_dxt1.txb'), 'rb').read()   # 8차: 본문과 같은 그림(mkfont combined)
    if not DIALOG_AS_BODY:                 # 메뉴 글꼴 = 원본 그림 + 표만 늘린 안전장치(쓰는 곳이 남아도 표 밖을 안 읽게)
        repl['dialogfont16x16.txb'] = open(os.path.join(OUT, 'dialogfont16x16_guard.txb'), 'rb').read()
    if SINGLE_FONT:
        repl = {'fnt_d16x16.txb': open(os.path.join(OUT, 'fnt_console.txb'), 'rb').read(),          # 8차 메뉴 글꼴(DXT5 1024², fontheight .16)
                'dialogfont16x16.txb': open(os.path.join(OUT, 'dialogfont16x16_guard.txb'), 'rb').read()}
        g = bytearray(open(os.path.join(DISC, 'dataxbox', 'gui.bif'), 'rb').read()); n = 0
        for pat in (rb'\x0fdialogfont16x16', rb'\x0bfnt_console'):
            for m in list(re.finditer(pat, g)):
                L = len(m.group()); g[m.start():m.start() + L] = (b'\x0afnt_d16x16' + b'\0' * L)[:L]; n += 1
        assert n == 577 + 553, n
        print('gui 직접 글 STRREF', gui_strref(g), '곳')
        print('GUI 칸 값', gui_extent(g), '곳(%s)' % ', '.join(GUI_EXTENT))
        g += b'\0' * GUI_PAD
        open(os.path.join(OUT, 'gui.bif'), 'wb').write(g); print('gui.bif 글꼴 이름', n, '곳 → fnt_d16x16')
        k = bytearray(open(os.path.join(DISC, 'chitin.key'), 'rb').read())
        nb, nk, ob, okk = struct.unpack_from('<4I', k, 8); hit = 0
        for i in range(nb):
            sz, no, nl, dr = struct.unpack_from('<IIHH', k, ob + 12 * i)
            if k[no:no + nl].rstrip(b'\0').decode('latin1').replace('\\', '/').lower().endswith('gui.bif'):
                assert sz == len(g) - GUI_PAD; struct.pack_into('<I', k, ob + 12 * i, len(g)); hit += 1
        assert hit == 1; open(os.path.join(OUT, 'chitin.key'), 'wb').write(k); print('chitin.key gui.bif 크기', len(g))
    elif GUI_FONT_TO_BODY:
        g = bytearray(open(os.path.join(DISC, 'dataxbox', 'gui.bif'), 'rb').read()); n = 0
        for m in list(re.finditer(rb'\x0fdialogfont16x16', g)):
            nm = MENU_FONT.encode(); g[m.start():m.start() + 16] = bytes([len(nm)]) + nm + b'\0' * (15 - len(nm)); n += 1
        assert n == 577, n
        g += b'\0' * 4096                  # 크기를 바꿔 HDD 캐시(Z:)의 옛 gui.bif 를 새로 복사하게(12-19: 같은 크기면 캐시 원본을 씀)
        open(os.path.join(OUT, 'gui.bif'), 'wb').write(g); print('gui.bif 글꼴 이름', n, '곳 → fnt_d16x16')
        k = bytearray(open(os.path.join(DISC, 'chitin.key'), 'rb').read())   # 색인의 gui.bif 크기도 맞춤
        nb, nk, ob, okk = struct.unpack_from('<4I', k, 8); hit = 0
        for i in range(nb):
            sz, no, nl, dr = struct.unpack_from('<IIHH', k, ob + 12 * i)
            if k[no:no + nl].rstrip(b'\0').decode('latin1').replace('\\', '/').lower().endswith('gui.bif'):
                assert sz == len(g) - 4096; struct.pack_into('<I', k, ob + 12 * i, len(g)); hit += 1
        assert hit == 1; open(os.path.join(OUT, 'chitin.key'), 'wb').write(k); print('chitin.key gui.bif 크기', len(g))
    if DIALOG_AS_BODY and not SINGLE_FONT:  # 12-19 3차: 메뉴 글꼴(dialogfont) 자리에 본문 한글 글꼴을 그대로(dialogfont 만 줄무늬·막대로 깨짐)
        repl['dialogfont16x16.txb'] = repl['fnt_d16x16.txb']
    if MINI_HIDE_FONTS:
        rim_replace('subglobaldx.rim', repl)
        rim_hide('miniglobaldx.rim', [k.rsplit('.', 1)[0] for k in repl])
    else:
        for r in ('miniglobaldx.rim', 'subglobaldx.rim'):
            rim_replace(r, repl)


def rim_hide(name, names):
    """12-19 18차: 원본 rim 바이트 그대로, 글꼴 항목 이름만 바꿔 숨김 → 늘 올라와 있는 subglobaldx 의 한글 글꼴을 씀
    (miniglobaldx 에도 1.1MB 글꼴을 넣으면 상주 메모리가 늘어 Endar Spire→타리스 로딩에서 globaldx 램 사본이 덮여 크래시, 스냅샷 id=17)"""
    d = bytearray(open(os.path.join(DISC, 'rimsxbox', name), 'rb').read()); assert d[:8] == b'RIM V1.0'
    n, ok = struct.unpack_from('<II', d, 12); hit = 0
    for i in range(n):
        nm = d[ok + 32 * i:ok + 32 * i + 16].rstrip(b'\0').decode('latin1').lower()
        t = struct.unpack_from('<I', d, ok + 32 * i + 16)[0]
        if nm in names and aurora.tname(t) == 'txb':
            new = ('krhide%02d' % hit).encode(); d[ok + 32 * i:ok + 32 * i + 16] = new + b'\0' * (16 - len(new)); hit += 1
    assert hit == len(names), (name, hit, names)
    open(os.path.join(OUT, name), 'wb').write(d)
    r = aurora.Rim(os.path.join(OUT, name))
    assert not any((x, 3006) in r.res for x in names)
    print(name, '글꼴 숨김', hit, '·', len(d), 'B(원본 크기)')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); main()
