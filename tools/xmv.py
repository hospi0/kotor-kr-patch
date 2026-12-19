# -*- coding: utf-8 -*-
r"""Xbox XMV(동영상) 읽기·다시 묶기 (12-19, KOTOR 동영상 자막)
  머리: u32 다음 패킷 크기 · u32 이 패킷 크기 · u32 최대 패킷 크기 · 'xobX' · u32 판(4) · u32 폭·높이·길이(ms)
        u16 소리 트랙 수 · u16 ? · 트랙마다 (u16 압축 0x69, u16 채널, u32 표본율, u16 비트, u16 깃발)
  패킷: u32 다음 패킷 크기 · u32 영상 머리(하위 23비트 = 영상 크기(소리 머리 4B×트랙 포함), 23~30 = 프레임 수, 31 = 확장 자료 있음)
        · u32 이 패킷 프레임 길이 합(ms) · 소리 트랙마다 u32(하위 23비트 = 소리 크기)
        · 영상 자료(영상 크기 − 4×트랙): [확장 자료 4B] + 프레임마다 (u32 머리: 하위 17비트 = (크기−4)/4, 17~ = 앞 프레임과의 시각 차 ms)
          + 32비트 단위로 바이트를 뒤집은 WMV2 자료 · 0 채움 · 소리 자료(트랙 순서)
        패킷 크기는 4096 배수(첫 패킷은 파일 머리와 합쳐 4096 배수)
  python tools/xmv.py <a.xmv>  → 구조 요약 + 같은 바이트 왕복 검사"""
import struct, sys

ALIGN = 4096


def bswap32(b):
    n = len(b) // 4
    return struct.pack('>%dI' % n, *struct.unpack('<%dI' % n, b[:n * 4]))


class Xmv:
    def __init__(self, data):
        d = self.raw = data
        self.first_size, self.first_this, self.max_packet = struct.unpack_from('<III', d, 0)
        assert d[12:16] == b'xobX', '매직 아님'
        self.version, self.width, self.height, self.duration = struct.unpack_from('<IIII', d, 16)
        self.ntrack, self.unk = struct.unpack_from('<HH', d, 32)
        self.tracks = [d[36 + 12 * k:48 + 12 * k] for k in range(self.ntrack)]
        self.hdr_len = 36 + 12 * self.ntrack
        self.packets = []
        p = self.hdr_len; size = self.first_this - self.hdr_len
        while p < len(d) and size:
            pk = self._parse(p, size)
            self.packets.append(pk)
            p += size; size = pk['next']

    def _parse(self, p, size):
        d = self.raw; na = self.ntrack
        nxt, v0, dur = struct.unpack_from('<III', d, p)
        asz = [struct.unpack_from('<I', d, p + 12 + 4 * k)[0] for k in range(na)]
        vsize = v0 & 0x7FFFFF; nf = (v0 >> 23) & 0xFF; ext = bool(v0 >> 31)
        vstart = p + 12 + 4 * na; vlen = vsize - 4 * na
        off = vstart; extra = None
        if ext:
            extra = d[off:off + 4]; off += 4
        frames = []
        for _ in range(nf):
            fh, = struct.unpack_from('<I', d, off)
            fs = (fh & 0x1FFFF) * 4 + 4; t = fh >> 17
            frames.append((t, bswap32(d[off + 4:off + 4 + fs])))
            off += 4 + fs
        pad = d[off:vstart + vlen]
        a = []; q = vstart + vlen
        for k in range(na):
            n = asz[k] & 0x7FFFFF; a.append((asz[k] & ~0x7FFFFF, d[q:q + n])); q += n
        assert q == p + size, ('패킷 크기 불일치', p, size, q - p)
        return dict(next=nxt, dur=dur, extra=extra, frames=frames, pad=pad, audio=a, v0hi=v0 & 0x7F800000 & 0, size=size)

    def frame_count(self):
        return sum(len(p['frames']) for p in self.packets)

    def build(self, new_frames=None, extra=None, keep_pad=False):
        """new_frames: 원래 순서의 WMV2 프레임 자료 목록(없으면 원래 것) → bytes.
        패킷 묶음·시각·소리는 그대로, 영상 자료만 바꾸고 크기를 다시 맞춘다."""
        na = self.ntrack; it = iter(new_frames) if new_frames is not None else None
        bodies = []
        for i, pk in enumerate(self.packets):
            v = bytearray()
            ext = pk['extra'] if extra is None or pk['extra'] is None else extra
            if ext is not None:
                v += ext
            for t, fd in pk['frames']:
                if it is not None:
                    fd = next(it)
                fd = fd + b'\0' * (-len(fd) % 4)
                if len(fd) < 4: fd = fd + b'\0' * (4 - len(fd))
                v += struct.pack('<I', ((len(fd) - 4) // 4) | (t << 17)) + bswap32(fd)
            if keep_pad:
                v += pk['pad']
            audio = b''.join(x for _, x in pk['audio'])
            fixed = 12 + 4 * na + len(audio)
            lead = self.hdr_len if i == 0 else 0
            total = lead + fixed + len(v)
            if not keep_pad:
                total += -total % ALIGN
                v += b'\0' * (total - lead - fixed - len(v))
            bodies.append((pk, bytes(v), total - lead))
        assert it is None or next(it, None) is None, '프레임 수 남음'
        out = bytearray()
        sizes = [s for _, _, s in bodies]
        maxp = max([sizes[0] + self.hdr_len] + sizes[1:])
        head = bytearray(self.raw[:self.hdr_len])
        struct.pack_into('<III', head, 0, sizes[1] if len(sizes) > 1 else 0, sizes[0] + self.hdr_len, max(maxp, self.max_packet) if keep_pad else maxp)
        out += head
        for i, (pk, v, size) in enumerate(bodies):
            nxt = sizes[i + 1] if i + 1 < len(sizes) else 0
            vsize = len(v) + 4 * na
            assert vsize < 0x800000
            v0 = vsize | (len(pk['frames']) << 23) | ((1 << 31) if pk['extra'] is not None else 0)
            out += struct.pack('<III', nxt, v0, pk['dur'])
            for hi, x in pk['audio']:
                out += struct.pack('<I', hi | len(x))
            out += v
            for _, x in pk['audio']:
                out += x
        return bytes(out)


if __name__ == '__main__':
    raw = open(sys.argv[1], 'rb').read(); x = Xmv(raw)
    print('%dx%d %dms 소리 %d · 패킷 %d · 프레임 %d · 최대 패킷 %d' % (x.width, x.height, x.duration, x.ntrack, len(x.packets), x.frame_count(), x.max_packet))
    rt = x.build(keep_pad=True)
    print('왕복(채움 유지) 같음:', rt == raw, len(rt), len(raw))


def avi_frames(path):
    """ffmpeg 가 만든 avi(wmv2) → (확장 자료, 프레임 목록)"""
    d = open(path, 'rb').read()
    i = d.find(b'strf'); n = struct.unpack_from('<I', d, i + 4)[0]; extra = d[i + 8 + 40:i + 8 + n]
    fr = []; p = d.find(b'movi') + 4
    while p < len(d) - 8:
        tag = d[p:p + 4]; n = struct.unpack_from('<I', d, p + 4)[0]
        if tag == b'LIST': p += 12; continue
        if tag == b'idx1': break
        if tag[2:] == b'dc': fr.append(d[p + 8:p + 8 + n])
        p += 8 + n + (n & 1)
    return extra, fr


def wmv2_extra_to_xmv(ex):
    """표준 WMV2 확장 자료(BE u32, 하위 16비트 깃발) → XMV 저장 4B(LE u32: mspel·loop·abt·j_type·top_left·per_mb_rl·slice×3)"""
    v = struct.unpack('>I', ex[:4])[0]
    b = lambda n: (v >> n) & 1
    x = b(15) | b(14) << 1 | b(13) << 2 | b(12) << 3 | b(11) << 4 | b(10) << 5 | ((v >> 7) & 7) << 6
    return struct.pack('<I', x)


def split_packet(x, i, k, block=72):
    """x.packets[i] 를 프레임 k 앞에서 둘로(12-19: 영상 자리가 좁은 패킷 화질용). 소리는 block 경계에서 프레임 시간 비율로,
    길이 칸(dur)도 같은 비율로 나눠 합계 유지. 확장 자료는 앞쪽에."""
    p = x.packets[i]; fr = p['frames']; assert 0 < k < len(fr)
    tsum = sum(t for t, _ in fr) or len(fr); ta = sum(t for t, _ in fr[:k]) if tsum != len(fr) else k
    A, B = [], []
    for hi, data in p['audio']:
        nb = len(data) // block; ka = round(nb * ta / tsum)
        A.append((hi, data[:ka * block])); B.append((hi, data[ka * block:]))
    da = round(p['dur'] * ta / tsum)
    pa = dict(p, frames=fr[:k], audio=A, dur=da, pad=b'')
    pb = dict(p, frames=fr[k:], audio=B, dur=p['dur'] - da, extra=None, pad=b'')
    x.packets[i:i + 1] = [pa, pb]
