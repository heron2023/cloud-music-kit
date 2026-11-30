#!/usr/bin/env python3
"""环境预检：依赖、磁盘余量、目标路径占用。
用法: python precheck.py <库根目录> [--need-audio]
退出码: 0=全通过 1=有缺项(逐条打印建议)"""
import argparse, importlib.util, os, shutil, sys

AUDIO = ('.flac', '.mp3', '.m4a', '.wav', '.ape', '.ogg')
DEPS = {'mutagen': '标签读写', 'PIL': '封面处理', 'numpy': '音频特征',
        'soundfile': '无损编码', 'lameenc': '指纹转录MP3'}


def check_deps():
    problems = []
    for mod, why in DEPS.items():
        if importlib.util.find_spec(mod) is None:
            problems.append(f"缺依赖 {mod}（用于{why}）：pip install {mod} -i https://mirrors.aliyun.com/pypi/simple/")
    return problems


def check_disk(root, min_gb=2):
    try:
        free = shutil.disk_usage(root).free / 2**30
        if free < min_gb:
            return [f"磁盘余量不足 {free:.1f}GB < {min_gb}GB"]
    except Exception as e:
        return [f"磁盘检查失败: {e}"]
    return []


def check_path(root, need_audio=False):
    problems = []
    if not os.path.isdir(root):
        problems.append(f"库根目录不存在: {root}")
        return problems
    n = sum(1 for r, _, fs in os.walk(root)
            for f in fs if os.path.splitext(f)[1].lower() in AUDIO)
    print(f"[info] 现有音频 {n} 首")
    if need_audio and n == 0:
        problems.append("库内无音频文件（本任务要求源目录有音频）")
    # 占用检查（Windows）：列出可能的播放器进程提示
    if os.name == 'nt':
        problems.append("[提示] 若库内有正在播放的文件，删除前须让用户切歌（foobar2000 句柄占用）")
    return problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('root')
    ap.add_argument('--need-audio', action='store_true')
    ap.add_argument('--min-gb', type=float, default=2)
    a = ap.parse_args()
    problems = []
    problems += check_deps()
    problems += check_disk(a.root, a.min_gb)
    problems += check_path(a.root, a.need_audio)
    real = [p for p in problems if not p.startswith('[提示]')]
    for p in problems:
        print(('!' if p.startswith('[提示]') else 'X'), p)
    if real:
        print(f"预检未通过：{len(real)} 项缺漏")
        sys.exit(1)
    print("预检通过")


if __name__ == '__main__':
    main()
