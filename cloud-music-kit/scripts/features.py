#!/usr/bin/env python3
"""音频特征提取（纯 numpy，无 librosa）：BPM/节拍强度/质心/平坦度/高频占比/响度。
用于「节奏强不吵」硬门槛筛选。分析区段取 35%-65%（避开开头失配片段）。
用法: python features.py <音频文件> [--json]
依赖: numpy, soundfile
"""
import argparse, json, sys
import numpy as np

SR = 22050
N_FFT, HOP = 2048, 512


def load(path):
    import soundfile as sf
    y, sr = sf.read(path, dtype='float32', always_2d=True)
    y = y.mean(axis=1)
    if sr != SR:  # 线性重采样
        n = int(len(y) * SR / sr)
        y = np.interp(np.linspace(0, len(y) - 1, n), np.arange(len(y)), y)
    return y


def onset_envelope(y):
    win = np.hanning(N_FFT)
    frames = np.lib.stride_tricks.sliding_window_view(y, N_FFT)[::HOP]
    S = np.abs(np.fft.rfft(frames * win, axis=1))
    flux = np.diff(S, axis=0).clip(min=0).sum(axis=1)
    return flux


def estimate_bpm(flux):
    ac = np.correlate(flux - flux.mean(), flux - flux.mean(), mode='full')
    ac = ac[len(ac)//2:]
    ac /= (ac[0] or 1)
    # BPM 60-180 → lag 范围（帧率 = SR/HOP）
    fps = SR / HOP
    lo, hi = int(60/180*fps), int(60/60*fps)
    best, best_lag = -1, lo
    for L in range(lo, min(hi, len(ac)-1)):
        # 梳状滤波 + 85-130 甜区先验
        score = ac[L] + 0.5*ac[2*L] + 0.33*ac[3*L]
        bpm = 60 * fps / L
        if 85 <= bpm <= 130:
            score *= 1.25
        if score > best:
            best, best_lag = score, L
    return round(60 * fps / best_lag, 1), round(float(ac[best_lag]), 3)


def features(path):
    y = load(path)
    a, b = int(len(y)*0.35), int(len(y)*0.65)
    seg = y[a:b]
    if len(seg) < N_FFT:
        return {'fail': '区段过短'}
    flux = onset_envelope(y)
    bpm, beat = estimate_bpm(flux)
    win = np.hanning(N_FFT)
    frames = np.lib.stride_tricks.sliding_window_view(seg, N_FFT)[::HOP]
    S = np.abs(np.fft.rfft(frames * win, axis=1)) + 1e-9
    p = S / S.sum(axis=1, keepdims=True)
    freq = np.fft.rfftfreq(N_FFT, 1/SR)
    centroid = float((p * freq).sum(axis=1).mean())
    flatness = float(np.exp(np.log(S).mean(axis=1)).mean() / S.mean(axis=1).mean())
    high = float(p[:, freq > 2000].sum(axis=1).mean())
    rms = np.sqrt((seg**2).mean())
    dbfs = round(float(20*np.log10(rms + 1e-9)), 1)
    return {'bpm': bpm, 'beat_strength': beat, 'centroid': round(centroid, 1),
            'flatness': round(flatness, 3), 'high_ratio': round(high, 3),
            'dbfs': dbfs, 'dur': round(len(y)/SR, 1)}


def pass_hard_gate(f):
    """「节奏强不吵」硬门槛。"""
    return (f.get('bpm') and 85 <= f['bpm'] <= 140
            and f.get('beat_strength', 0) >= 0.22
            and 100 <= f.get('dur', 0) <= 400
            and f.get('centroid', 9999) <= 3500
            and f.get('flatness', 9) <= 0.35
            and f.get('high_ratio', 9) <= 0.5
            and f.get('dbfs', -99) >= -22)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('audio')
    ap.add_argument('--json')
    a = ap.parse_args()
    f = features(a.audio)
    f['pass_gate'] = pass_hard_gate(f) if 'fail' not in f else False
    print(json.dumps(f, ensure_ascii=False, indent=2))
    if a.json:
        json.dump(f, open(a.json, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)


if __name__ == '__main__':
    main()
