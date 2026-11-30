# -*- coding: utf-8 -*-
"""按 CUE 把整轨 WAV 切成逐曲 WAV（纯标准库，无外部依赖）。

用法:
  python split_cue.py <专辑.cue> <整轨.wav> [--out 输出目录] [--index 00|01] [--dry-run]

要点:
- 边界默认取 INDEX 00（去掉轨间预间隙静音），与官方曲目时长逐轨吻合；无 INDEX 00 时回落到 INDEX 01。
- 纯字节切片 + 重建 44 字节 RIFF 头，位深/声道/采样率原样保留，不重编码。
- CUE 常见 UTF-8(BOM) / GBK / UTF-16 编码，自动探测。
- 输出命名 `{轨号:02d} {标题}.wav`；--dry-run 只打印清单不落盘。
"""
import argparse
import os
import re
import struct
import sys
import time


def read_text(path):
    raw = open(path, 'rb').read()
    for enc in ('utf-8-sig', 'utf-8', 'gbk', 'utf-16'):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode('utf-8', 'replace')


def parse_cue(path):
    """返回 (album_title, performer, tracks[dict])。"""
    text = read_text(path)
    album, performer = '', ''
    tracks = []
    cur = None

    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith('REM'):
            continue
        m = re.match(r'^TRACK\s+(\d+)\s+(\S+)', line, re.I)
        if m:
            cur = {'no': int(m.group(1)), 'type': m.group(2).upper(),
                   'title': '', 'performer': '', 'idx00': None, 'idx01': None}
            tracks.append(cur)
            continue
        m = re.match(r'^TITLE\s+"?(.*?)"?$', line, re.I)
        if m:
            if cur is None:
                album = m.group(1)
            else:
                cur['title'] = m.group(1)
            continue
        m = re.match(r'^PERFORMER\s+"?(.*?)"?$', line, re.I)
        if m:
            if cur is None:
                performer = m.group(1)
            else:
                cur['performer'] = m.group(1)
            continue
        m = re.match(r'^INDEX\s+(\d+)\s+(\d+):(\d+):(\d+)', line, re.I)
        if m and cur is not None:
            mm, ss, ff = (int(m.group(i)) for i in (2, 3, 4))
            sec = mm * 60 + ss + ff / 75.0
            key = 'idx%02d' % int(m.group(1))
            if key in ('idx00', 'idx01'):
                cur[key] = sec
    return album, performer, tracks


def read_wav_header(f):
    """校验 RIFF/WAVE，返回 (fmt_chunk, data_off, data_len, block_align, rate, bits, ch)。"""
    if f.read(4) != b'RIFF':
        raise ValueError('不是 RIFF 文件')
    f.read(4)
    if f.read(4) != b'WAVE':
        raise ValueError('不是 WAVE 文件')
    fmt_chunk = None
    data_off = data_len = None
    while True:
        cid = f.read(4)
        if len(cid) < 4:
            raise ValueError('WAV 缺少 data chunk')
        sz = struct.unpack('<I', f.read(4))[0]
        if cid == b'fmt ':
            fmt_chunk = f.read(sz)
        elif cid == b'data':
            data_off = f.tell()
            data_len = sz
            break
        else:
            f.seek(sz + (sz & 1), 1)
    _fmt, ch, rate, _br, block_align, bits = struct.unpack('<HHIIHH', fmt_chunk[:16])
    return fmt_chunk, data_off, data_len, block_align, rate, bits, ch


def split(cue_path, wav_path, out_dir=None, prefer='00', dry=False):
    album, performer, tracks = parse_cue(cue_path)
    if not tracks:
        raise ValueError('CUE 里没解析到 TRACK，检查文件格式')

    out_dir = out_dir or os.path.join(os.path.dirname(os.path.abspath(wav_path)), 'tracks')
    if not dry:
        os.makedirs(out_dir, exist_ok=True)

    bound_key = 'idx' + prefer
    fallback_key = 'idx00' if prefer == '01' else 'idx01'

    with open(wav_path, 'rb') as f:
        fmt_chunk, data_off, data_len, block_align, rate, bits, ch = read_wav_header(f)
        total_frames = data_len // block_align
        print('源: %dHz %dbit %dch  block=%d  共 %s 帧 = %.2fs'
              % (rate, bits, ch, block_align, format(total_frames, ','), total_frames / rate))
        if album:
            print('专辑: %s%s' % (album, (' / ' + performer) if performer else ''))
        print('输出: %s%s' % (out_dir, '（dry-run，不落盘）' if dry else ''))
        print('边界: INDEX %s%s' % (prefer, '' if all(t[bound_key] is not None for t in tracks)
                                    else '（缺失轨回落 INDEX 01/00）'))

        for i, t in enumerate(tracks):
            start = t[bound_key]
            if start is None:
                start = t[fallback_key]
            if start is None:
                start = tracks[i - 1]['idx01'] if i else 0.0
            # 终点 = 下一轨起点（优先同一边界类型），末轨到文件末尾
            if i + 1 < len(tracks):
                nxt = tracks[i + 1]
                end = nxt[bound_key] if nxt[bound_key] is not None else nxt[fallback_key]
            else:
                end = None

            f0 = max(0, min(int(round(start * rate)), total_frames))
            f1 = total_frames if end is None else max(f0, min(int(round(end * rate)), total_frames))
            nbytes = (f1 - f0) * block_align
            dur = (f1 - f0) / rate
            title = t['title'] or ('Track %02d' % t['no'])
            safe = re.sub(r'[\\/:*?"<>|]', '&', title).strip()
            dst = os.path.join(out_dir, '%02d %s.wav' % (t['no'], safe))
            print('  %02d %-24s %7.2fs  %d:%02d  %6.2f MB'
                  % (t['no'], safe[:24], dur, int(dur) // 60, int(dur) % 60, nbytes / 1048576))

            if dry:
                continue
            f.seek(data_off + f0 * block_align)
            with open(dst, 'wb') as o:
                o.write(b'RIFF' + struct.pack('<I', 36 + nbytes) + b'WAVE')
                o.write(b'fmt ' + struct.pack('<I', 16) + fmt_chunk[:16])
                o.write(b'data' + struct.pack('<I', nbytes))
                left = nbytes
                while left > 0:
                    buf = f.read(min(1 << 22, left))
                    if not buf:
                        break
                    o.write(buf)
                    left -= len(buf)

    print('完成' if dry else '切轨完成 -> ' + out_dir)
    return len(tracks)


def main():
    ap = argparse.ArgumentParser(description='按 CUE 把整轨 WAV 切成逐曲 WAV（无损字节切片）')
    ap.add_argument('cue', help='CUE 文件路径')
    ap.add_argument('wav', help='整轨 WAV 文件路径')
    ap.add_argument('--out', help='输出目录（默认 WAV 同级 tracks/）')
    ap.add_argument('--index', choices=['00', '01'], default='00',
                    help='切点取 INDEX 00（默认，去预间隙）或 INDEX 01')
    ap.add_argument('--dry-run', action='store_true', help='只打印清单不落盘')
    a = ap.parse_args()

    for p in (a.cue, a.wav):
        if not os.path.isfile(p):
            sys.exit('文件不存在: %s' % p)

    t0 = time.time()
    try:
        split(a.cue, a.wav, a.out, a.index, a.dry_run)
    except Exception as e:
        sys.exit('切轨失败: %s' % e)
    print('耗时 %.1fs' % (time.time() - t0))


if __name__ == '__main__':
    main()
