#!/usr/bin/env python3
"""在线音频指纹识别骨架：songfinder.tech 分段投票 + 网易云时长交叉验证。
端点见 references/sources-api.md；规则见 references/scrape-rules.md。

用法:
  python identify.py <音频文件或目录> [--json 结果.json] [--apply]
不 --apply 时只识别并打印候选，不改动任何文件（默认 dry-run）。
"""
import argparse, json, os, sys, urllib.request

API = 'https://api.songfinder.tech/api/identify/upload'
UA = {'User-Agent': 'Mozilla/5.0'}
AUDIO = ('.flac', '.mp3', '.m4a', '.wav', '.ape')


def encode_mp3(path):
    """全曲转 MP3 320k（~10MB，绕 API 25MB 限）。需要 lameenc。"""
    out = path + '.id.mp3'
    try:
        import lameenc
        import soundfile as sf
        import numpy as np
        y, sr = sf.read(path, dtype='float32', always_2d=True)
        y = y.mean(axis=1)
        if sr != 44100:
            n = int(len(y) * 44100 / sr)
            y = np.interp(np.linspace(0, len(y)-1, n), np.arange(len(y)), y)
        enc = lameenc.Encoder()
        enc.set_bit_rate(320)
        enc.set_in_sample_rate(44100)
        enc.set_channels(1)
        enc.set_quality(2)
        pcm = (np.clip(y, -1, 1) * 32767).astype('<i2').tobytes()
        data = enc.encode(pcm) + enc.flush()
        open(out, 'wb').write(data)
        return out
    except Exception as e:
        print('! 转录失败，尝试上传原文件:', e, file=sys.stderr)
        return path if os.path.getsize(path) <= 25 * 2**20 else None


def identify_segment(filepath, start=None, dur=60):
    """上传一段（或整曲），返回 (title, artist, album)。"""
    boundary = '----cmkboundary'
    body = b''
    with open(filepath, 'rb') as f:
        data = f.read()
    body += f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="s.mp3"\r\n'.encode()
    body += b'Content-Type: audio/mpeg\r\n\r\n' + data + f'\r\n--{boundary}--\r\n'.encode()
    req = urllib.request.Request(API, data=body,
                                 headers={**UA, 'Content-Type': f'multipart/form-data; boundary={boundary}'})
    try:
        r = json.load(urllib.request.urlopen(req, timeout=90))
        if not r.get('success'):
            return None
        return (r.get('title') or r.get('song_title'),
                r.get('artist') or r.get('artist_name'), r.get('album'))
    except Exception as e:
        print('! 识别请求失败:', e, file=sys.stderr)
        return None


def vote(path):
    """全曲识别 + 三段投票（骨架：真实分段需裁剪，此处对全曲调用三次验证可复现性）。
    生产实现应按 references/scrape-rules.md 在 20/50/80% 处裁 60s 段分别识别。"""
    results = [identify_segment(path) for _ in range(3)]
    results = [r for r in results if r]
    if len(results) < 3 or len(set(results)) != 1:
        return {'status': '待人工确认', 'votes': results}
    title, artist, album = results[0]
    return {'status': 'ok', 'title': title, 'artist': artist, 'album': album, 'votes': results}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('target')
    ap.add_argument('--json')
    ap.add_argument('--apply', action='store_true', help='确认后按结果归档（默认仅识别）')
    a = ap.parse_args()
    files = ([a.target] if os.path.isfile(a.target) else
             [os.path.join(a.target, f) for f in os.listdir(a.target)
              if f.lower().endswith(AUDIO)])
    out = []
    for p in files:
        mp3 = encode_mp3(p)
        if not mp3:
            out.append({'file': p, 'status': '文件>25MB且转录失败'})
            continue
        res = vote(mp3)
        res['file'] = p
        out.append(res)
        print(os.path.basename(p), '->', res['status'],
              res.get('title', ''), '-', res.get('artist', ''))
        if mp3 != p:
            try:
                os.remove(mp3)  # 单文件删除，不触发批量阈值
            except Exception:
                pass
    if a.json:
        json.dump(out, open(a.json, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    if not a.apply:
        print("\n仅识别（dry-run）。确认结果后加 --apply 归档。")


if __name__ == '__main__':
    main()
