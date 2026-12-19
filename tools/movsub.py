# -*- coding: utf-8 -*-
r"""동영상 한글 자막 굽기(12-19, 하스피 «크롤은 직접 번역하고 밑에 자막으로»)
  data/movie_ko.tsv (영상·시작 프레임·끝 프레임·KO, | = 줄바꿈)
  · 영어 자막이 구워진 영상(02·09·31A·50·56b): 그 구간의 아래 띠 글자 자리를 검게 지우고 같은 자리에 한글
  · 크롤(01a, 640×272): 위 42·아래 46 검은 띠를 붙여 640×360 으로 만들고 아래 띠에 한글(09·31A 와 같은 배치)
  · 글꼴 Noto Sans KR Bold 17px, 원래 자막 색 (10,148,238), 한 줄 높이 20px, 띠 가운데 정렬
  · ffmpeg wmv2 로 다시 인코딩 → tools/xmv.py 로 원래 패킷 묶음·시각·소리 그대로 다시 묶음(패킷 ≤ 524288 될 때까지 화질 낮춤)
  python tools/movsub.py preview   → work/movsub_preview/*.png (구간마다 가운데 프레임)
  python tools/movsub.py build [영상…] → work/build/movies/<영상>.xmv"""
import os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from xmv import Xmv, avi_frames, wmv2_extra_to_xmv, split_packet
FF = 'C:/claude/utils/ffmpeg-9.0.1-essentials_build/bin/ffmpeg.exe'
FONT = r'C:\Windows\Fonts\NotoSansKR-VF.ttf'
COLOR = (10, 148, 238)
SIZE = 17; LINE = 20
CRAWL = '01a'; PAD_TOP, PAD_BOT = 42, 46
MAXPKT = 524288
QMAX = 5                     # 이보다 화질 값이 커야 들어가면 패킷을 쪼갬(12-19 «롱롱타임어고 화질 쓰레기»)


def font():
    f = ImageFont.truetype(FONT, SIZE)
    try:
        f.set_variation_by_name('Bold')
    except Exception:
        pass
    return f


def table():
    t = {}
    for l in list(open(os.path.join(ROOT, 'data', 'movie_ko.tsv'), encoding='utf-8'))[1:]:
        c = l.rstrip('\n').split('\t')
        if len(c) >= 4:
            t.setdefault(c[0], []).append((int(c[1]), int(c[2]), c[3].split('|')))
    return t


def boxes(name):
    """movsubscan 결과(시작·끝·상자) — 지울 자리"""
    p = os.path.join(ROOT, 'work', 'movsub', name + '.tsv'); out = []
    if os.path.exists(p):
        for l in list(open(p, encoding='utf-8'))[1:]:
            c = l.rstrip('\n').split('\t')
            out.append((int(c[1]), int(c[2]), tuple(map(int, c[5].split(',')))))
    return out


def decode(path, W, H):
    p = subprocess.Popen([FF, '-v', 'quiet', '-i', path, '-map', '0:v', '-fps_mode', 'passthrough', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
    n = W * H * 3
    while True:
        b = p.stdout.read(n)
        if len(b) < n: break
        yield np.frombuffer(b, np.uint8).reshape(H, W, 3)
    p.stdout.close(); p.wait()


class Burner:
    def __init__(self, name, W, H):
        self.name = name; self.W, self.H = W, H; self.f = font()
        self.subs = table().get(name, [])
        self.crawl = name == CRAWL
        self.OH = H + PAD_TOP + PAD_BOT if self.crawl else H
        self.band = int(H * 0.80)
        self.erase = boxes(name) if not self.crawl else []
        self.cache = {}

    def text_img(self, lines):
        key = tuple(lines)
        if key not in self.cache:
            im = Image.new('RGBA', (self.W, LINE * len(lines) + 6), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
            for k, s in enumerate(lines):
                w = d.textlength(s, font=self.f)
                x = (self.W - w) / 2; y = 3 + k * LINE
                d.text((x, y), s, font=self.f, fill=COLOR + (255,), stroke_width=1, stroke_fill=(0, 0, 0, 255))
            self.cache[key] = im
        return self.cache[key]

    def frame(self, i, f):
        if self.crawl:
            out = np.zeros((self.OH, self.W, 3), np.uint8); out[PAD_TOP:PAD_TOP + self.H] = f
            bar_top, bar_bot = PAD_TOP + self.H, self.OH
        else:
            out = f.copy()
            for a, b, (x0, y0, x1, y1) in self.erase:
                if a <= i <= b and y0 >= 20:          # 띠 안 글자 상자만(위쪽 그림 잡음 제외)
                    out[self.band + y0 - 3:self.band + y1 + 4, max(0, x0 - 4):x1 + 5] = 0
            bar_top, bar_bot = self.band + 26, self.H
        for a, b, lines in self.subs:
            if a <= i <= b:
                ti = self.text_img(lines)
                y = bar_top + (bar_bot - bar_top - ti.height) // 2
                im = Image.fromarray(out); im.paste(ti, (0, y), ti); out = np.array(im)
        return out


def preview():
    od = os.path.join(ROOT, 'work', 'movsub_preview'); os.makedirs(od, exist_ok=True)
    for name, subs in table().items():
        x = Xmv(open(os.path.join(ROOT, 'work', 'movies', name + '.xmv'), 'rb').read())
        bu = Burner(name, x.width, x.height)
        want = {(a + b) // 2: k for k, (a, b, _) in enumerate(subs)}
        for i, f in enumerate(decode(os.path.join(ROOT, 'work', 'movies', name + '.xmv'), x.width, x.height)):
            if i in want:
                Image.fromarray(bu.frame(i, f)).save(os.path.join(od, '%s_%02d.png' % (name, want[i] + 1)))
            if i > max(want): break
        print(name, len(subs))


def build(name):
    """패킷마다 따로 인코딩(첫 프레임 I) — 그 패킷 자리(524288 − 머리 − 소리)에 들어가는 가장 좋은 q 를 고름.
    원래 8바이트 «그대로» 프레임은 ffmpeg 가 화면을 안 내므로 앞 화면을 복제해 개수를 맞춤."""
    src = os.path.join(ROOT, 'work', 'movies', name + '.xmv')
    x = Xmv(open(src, 'rb').read()); bu = Burner(name, x.width, x.height)
    orig = [f for p in x.packets for _, f in p['frames']]
    skip = [len(f) <= 8 for f in orig]
    tmp = os.path.join(ROOT, 'work', 'movtmp'); os.makedirs(tmp, exist_ok=True)
    W, H = bu.W, bu.OH; fsz = W * H * 3
    raw = os.path.join(tmp, name + '.rgb')
    dec = decode(src, x.width, x.height); prev = None; n = 0
    with open(raw, 'wb') as o:
        for i in range(len(orig)):
            if skip[i] and prev is not None:
                f = prev
            else:
                f = next(dec)
            prev = f
            o.write(bu.frame(i, f).tobytes()); n += 1
    assert next(dec, None) is None, '디코드 프레임 남음'
    na = x.ntrack; frames = []; extra = None; qs = []; nsplit = 0
    rf = open(raw, 'rb'); k = 0; pi = 0
    while pi < len(x.packets):
        pk = x.packets[pi]
        nf = len(pk['frames'])
        audio = sum(len(b) for _, b in pk['audio'])
        budget = MAXPKT - (x.hdr_len if pi == 0 else 0) - 12 - 4 * na - audio - (4 if pk['extra'] is not None else 0) - 4 * nf
        rf.seek(k * fsz); seg = rf.read(nf * fsz)
        for q in range(2, QMAX + 1):
            avi = os.path.join(tmp, name + '_seg.avi')
            subprocess.run([FF, '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H), '-r', '30', '-i', '-',
                            '-c:v', 'wmv2', '-q:v', str(q), '-g', '100000', '-bf', '0', avi], input=seg, check=True)
            ex, fr = avi_frames(avi); assert len(fr) == nf, (len(fr), nf)
            size = sum(len(f) + (-len(f) % 4) for f in fr)
            if size <= budget:
                break
        else:
            q = 99
        if q > QMAX and nf >= 2:               # 자리가 좁아 화질이 떨어지면 패킷을 둘로 쪼개 다시
            split_packet(x, pi, nf // 2); nsplit += 1
            continue
        if extra is None: extra = ex
        assert ex == extra, '확장 자료 달라짐'
        frames += fr; qs.append(q); k += nf; pi += 1
    rf.close(); os.remove(raw)
    out = bytearray(x.build(new_frames=frames, extra=wmv2_extra_to_xmv(extra)))
    if bu.crawl:
        import struct
        struct.pack_into('<I', out, 24, H)
    y = Xmv(bytes(out)); mp = max([y.packets[0]['size'] + y.hdr_len] + [p['size'] for p in y.packets[1:]])
    assert mp <= MAXPKT and y.frame_count() == len(orig)
    assert b''.join(b for p in y.packets for _, b in p['audio']) == b''.join(b for p in Xmv(open(src, 'rb').read()).packets for _, b in p['audio']), '소리 바뀜'
    od = os.path.join(ROOT, 'work', 'build', 'movies'); os.makedirs(od, exist_ok=True)
    open(os.path.join(od, name + '.xmv'), 'wb').write(out)
    print(' %s 크기 %d 최대 패킷 %d q 범위 %d~%d 평균 %.1f 쪼갠 패킷 %d' % (name, len(out), mp, min(qs), max(qs), sum(qs) / len(qs), nsplit))
    return len(out)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if sys.argv[1] == 'preview':
        preview()
    else:
        for nm in (sys.argv[2:] or list(table())):
            build(nm)
