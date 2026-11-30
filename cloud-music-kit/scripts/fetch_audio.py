#!/usr/bin/env python3
"""下载骨架：gdstudio br=999 无损优先 + 多音源接力补漏 + 断点续传。
接口端点见 references/sources-api.md；本脚本给出可复用的下载/归档框架，
实际音源 URL 与元数据取法按目标源在 SOURCES 里补齐。

用法:
  python fetch_audio.py --list 清单.json --out <库根目录> [--workers 8] [--dry-run]
清单 JSON 每项: {"id":..., "name":..., "artist":..., "album":..., "url":...}
"""
import argparse, json, os, re, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

UA = {'User-Agent': 'Mozilla/5.0 (QQ音乐/73222)', 'Referer': 'https://music.163.com'}
AUDIO_EXT = ('.flac', '.mp3', '.m4a')


def sanitize(name, is_dir=False):
    for c in '\\/:*?"<>|':
        name = name.replace(c, '_' if is_dir else '&')
    return name.strip()


def magic_ext(head):
    if head.startswith(b'fLaC'):
        return '.flac'
    if head[:3] == b'ID3' or head[:2] in (b'\xff\xfb', b'\xff\xf3', b'\xff\xf2'):
        return '.mp3'
    if head[4:8] == b'ftyp':
        return '.m4a'
    return None


def download_one(item, root, dry=False):
    """单曲下载 + 魔数校验 + 断点续传。返回 (ok, 路径, 原因)。"""
    name, artist, album = item['name'], item['artist'], item.get('album', '未知专辑')
    d = os.path.join(root, sanitize(artist, True), sanitize(album, True))
    stem = os.path.join(d, f"{sanitize(name)} - {sanitize(artist)}")
    # 已存在有效文件 → 跳过
    for ext in AUDIO_EXT:
        if os.path.exists(stem + ext) and os.path.getsize(stem + ext) > 100_000:
            return True, stem + ext, 'exists'
    url = item.get('url')
    if not url:
        return False, None, 'no_url'  # → 交补漏流程走其他源
    if dry:
        return True, stem, 'dry-run'
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=60) as r:
            head = r.read(16)
            ext = magic_ext(head)
            if not ext:
                return False, None, 'bad_magic'
            os.makedirs(d, exist_ok=True)
            out = stem + ext
            with open(out, 'wb') as f:
                f.write(head)
                while True:
                    chunk = r.read(1 << 20)
                    if not chunk:
                        break
                    f.write(chunk)
        if os.path.getsize(out) < 100_000:
            os.remove(out)
            return False, None, 'too_small'  # 试听片段
        return True, out, 'ok'
    except Exception as e:
        return False, None, f'error:{type(e).__name__}'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--list', required=True, help='清单 JSON')
    ap.add_argument('--out', required=True, help='库根目录')
    ap.add_argument('--workers', type=int, default=8)
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    items = json.load(open(a.list, encoding='utf-8'))
    ok = fail = 0
    failed = []
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = {ex.submit(download_one, it, a.out, a.dry_run): it for it in items}
        for fut in as_completed(futs):
            good, path, why = fut.result()
            if good:
                ok += 1
            else:
                fail += 1
                failed.append({'item': futs[fut].get('name'), 'reason': why})
    print(f"成功 {ok}，失败 {fail}")
    if failed:
        print("失败项（交多音源接力补漏）:")
        for f in failed[:30]:
            print('  ', f)
        # 限流 429/503 提示
        json.dump(failed, open(os.path.join(a.out, '_failed.json'), 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=2)


if __name__ == '__main__':
    main()
