# -*- coding: utf-8 -*-
r"""동영상 아래 띠에 구워진 파란 영어 자막 구간 찾기(12-19)
  프레임마다 아래 띠(높이 18%)의 파란 글자 가림판 → 같은 가림판이 이어지는 구간 = 자막 한 줄
  → work/movsub/<영상>.tsv (번호·시작 프레임·끝 프레임·시작 ms·끝 ms) + <영상>_NN.png(띠 잘라 낸 그림)
  python tools/movsubscan.py 02 09 ..."""
import json, os, subprocess, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmv import Xmv
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FF = 'C:/claude/utils/ffmpeg-9.0.1-essentials_build/bin/ffmpeg.exe'
BAND = 0.80


def frames(path, W, H):
    p = subprocess.Popen([FF, '-v', 'error', '-i', path, '-map', '0:v', '-fps_mode', 'passthrough', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
    n = W * H * 3
    while True:
        b = p.stdout.read(n)
        if len(b) < n: break
        yield np.frombuffer(b, np.uint8).reshape(H, W, 3)


def pts(x):
    t = 0; out = []
    for pk in x.packets:
        for d, _ in pk['frames']:
            t += d; out.append(t)
    return out


def scan(name):
    path = os.path.join(ROOT, 'work', 'movies', name + '.xmv')
    x = Xmv(open(path, 'rb').read()); W, H = x.width, x.height; T = pts(x)
    y0 = int(H * BAND); segs = []; cur = None
    for i, f in enumerate(frames(path, W, H)):
        b = f[y0:].astype(int)
        m = (b[..., 2] > 140) & (b[..., 2] - b[..., 0] > 60) & (b[..., 1] > 60)
        on = m.sum() > 40
        if on:
            ys, xs = np.nonzero(m); box = (xs.min(), ys.min(), xs.max(), ys.max())
            if cur and np.abs(np.array(box) - np.array(cur['box'])).max() <= 6:
                cur['end'] = i
                if m.sum() > cur['n']: cur['n'] = m.sum(); cur['img'] = f[y0:].copy()
            else:
                cur = dict(start=i, end=i, box=box, n=m.sum(), img=f[y0:].copy()); segs.append(cur)
        else:
            cur = None
    segs = [s for s in segs if s['end'] - s['start'] >= 3]
    od = os.path.join(ROOT, 'work', 'movsub'); os.makedirs(od, exist_ok=True)
    rows = []
    for k, s in enumerate(segs, 1):
        Image.fromarray(s['img']).save(os.path.join(od, '%s_%02d.png' % (name, k)))
        rows.append('%d\t%d\t%d\t%d\t%d\t%s' % (k, s['start'], s['end'], T[s['start']] - T[0], T[s['end']] - T[0], ','.join(map(str, s['box']))))
    open(os.path.join(od, name + '.tsv'), 'w', encoding='utf-8').write('번호\t시작\t끝\t시작ms\t끝ms\t상자\n' + '\n'.join(rows) + '\n')
    print(name, '구간', len(segs), '높이', H, '띠 시작', y0)


if __name__ == '__main__':
    for n in sys.argv[1:]:
        scan(n)
