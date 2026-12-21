# -*- coding: utf-8 -*-
r"""한글 글꼴 txb 만들기(12-19) — 원래 txb(DXT5) 아래에 한글 칸을 덧붙여 세로로 늘림
  · 원래 512(256)줄 DXT 블록은 바이트 그대로 → v 좌표만 원래높이/새높이 배로 줄임
  · 글자 부호(data/charmap.tsv): 한글·기호 n번째 = 앞 바이트 0x80+n//96, 뒤 바이트 0xA0+n%96 → 글자 번호 256+n
  · 0x80~0xFF 단독 칸은 폭 0 빈칸(뒤 바이트가 그 자리에 그려짐)
  · 텍스처는 위아래 뒤집혀 저장(v 큰 쪽이 글자 위) — 원래 글자와 같게 뒤집어 넣음
  · 흰색 + 알파(원래 글자와 같음), Noto Sans KR
  python tools/mkfont.py → work/build/fnt_d16x16.txb · dialogfont16x16.txb · data/charmap.tsv · work/build/font_*.png(미리보기)
"""
import os, re, struct, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
FONT = r'C:\Windows\Fonts\NotoSansKR-VF.ttf'
# 이름 · 원래 폭 · 새 높이 · 칸 폭·높이 · 글자 크기(px) · 굵기 · 칸 안 세로 위치(위에서)
SPEC = [('fnt_d16x16', 512, 1024, 16, 19, 15, 'Medium', 2),
        ('dialogfont16x16', 256, 1024, 14, 16, 13, 'Medium', 3)]
EXTRA = ['…', '—', '·', '×']


def charset():
    s = set()
    for l in open(os.path.join(ROOT, 'data', 'kotor_ko.tsv'), encoding='utf-8'):
        c = l.rstrip('\n').split('\t')
        if len(c) > 3:
            s.update(ch for ch in c[3] if '가' <= ch <= '힣')
    import glob
    for p in glob.glob(os.path.join(ROOT, 'data', 'ko', 'unused_ko_*.tsv')):   # 12-19 «안 쓰는 줄» 번역
        for l in list(open(p, encoding='utf-8'))[1:]:
            s.update(ch for ch in l.split('\t', 1)[-1] if '가' <= ch <= '힣')
    # 12-21 ★글자 순서 고정(하스피 «엑스박스 업데이트할 때마다 글자 칸 밀려서 소총이 소촌이 된다»):
    #  세이브에 아이템 이름이 부호 바이트로 남으므로, 배포한 순서(data/charmap_v09.tsv = v0.9 18차 1,337자)는 그대로 두고 새 글자만 뒤에 붙인다(2편 11차와 같음)
    base = os.path.join(ROOT, 'data', 'charmap_v09.tsv')
    if os.path.exists(base):
        old = [l.split('\t')[0] for l in list(open(base, encoding='utf-8'))[1:]]
        return old + [e for e in EXTRA if e not in old] + sorted(s - set(old) - set(EXTRA))
    return sorted(s) + EXTRA


def code(n):
    return bytes([0x80 + n // 96, 0xA0 + n % 96])


def dxt5_white(alpha):
    """알파만 있는 흰 그림 → DXT5 블록(색 = 흰색 고정)"""
    h, w = alpha.shape; out = bytearray()
    for by in range(0, h, 4):
        for bx in range(0, w, 4):
            a = alpha[by:by + 4, bx:bx + 4].astype(int).reshape(16)
            a0, a1 = int(a.max()), int(a.min())
            if a0 == a1:
                out += bytes([a0, a1]) + b'\0' * 6
            else:
                pal = [a0, a1] + [(a0 * (7 - i) + a1 * i) // 7 for i in range(1, 7)]
                idx = [int(np.argmin([abs(v - p) for p in pal])) for v in a]
                bits = 0
                for i, x in enumerate(idx):
                    bits |= x << (3 * i)
                out += bytes([a0, a1]) + bits.to_bytes(6, 'little')
            out += struct.pack('<HHI', 0xFFFF, 0xFFFF, 0)
    return bytes(out)


def dxt1_from_rgba(img):
    """RGBA → DXT1(1비트 알파): 알파 < 128 = 투명(3번 색), 나머지 색은 두 끝점 사이 4단계(12-19 7차, 메뉴 글꼴 512KB)"""
    h, w = img.shape[:2]; out = bytearray()
    def c565(c): return (int(c[0]) >> 3) << 11 | (int(c[1]) >> 2) << 5 | (int(c[2]) >> 3)
    for by in range(0, h, 4):
        for bx in range(0, w, 4):
            blk = img[by:by + 4, bx:bx + 4].reshape(16, 4).astype(int)
            op = blk[:, 3] >= 128
            if not op.any():
                out += struct.pack('<HHI', 0, 0xFFFF, 0xFFFFFFFF); continue
            cols = blk[op, :3]; lum = cols.sum(1)
            a, b = cols[lum.argmax()], cols[lum.argmin()]
            c0, c1 = c565(a), c565(b)
            if c0 > c1: c0, c1 = c1, c0; a, b = b, a            # 3색+투명 방식: c0 <= c1
            pal = [a, b, (a + b) / 2]
            idx = 0
            for i in range(16):
                if not op[i]: k = 3
                else: k = int(np.argmin([((blk[i, :3] - p) ** 2).sum() for p in pal]))
                idx |= k << (2 * i)
            out += struct.pack('<HHI', c0, c1, idx)
    return bytes(out)


def to_dxt1(name):
    """만든 DXT5 txb → DXT1 txb(같은 크기·같은 TXI) — work/build/<name>_dxt1.txb"""
    sys.path.insert(0, os.path.join(ROOT, '..', 'mechassault-kr-patch', 'tools')); import dxt
    d = open(os.path.join(ROOT, 'work', 'build', name + '.txb'), 'rb').read()
    W, H = struct.unpack_from('<HH', d, 8); size = W * H
    img = dxt.decode(d[128:128 + size], W, H, 5)
    data = dxt1_from_rgba(img); hdr = bytearray(d[:128])
    struct.pack_into('<I', hdr, 0, len(data)); hdr[12] = 2
    open(os.path.join(ROOT, 'work', 'build', name + '_dxt1.txb'), 'wb').write(bytes(hdr) + data + d[128 + size:])
    print(name, 'DXT1', len(data), 'B')


def parse_txi(t):
    lines = t.replace('\r', '').split('\n')
    i0 = [k for k, l in enumerate(lines) if l.startswith('upperleftcoords')][0]
    i1 = [k for k, l in enumerate(lines) if l.startswith('lowerrightcoords')][0]
    n = int(lines[i0].split()[1])
    U = [list(map(float, x.split()[:2])) for x in lines[i0 + 1:i0 + 1 + n]]
    L = [list(map(float, x.split()[:2])) for x in lines[i1 + 1:i1 + 1 + n]]
    head = [l for l in lines[:i0] if l.strip()]
    return head, U, L


def build(name, W0, H, cw, ch, px, wght, top, chars):
    """정사각 H×H: 원래 W0×W0 그림(DXT 블록 그대로)은 왼쪽 위, 한글은 나머지 칸. u·v 모두 W0/H 배, texturewidth 는 H/W0 배
    (12-19 실기: 세로만 늘리면 v 높이로 재는 줄 간격이 줄어 줄이 겹침 · 256×2048 은 텍스처가 안 읽혀 단색 막대)"""
    W = H
    src = open(os.path.join(ROOT, 'work', 'font', 'subglobaldx_%s.txb' % name), 'rb').read()
    size0 = struct.unpack_from('<I', src, 0)[0]; assert size0 == W0 * W0
    hdr = bytearray(src[:128]); data0 = src[128:128 + size0]; txi = src[128 + size0:].decode('latin1')
    head, U, L = parse_txi(txi)
    assert len(U) == 256
    f4 = ImageFont.truetype(FONT, px * 4); f4.set_variation_by_name(wght)
    cells = [(x, y) for y in range(0, H - ch + 1, ch) for x in range(0, W - cw + 1, cw) if not (x < W0 and y < W0 + 4)]
    assert len(cells) >= len(chars), ('칸 모자람', len(cells), len(chars))
    alpha = np.zeros((H, W), np.uint8); NU, NL = [], []
    for n, c in enumerate(chars):
        cx, cy = cells[n]
        g = Image.new('L', (cw * 4, ch * 4), 0); d = ImageDraw.Draw(g)
        bb = d.textbbox((0, 0), '가', font=f4)                    # 세로 기준은 «가»로 고정
        x = (cw * 4 - d.textlength(c, font=f4)) / 2
        d.text((x, top * 4 - bb[1]), c, fill=255, font=f4)
        g = np.asarray(g.resize((cw, ch), Image.LANCZOS))
        alpha[cy:cy + ch, cx:cx + cw] = np.flipud(g)              # 위아래 뒤집어 저장(화면 위 = 큰 v)
        NU.append([cx / W, (cy + ch) / H]); NL.append([(cx + cw) / W, cy / H])
    s = W0 / H
    U2 = [[u * s, v * s] for u, v in U]; L2 = [[u * s, v * s] for u, v in L]
    for i in range(0x80, 0x100):                                  # 단독 0x80~0xFF = 폭 0 빈칸(원래 그림 (0,0) 근처 빈 곳)
        U2[i] = [0.0, 0.0]; L2[i] = [0.0, 0.0]
    U2 += NU; L2 += NL; N = len(U2)
    tw = [l for l in head if l.startswith('texturewidth')][0]; twv = float(tw.split()[1]) * H / W0
    head = [re.sub(r'^numchars \d+', 'numchars %d' % N, l) for l in head]
    head = ['texturewidth %f' % twv if l.startswith('texturewidth') else l for l in head]
    t = '\n'.join(head) + '\nupperleftcoords %d\n' % N + ''.join('%f %f 0\n' % tuple(p) for p in U2) + \
        'lowerrightcoords %d\n' % N + ''.join('%f %f 0\n' % tuple(p) for p in L2)
    blk = bytearray(dxt5_white(alpha)); bw = W // 4; ow = W0 // 4
    for r in range(W0 // 4):                                      # 원래 블록 줄을 왼쪽 위에 그대로
        blk[(r * bw) * 16:(r * bw + ow) * 16] = data0[r * ow * 16:(r + 1) * ow * 16]
    data = bytes(blk)
    struct.pack_into('<I', hdr, 0, len(data)); struct.pack_into('<HH', hdr, 8, W, H)
    out = bytes(hdr) + data + t.encode('latin1')
    os.makedirs(os.path.join(ROOT, 'work', 'build'), exist_ok=True)
    open(os.path.join(ROOT, 'work', 'build', name + '.txb'), 'wb').write(out)
    print(name, '%dx%d' % (W, H), '글자', N, 'texturewidth', twv, '·', len(out), 'B')


def guard(name, n):
    """원본 txb 그대로 + TXI 좌표표만 n칸(256 뒤 빈칸) — 훅이 256+n 번을 읽어도 표 밖으로 안 나가게(12-19 4차 스테이트: 원본 256칸 표)"""
    src = open(os.path.join(ROOT, 'work', 'font', 'subglobaldx_%s.txb' % name), 'rb').read()
    size0 = struct.unpack_from('<I', src, 0)[0]
    head, U, L = parse_txi(src[128 + size0:].decode('latin1'))
    U = U + [[0.0, 0.0]] * (n - 256); L = L + [[0.0, 0.0]] * (n - 256)
    head = [re.sub(r'^numchars \d+', 'numchars %d' % n, l) for l in head]
    t = '\n'.join(head) + '\nupperleftcoords %d\n' % n + ''.join('%f %f 0\n' % tuple(p) for p in U) + \
        'lowerrightcoords %d\n' % n + ''.join('%f %f 0\n' % tuple(p) for p in L)
    open(os.path.join(ROOT, 'work', 'build', name + '_guard.txb'), 'wb').write(src[:128 + size0] + t.encode('latin1'))
    print(name, '안전장치(원본 그림 + 표 %d칸)' % n)


def main():
    chars = charset()
    with open(os.path.join(ROOT, 'data', 'charmap.tsv'), 'w', encoding='utf-8', newline='') as o:
        o.write('글자\t부호\t번호\n')
        for n, c in enumerate(chars):
            o.write('%s\t%s\t%d\n' % (c, code(n).hex(), 256 + n))
    for s in SPEC:
        build(*s, chars)
    guard('dialogfont16x16', 256 + len(chars))
    to_dxt1('dialogfont16x16')
    combined(chars)                                       # 8차: fnt_d16x16·fnt_console 공용 그림(위 개별 txb 를 덮어씀)
    for nm in ('fnt_d16x16', 'fnt_console'):              # 9차: 둘 다 DXT1(장당 512KB, 합계 5차 수준 — 8차 스테이트: 둘째 텍스처 폭 111 로 적재 실패)
        to_dxt1(nm)
    print('글자 수', len(chars))



def render_cells(alpha, chars, cells, cw, ch, px, wght, top):
    f4 = ImageFont.truetype(FONT, px * 4); f4.set_variation_by_name(wght)
    UV = []
    H, W = alpha.shape
    for c, (cx, cy) in zip(chars, cells):
        g = Image.new('L', (cw * 4, ch * 4), 0); d = ImageDraw.Draw(g)
        bb = d.textbbox((0, 0), '가', font=f4)
        x = (cw * 4 - d.textlength(c, font=f4)) / 2
        d.text((x, top * 4 - bb[1]), c, fill=255, font=f4)
        g = np.asarray(g.resize((cw, ch), Image.LANCZOS))
        assert not alpha[cy:cy + ch, cx:cx + cw].any(), ('칸 겹침', cx, cy)
        alpha[cy:cy + ch, cx:cx + cw] = np.flipud(g)
        UV.append(([cx / W, (cy + ch) / H], [(cx + cw) / W, cy / H]))
    return UV


def shelf(cw, ch, regions, n):
    out = []
    for (x0, y0, x1, y1) in regions:
        for y in range(y0, y1 - ch + 1, ch):
            for x in range(x0, x1 - cw + 1, cw):
                out.append((x, y))
                if len(out) >= n:
                    return out
    raise SystemExit('⛔칸 모자람 %d/%d' % (len(out), n))


def combined(chars):
    """12-19 8차: 본문·메뉴 글꼴이 «같은 텍스처 그림 한 장»을 쓰고 좌표표만 다르게
    (1024² 한글 글꼴이 둘이면 한쪽이 다른 쪽 그림으로 그려짐 — 2·3·6·7차). 1024² DXT5:
      원래 본문 512² = (0,0) 블록 그대로(위 0~203 줄은 비어 있어 메뉴 한글 칸으로 씀) · 원래 메뉴 256² = (512,0)
      본문 한글 16×19 = (0,512)~ · 메뉴 한글 14×16 = 나머지 빈 곳
    → work/build/fnt_d16x16.txb · fnt_console.txb (그림 바이트 같음, TXI 만 다름)"""
    W = H = 1024; n = len(chars)
    fsrc = open(os.path.join(ROOT, 'work', 'font', 'subglobaldx_fnt_d16x16.txb'), 'rb').read()
    dsrc = open(os.path.join(ROOT, 'work', 'font', 'subglobaldx_dialogfont16x16.txb'), 'rb').read()
    fd = fsrc[128:128 + 512 * 512]; dd = dsrc[128:128 + 256 * 256]
    fhead, fU, fL = parse_txi(fsrc[128 + 512 * 512:].decode('latin1'))
    dhead, dU, dL = parse_txi(dsrc[128 + 256 * 256:].decode('latin1'))
    alpha = np.zeros((H, W), np.uint8)
    body = shelf(16, 19, [(0, 512, 1024, 1024)], n)
    ymax = max(y for _, y in body) + 19
    menu = shelf(14, 16, [(0, ymax, 1024, 1024), (512, 256, 1024, 512), (768, 0, 1024, 256), (0, 0, 512, 204)], n)
    bUV = render_cells(alpha, chars, body, 16, 19, 15, 'Medium', 2)
    mUV = render_cells(alpha, chars, menu, 14, 16, 13, 'Medium', 3)
    blk = bytearray(dxt5_white(alpha)); bw = W // 4
    for r in range(51, 128):                              # 원래 본문: 줄 204~511 블록(0~203 은 원래 비어 있음 → 메뉴 한글)
        blk[(r * bw) * 16:(r * bw + 128) * 16] = fd[r * 128 * 16:(r + 1) * 128 * 16]
    for r in range(64):                                   # 원래 메뉴 256² → (512,0)
        blk[(r * bw + 128) * 16:(r * bw + 192) * 16] = dd[r * 64 * 16:(r + 1) * 64 * 16]
    data = bytes(blk)
    for name, src, head, U, L, sx, ox, HUV in (('fnt_d16x16', fsrc, fhead, fU, fL, 0.5, 0.0, bUV),
                                              ('fnt_console', dsrc, dhead, dU, dL, 0.25, 0.5, mUV)):
        U2 = [[ox + u * sx, v * sx] for u, v in U]; L2 = [[ox + u * sx, v * sx] for u, v in L]
        for i in range(0x80, 0x100):
            U2[i] = [0.0, 0.0]; L2[i] = [0.0, 0.0]
        U2 += [a for a, b in HUV]; L2 += [b for a, b in HUV]; N = len(U2)
        tw = float([l for l in head if l.startswith('texturewidth')][0].split()[1]) * (1 / sx)
        hd = [re.sub(r'^numchars \d+', 'numchars %d' % N, l) for l in head]
        hd = ['texturewidth %f' % tw if l.startswith('texturewidth') else l for l in hd]
        t = '\n'.join(hd) + '\nupperleftcoords %d\n' % N + ''.join('%f %f 0\n' % tuple(p) for p in U2) + \
            'lowerrightcoords %d\n' % N + ''.join('%f %f 0\n' % tuple(p) for p in L2)
        hdr = bytearray(src[:128]); struct.pack_into('<I', hdr, 0, len(data)); struct.pack_into('<HH', hdr, 8, W, H)
        open(os.path.join(ROOT, 'work', 'build', name + '.txb'), 'wb').write(bytes(hdr) + data + t.encode('latin1'))
        print('공용 그림', name, 'texturewidth', tw, '글자', N)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); main()
