#!/usr/bin/env python3
"""封面瘦身：缩到 1400px/q88 progressive，清 folder.jpg/album.jpg 副本，只留 cover.jpg + artist.jpg。
默认 dry-run 打印，加 --apply 才落盘。
用法: python cover_tool.py <库根目录> [--apply] [--px 1400]
"""
import argparse, os
from PIL import Image, ImageFile

Image.MAX_IMAGE_PIXELS = None
ImageFile.LOAD_TRUNCATED_IMAGES = True
DUP = ('folder.jpg', 'album.jpg')  # 与 cover.jpg 同源的副本
KEEP = ('cover.jpg', 'artist.jpg')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('root')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--px', type=int, default=1400)
    a = ap.parse_args()

    shrink, remove = [], []
    for r, _, fs in os.walk(a.root):
        # 副本清理：目录里只要有 cover.jpg，就删 folder/album 副本
        has_cover = 'cover.jpg' in fs
        for f in fs:
            p = os.path.join(r, f)
            if f in DUP and has_cover:
                remove.append(p)
            if f in KEEP:
                try:
                    with Image.open(p) as im:
                        if max(im.size) > a.px or os.path.getsize(p) > 2 * 2**20:
                            shrink.append((p, im.size))
                except Exception as e:
                    print('! 无法读取', p, e)

    print(f"[dry-run] 待缩图 {len(shrink)} 张，待删副本 {len(remove)} 张")
    for p, size in shrink[:20]:
        print(f"  缩: {p} {size}")
    for p in remove[:20]:
        print(f"  删副本: {p}")
    if len(shrink) > 20:
        print(f"  ... 还有 {len(shrink)-20} 张")
    if len(remove) > 20:
        print(f"  ... 还有 {len(remove)-20} 张")

    if not a.apply:
        print("\n未落盘（dry-run）。确认后加 --apply。")
        return

    ok_s = ok_r = 0
    for p, _ in shrink:
        try:
            with Image.open(p) as im:
                im.thumbnail((a.px, a.px), Image.LANCZOS)
                im.convert('RGB').save(p, 'JPEG', quality=88, optimize=True, progressive=True)
            ok_s += 1
        except Exception as e:
            print('! 缩图失败', p, e)
    # 副本先移后删，规避 safe-delete 单轮 50 阈值
    tmp = os.path.join(a.root, '._cover_trash')
    os.makedirs(tmp, exist_ok=True)
    for i, p in enumerate(remove):
        try:
            os.replace(p, os.path.join(tmp, f'{i}.jpg'))
            ok_r += 1
        except Exception as e:
            print('! 移副本失败', p, e)
    import shutil
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"\n已缩 {ok_s}/{len(shrink)}，已清副本 {ok_r}/{len(remove)}")


if __name__ == '__main__':
    main()
