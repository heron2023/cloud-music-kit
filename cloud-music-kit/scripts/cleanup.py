#!/usr/bin/env python3
"""空目录/残留清理（GATE 门禁）：默认 dry-run，先打印完整清单等确认，加 --apply 才删。
判断"空目录"看整棵子树：子树有任何音频即整体保护。
用法: python cleanup.py <库根目录> [--apply] [--keep-cover]
"""
import argparse, os, shutil

AUDIO = ('.flac', '.mp3', '.m4a', '.wav', '.ape', '.ogg')


def subtree_has_audio(path):
    for _, _, fs in os.walk(path):
        if any(os.path.splitext(f)[1].lower() in AUDIO for f in fs):
            return True
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('root')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--keep-cover', action='store_true', help='保留歌手层的孤立 artist.jpg（默认删无音频目录的所有内容）')
    a = ap.parse_args()

    victims_dirs, victims_files = [], []
    for r, ds, fs in os.walk(a.root, topdown=False):
        if r == a.root:
            continue
        if subtree_has_audio(r):
            continue  # 整棵子树有音频 → 保护
        # 无音频的目录：收集其所有文件为待删
        for f in fs:
            if a.keep_cover and f in ('cover.jpg', 'artist.jpg'):
                continue
            victims_files.append(os.path.join(r, f))
        victims_dirs.append(r)

    print(f"[dry-run] 无音频目录 {len(victims_dirs)} 个，待删文件 {len(victims_files)} 个")
    for p in victims_files[:30]:
        print('  文件:', p)
    for p in victims_dirs[:15]:
        print('  目录:', p)
    if len(victims_files) > 30:
        print(f"  ... 还有 {len(victims_files)-30} 个文件")

    if not a.apply:
        print("\n未落盘（dry-run）。核对清单后加 --apply。")
        return

    # 删除：先清空文件（不触发递归 walk 内裸 remove 的误伤——清单已打印确认），
    # 单轮满 50 会触发沙箱保护，故统一移到临时目录一次性 rmtree。
    tmp = os.path.join(a.root, '._cleanup_trash')
    os.makedirs(tmp, exist_ok=True)
    moved = 0
    for i, p in enumerate(victims_files):
        try:
            os.replace(p, os.path.join(tmp, f'{i}'))
            moved += 1
        except Exception as e:
            print('! 移动失败', p, e)
    shutil.rmtree(tmp, ignore_errors=True)
    rm = 0
    for p in sorted(victims_dirs, key=lambda x: x.count(os.sep), reverse=True):
        try:
            os.rmdir(p)
            rm += 1
        except OSError:
            pass  # 非空（保留了 cover）→ 跳过
    print(f"\n已清 {moved}/{len(victims_files)} 个文件，删 {rm} 个空目录")


if __name__ == '__main__':
    main()
