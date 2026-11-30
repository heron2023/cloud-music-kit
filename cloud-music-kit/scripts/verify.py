#!/usr/bin/env python3
"""音乐库校验：魔数/标签/封面/歌词/库间查重/实数统计。
用法:
  python verify.py <库根目录> [--compare <另一库根>] [--json 输出.json]
输出: 终端摘要 + 可选 JSON 报告。计数一律以文件系统扫描为准。
"""
import argparse, json, os, re
from collections import Counter

AUDIO = ('.flac', '.mp3', '.m4a', '.wav', '.ape', '.ogg')
MAGIC = {
    '.flac': lambda h: h.startswith(b'fLaC'),
    '.mp3': lambda h: h.startswith(b'ID3') or h[:2] in (b'\xff\xfb', b'\xff\xf3', b'\xff\xf2'),
    '.m4a': lambda h: h[4:8] == b'ftyp' or h.startswith(b'ID3'),  # ID3 标签可能前置
    '.ogg': lambda h: h.startswith(b'OggS'),
    '.wav': lambda h: h.startswith(b'RIFF'),
}


def scan(root):
    """返回 (音频路径列表, 规范化文件名集合)。"""
    files, names = [], set()
    for r, _, fs in os.walk(root):
        for f in fs:
            ext = os.path.splitext(f)[1].lower()
            if ext in AUDIO:
                files.append(os.path.join(r, f))
                names.add(os.path.splitext(f)[0].lower())
    return files, names


def norm(s):
    return re.sub(r'[\s\(\)（）\-—·]', '', s).lower()


def check_magic(p):
    ext = os.path.splitext(p)[1].lower()
    fn = MAGIC.get(ext)
    if not fn:
        return True
    try:
        with open(p, 'rb') as f:
            return fn(f.read(16))
    except Exception:
        return False


def check_tags(p):
    try:
        from mutagen.flac import FLAC
        from mutagen.mp3 import MP3
        ext = os.path.splitext(p)[1].lower()
        if ext == '.flac':
            a = FLAC(p)
            return bool(a.get('title')) and len(a.pictures) > 0
        if ext == '.mp3':
            a = MP3(p)
            return 'TIT2' in a
    except Exception:
        pass
    return None  # 无法判定（m4a/wav 等），不计入


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('root')
    ap.add_argument('--compare', action='append', default=[], help='另一个库根目录，可多次')
    ap.add_argument('--json')
    a = ap.parse_args()

    files, names = scan(a.root)
    bad_magic = [p for p in files if not check_magic(p)]
    tagged = [p for p in files if check_tags(p) is True]
    untagged = [p for p in files if check_tags(p) is False]
    lrc = sum(1 for p in files if os.path.exists(os.path.splitext(p)[0] + '.lrc'))
    covers = sum(1 for r, _, fs in os.walk(a.root) for f in fs if f == 'cover.jpg')
    artists = sum(1 for r, _, fs in os.walk(a.root) for f in fs if f == 'artist.jpg')
    big_covers = []
    for r, _, fs in os.walk(a.root):
        for f in fs:
            if f in ('cover.jpg', 'artist.jpg'):
                p = os.path.join(r, f)
                if os.path.getsize(p) > 2 * 2**20:
                    big_covers.append(p)
    fmt = Counter(os.path.splitext(p)[1].lower() for p in files)
    size = sum(os.path.getsize(p) for p in files) / 2**30

    dups = {}
    for lib in a.compare:
        _, other = scan(lib)
        hit = sorted(n for n in names if n in {norm(x) for x in other})
        dups[lib] = hit

    report = {
        'root': a.root,
        '音频总数': len(files),
        '格式': dict(fmt),
        '总大小GB': round(size, 2),
        '魔数异常': len(bad_magic),
        '有标签': len(tagged),
        '无标签': len(untagged),
        '歌词数': lrc,
        'cover.jpg': covers,
        'artist.jpg': artists,
        '超大封面(>2MB)': big_covers,
        '库间重复': {k: len(v) for k, v in dups.items()},
    }
    for k, v in report.items():
        if isinstance(v, (int, float, str, dict)) and not isinstance(v, list):
            print(f"{k}: {v}")
    if bad_magic:
        print("\n魔数异常文件:")
        for p in bad_magic[:20]:
            print('  ', p)
    for lib, hit in dups.items():
        if hit:
            print(f"\n与 {lib} 重复 {len(hit)}:")
            for n in hit[:20]:
                print('  ', n)
    if a.json:
        json.dump(report, open(a.json, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
        print(f"\nJSON 报告: {a.json}")


if __name__ == '__main__':
    main()
