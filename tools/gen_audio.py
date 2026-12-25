#!/usr/bin/env python3
"""
ASHENBOUND - procedural audio generator (music + SFX).

Everything in assets/audio is synthesized from scratch with numpy + the
Python standard library.  Music is rendered mono 44.1 kHz, loop-wrapped to an
exact number of bars, and encoded to OGG Vorbis through ffmpeg (libvorbis).
SFX are written as 16-bit mono 44.1 kHz WAV files.

Usage:
    python3 tools/gen_audio.py                    # music + sfx + manifest
    python3 tools/gen_audio.py --only music
    python3 tools/gen_audio.py --only sfx
    python3 tools/gen_audio.py --tracks menu,boss --sfx jump,dash
    python3 tools/gen_audio.py --jobs 2           # parallel workers

Deterministic: every RNG is seeded from a stable hash of the item name.
"""
import argparse
import json
import math
import os
import subprocess
import sys
import tempfile
import time
import wave
import zlib
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np

SR = 44100
ROOT = Path(__file__).resolve().parent.parent
AUDIO_DIR = ROOT / "assets" / "audio"
MUSIC_DIR = AUDIO_DIR / "music"
SFX_DIR = AUDIO_DIR / "sfx"
MANIFEST = ROOT / "tools" / "audio_manifest.json"
SEED = 0xA5E8B0
TWO_PI = 2.0 * math.pi


# =============================================================================
#  Core utilities
# =============================================================================

def rng_for(*keys, salt=0):
    s = "|".join(str(k) for k in keys)
    return np.random.default_rng((SEED + zlib.crc32(s.encode("utf-8")) * 2654435761 + salt * 7919) & 0xFFFFFFFF)


def mtof(m):
    return 440.0 * 2.0 ** ((m - 69) / 12.0)


_NOTE_BASE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def n2m(name):
    """'C#4' / 'Bb2' -> MIDI note number."""
    s = name.strip()
    base = _NOTE_BASE[s[0].upper()]
    i = 1
    while i < len(s) and s[i] in "#b":
        base += 1 if s[i] == "#" else -1
        i += 1
    return 12 * (int(s[i:]) + 1) + base


def ch(*names):
    return tuple(n2m(n) for n in names)


def db_to_lin(db):
    return 10.0 ** (db / 20.0)


def lin_to_db(x):
    return 20.0 * math.log10(max(float(x), 1e-12))


def norm_peak(y, peak=1.0):
    m = float(np.max(np.abs(y))) if len(y) else 0.0
    return y * (peak / m) if m > 1e-12 else y


def fade_edges(y, fin=0.002, fout=0.01):
    y = np.array(y, dtype=np.float64, copy=True)
    n = len(y)
    ni = min(n, int(fin * SR))
    no = min(n, int(fout * SR))
    if ni > 1:
        y[:ni] *= 0.5 - 0.5 * np.cos(np.linspace(0.0, np.pi, ni))
    if no > 1:
        y[n - no:] *= 0.5 + 0.5 * np.cos(np.linspace(0.0, np.pi, no))
    return y


def env_adsr(n, a, d, s, r):
    """Cosine attack, exponential decay to sustain s, cosine release over n samples."""
    if n <= 0:
        return np.zeros(0)
    t = np.arange(n) / SR
    a = max(a, 1e-5)
    e = 0.5 - 0.5 * np.cos(np.pi * np.clip(t / a, 0.0, 1.0))
    decay = s + (1.0 - s) * np.exp(-np.maximum(t - a, 0.0) / max(d, 1e-5))
    e = e * decay
    nr = min(n, int(r * SR))
    if nr > 1:
        e[n - nr:] *= 0.5 + 0.5 * np.cos(np.linspace(0.0, np.pi, nr))
    return e


def env_perc(n, attack=0.002, decay=0.1, hold=0.0):
    t = np.arange(n) / SR
    e = np.exp(-np.maximum(t - attack - hold, 0.0) / max(decay, 1e-5))
    na = max(1, min(n, int(attack * SR)))
    e[:na] *= 0.5 - 0.5 * np.cos(np.linspace(0.0, np.pi, na))
    return e


# =============================================================================
#  FFT-domain filtering / convolution / reverb
# =============================================================================

def _fft_core(x, lp, hp, lp_order, hp_order, peaks):
    n = len(x)
    if n < 4:
        return x.copy()
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1.0 / SR)
    fs = np.maximum(f, 1e-3)
    H = np.ones(len(f))
    if lp:
        H *= 1.0 / np.sqrt(1.0 + (fs / lp) ** (2 * lp_order))
    if hp:
        H *= (fs / hp) ** hp_order / np.sqrt(1.0 + (fs / hp) ** (2 * hp_order))
    if peaks:
        for fc, gdb, width in peaks:
            g = db_to_lin(gdb) - 1.0
            H *= 1.0 + g * np.exp(-0.5 * (np.log2(fs / fc) / width) ** 2)
    if hp:
        H[0] = 0.0
    return np.fft.irfft(X * H, n)


def fft_filter(x, lp=None, hp=None, lp_order=2, hp_order=2, peaks=None, pad=True):
    """Zero-phase magnitude filter (Butterworth-like, optional bell peaks)."""
    x = np.asarray(x, dtype=np.float64)
    n0 = len(x)
    if n0 < 4:
        return x.copy()
    if pad:
        p = min(4096, max(512, n0 // 2))
        n = 1 << int(math.ceil(math.log2(n0 + 2 * p)))
        xx = np.zeros(n)
        xx[p:p + n0] = x
        y = _fft_core(xx, lp, hp, lp_order, hp_order, peaks)
        return y[p:p + n0]
    return _fft_core(x, lp, hp, lp_order, hp_order, peaks)


def convolve(x, ir):
    n = len(x) + len(ir) - 1
    nfft = 1 << int(math.ceil(math.log2(n)))
    y = np.fft.irfft(np.fft.rfft(x, nfft) * np.fft.rfft(ir, nfft), nfft)
    return y[:n]


def fold_to_loop(y, n):
    """Fold everything past n samples back onto the start (perfect periodic loop)."""
    if len(y) <= n:
        out = np.zeros(n)
        out[:len(y)] = y
        return out
    out = y[:n].copy()
    for i in range(n, len(y), n):
        c = y[i:i + n]
        out[:len(c)] += c
    return out


def make_ir(rng, dur=2.4, decay=0.55, hf_decay=0.22, lp=5200.0, hp=140.0, split=900.0,
            predelay=0.02, early=True):
    """Synthetic reverb impulse response, unit energy, darker tail than head."""
    n = 1 << int(math.ceil(math.log2(max(4096, int(dur * SR)))))
    t = np.arange(n) / SR
    noise = rng.standard_normal(n)
    lo = fft_filter(noise, lp=split, lp_order=2, pad=False)
    hi = noise - lo
    ir = lo * np.exp(-t / decay) + hi * np.exp(-t / hf_decay)
    att = int(0.004 * SR)
    ir[:att] *= np.linspace(0.0, 1.0, att) ** 2
    if early:
        for k in range(6):
            pos = int((0.007 + 0.011 * k + rng.uniform(0.0, 0.008)) * SR)
            if pos < n:
                ir[pos] += rng.uniform(-1.0, 1.0) * 0.55 * math.exp(-pos / (0.05 * SR))
    ir = fft_filter(ir, lp=lp, hp=hp, lp_order=1, hp_order=2, pad=False)
    ir /= math.sqrt(float(np.sum(ir * ir)) + 1e-12)
    pre = int(predelay * SR)
    return np.concatenate([np.zeros(pre), ir])


# =============================================================================
#  Oscillators / synth voices
# =============================================================================

def saw_voice(f, t, K=16, rolloff=0.0, detune=0.0, phase=0.0, square=False,
              vib_rate=0.0, vib_cents=0.0, vib_delay=0.0, glide=None, fmax=7000.0):
    """Band-limited additive saw / square voice with optional vibrato and pitch scoop."""
    ff = f * 2.0 ** (detune / 1200.0)
    n = len(t)
    if vib_rate > 0.0 and vib_cents > 0.0:
        vt = np.clip(t - vib_delay, 0.0, None)
        vib = vib_cents * np.sin(TWO_PI * vib_rate * vt) * np.clip(vt / 0.18, 0.0, 1.0)
        inst = ff * 2.0 ** (vib / 1200.0)
    else:
        inst = np.full(n, ff)
    if glide is not None:
        off, tau = glide
        inst = inst * 2.0 ** (off * np.exp(-t / tau) / 12.0)
    ph = TWO_PI * np.cumsum(inst) / SR + phase
    kk = max(1, min(K, int(fmax / max(ff, 1.0))))
    if rolloff > 0.0:
        # harmonics below -70 dB of the fundamental are inaudible: skip them
        kk = max(2, min(kk, int(8.5 / rolloff) + 1))
    # additive harmonics via Chebyshev recurrence (multiplications only, fast)
    c2 = np.cos(ph)
    s1 = np.sin(ph)
    s_prev = np.zeros(n)
    s_cur = s1
    y = np.zeros(n)
    if square:
        for k in range(1, kk + 1, 2):
            if k == 1:
                sk = s1
            else:
                sk = 2.0 * c2 * s_cur - s_prev
                s_prev, s_cur = s_cur, sk
            sign = 1.0 if ((k - 1) // 2) % 2 == 0 else -1.0
            y += sign * (math.exp(-rolloff * (k - 1)) / k) * sk
            # advance the recurrence to k+1 so the next odd harmonic is reached
            sk1 = 2.0 * c2 * s_cur - s_prev
            s_prev, s_cur = s_cur, sk1
        return y * (4.0 / math.pi) * 0.55
    for k in range(1, kk + 1):
        if k == 1:
            sk = s1
        else:
            sk = 2.0 * c2 * s_cur - s_prev
            s_prev, s_cur = s_cur, sk
        y += (math.exp(-rolloff * (k - 1)) / k) * sk
    return y * (2.0 / math.pi)


VOWELS = {
    # name: [(center Hz, gain, bandwidth Hz), ...]
    "ah": [(760.0, 1.0, 110.0), (1150.0, 0.62, 120.0), (2700.0, 0.26, 170.0), (3600.0, 0.08, 220.0)],
    "oh": [(460.0, 1.0, 90.0), (800.0, 0.5, 100.0), (2830.0, 0.14, 150.0)],
    "oo": [(330.0, 1.0, 75.0), (690.0, 0.32, 85.0), (2530.0, 0.08, 150.0)],
    "eh": [(560.0, 1.0, 95.0), (1750.0, 0.48, 130.0), (2500.0, 0.2, 150.0)],
    "ee": [(300.0, 1.0, 70.0), (2250.0, 0.42, 130.0), (3000.0, 0.2, 160.0)],
}


def _formant_gain(fk, vowel):
    g = 0.05
    for fc, gain, bw in VOWELS[vowel]:
        g += gain * math.exp(-0.5 * ((fk - fc) / bw) ** 2)
    return g


def choir_voice(f, t, vowel="ah", detune=0.0, K=30, fmax=5400.0, vib_rate=5.1, vib_cents=11.0,
                phase=0.0, glide=None, breath=0.0):
    ff = f * 2.0 ** (detune / 1200.0)
    n = len(t)
    vt = np.clip(t - 0.15, 0.0, None)
    vib = vib_cents * np.sin(TWO_PI * vib_rate * vt + phase * 0.5) * np.clip(vt / 0.3, 0.0, 1.0)
    inst = ff * 2.0 ** (vib / 1200.0)
    if glide is not None:
        off, tau = glide
        inst = inst * 2.0 ** (off * np.exp(-t / tau) / 12.0)
    ph = TWO_PI * np.cumsum(inst) / SR + phase
    kk = max(1, min(K, int(fmax / max(ff, 1.0))))
    c2 = np.cos(ph)
    s1 = np.sin(ph)
    s_prev = np.zeros(n)
    s_cur = s1
    y = np.zeros(n)
    for k in range(1, kk + 1):
        if k == 1:
            sk = s1
        else:
            sk = 2.0 * c2 * s_cur - s_prev
            s_prev, s_cur = s_cur, sk
        a = _formant_gain(k * ff, vowel) / (k ** 0.75)
        y += a * sk
    return y * (1.0 + 0.04 * np.sin(TWO_PI * 0.31 * t + phase))


def _attack_fade(y, attack):
    na = max(1, min(len(y), int(attack * SR)))
    y[:na] *= 0.5 - 0.5 * np.cos(np.linspace(0.0, np.pi, na))
    return y


# =============================================================================
#  Pitched instruments  (signature: f(midi, dur_sec, rng, **kw) -> mono array)
# =============================================================================

def pad_note(midi, dur, rng, attack=0.55, release=1.0, bright=0.45, detune=7.0, voices=3,
             cutoff=1700.0, vib=0.0, lfo=0.12, K=14):
    f = mtof(midi)
    n = int((dur + release) * SR)
    if n < 8:
        return np.zeros(0)
    t = np.arange(n) / SR
    y = np.zeros(n)
    for v in range(voices):
        det = detune * (v - (voices - 1) / 2.0) / max(1.0, (voices - 1) / 2.0)
        y += saw_voice(f, t, K=K, rolloff=1.05 - bright, detune=det, phase=rng.uniform(0.0, TWO_PI),
                       vib_rate=4.6 if vib else 0.0, vib_cents=vib, fmax=5200.0)
    y /= voices
    if lfo > 0:
        y *= 1.0 + lfo * np.sin(TWO_PI * 0.21 * t + rng.uniform(0.0, TWO_PI))
    y *= env_adsr(n, attack, 0.7, 0.9, release)
    return norm_peak(y, 0.9)


def choir_note(midi, dur, rng, vowel="ah", attack=0.45, release=0.85, voices=3, detune=10.0,
               cutoff=4600.0, breath=0.06, vib_cents=11.5, K=24, gain=1.0):
    """Choir note: detuned polyBLEP saw ensemble with vibrato. The vowel/formant colour is
    applied to the whole choir bus (see Track.bus(fx=...)), which is how real formants work
    and keeps this fast. `vowel` is accepted so callers can key separate vowel buses."""
    f = mtof(midi)
    n = int((dur + release) * SR)
    if n < 8:
        return np.zeros(0)
    t = np.arange(n) / SR
    y = np.zeros(n)
    for v in range(voices):
        det = detune * (v - (voices - 1) / 2.0) / max(1.0, (voices - 1) / 2.0)
        vt = np.clip(t - 0.15, 0.0, None)
        vib = vib_cents * np.sin(TWO_PI * (4.6 + 0.33 * v) * vt + rng.uniform(0.0, TWO_PI)) * np.clip(vt / 0.3, 0.0, 1.0) \
            if vib_cents > 0 else 0.0
        inst = f * 2.0 ** ((det + vib) / 1200.0)
        dt = inst / SR
        ph = (rng.uniform(0.0, 1.0) + np.cumsum(dt)) % 1.0
        yv = 2.0 * ph - 1.0
        m = ph < dt
        tt = ph[m] / dt[m]
        yv[m] -= tt + tt - tt * tt - 1.0
        m = ph > 1.0 - dt
        tt = (ph[m] - 1.0) / dt[m]
        yv[m] -= tt * tt + tt + tt + 1.0
        y += yv
    y /= voices
    if breath > 0:
        nz = rng.standard_normal(n)
        # cheap broadband "air": first difference then two moving-average lowpasses
        nz = np.diff(nz, prepend=0.0)
        for _ in range(2):
            nz = 0.5 * (nz + np.roll(nz, 1))
        nz /= (np.std(nz) + 1e-9)
        y += breath * 0.6 * nz
    y *= 1.0 + 0.05 * np.sin(TWO_PI * 0.27 * t + rng.uniform(0.0, TWO_PI)) * np.clip(t / 1.5, 0.0, 1.0)
    y *= env_adsr(n, attack, 0.6, 0.9, release)
    return norm_peak(y, 0.9 * gain)


def pluck_note(midi, dur, rng, tail=0.55, decay=1.2, damp=1.3, bright=1.2, K=22, inharm=0.0002,
               click=0.12, detune=0.0, fmax=9000.0, attack=0.002, body=0.0):
    f = mtof(midi) * 2.0 ** (detune / 1200.0)
    n = int((dur + tail) * SR)
    if n < 8:
        return np.zeros(0)
    t = np.arange(n) / SR
    y = np.zeros(n)
    kk = max(1, min(K, int(fmax / max(f, 1.0))))
    for k in range(1, kk + 1):
        fk = k * f * math.sqrt(1.0 + inharm * k * k)
        a = 1.0 / (k ** bright)
        rate = 1.0 / decay + damp * k / decay
        y += a * np.exp(-t * rate) * np.sin(TWO_PI * fk * t + rng.uniform(0.0, 0.35))
    y = _attack_fade(y, attack)
    if body > 0:
        y += body * np.sin(TWO_PI * f * t) * np.exp(-t / (decay * 0.6))
    if click > 0:
        nc = min(n, int(0.012 * SR))
        c = rng.standard_normal(nc) * np.exp(-np.arange(nc) / (0.0025 * SR))
        c = fft_filter(c, hp=1500.0, lp=7000.0, lp_order=1, hp_order=1)
        y[:nc] += click * 0.7 * c
    no = min(n, max(8, int(0.03 * SR)))
    y[n - no:] *= np.linspace(1.0, 0.0, no) ** 1.5
    return norm_peak(y, 0.9)


def bell_note(midi, dur, rng, decay=1.6, bright=1.0, tail=0.4, strike=0.12, part_set="bell",
              detune=0.0, fmax=12500.0, attack=0.003, beat=0.0):
    sets = {
        "bell": [(0.5, 0.32, 1.5), (1.0, 1.0, 1.0), (1.19, 0.42, 0.8), (1.5, 0.26, 0.7),
                 (2.0, 0.5, 0.58), (2.52, 0.24, 0.46), (2.67, 0.18, 0.42), (3.0, 0.22, 0.36),
                 (4.1, 0.13, 0.27), (5.43, 0.09, 0.2), (6.8, 0.05, 0.16)],
        "crystal": [(1.0, 1.0, 1.0), (2.76, 0.42, 0.52), (5.4, 0.2, 0.32), (8.93, 0.08, 0.2)],
        "celesta": [(1.0, 1.0, 1.0), (2.0, 0.28, 0.55), (3.0, 0.14, 0.35), (4.07, 0.08, 0.24), (5.4, 0.04, 0.16)],
        "gong": [(1.0, 1.0, 1.0), (1.47, 0.6, 0.85), (2.09, 0.45, 0.7), (2.56, 0.36, 0.55),
                 (3.37, 0.28, 0.45), (4.13, 0.2, 0.35), (5.43, 0.14, 0.28), (6.79, 0.09, 0.2)],
        "toll": [(0.5, 0.55, 1.7), (1.0, 1.0, 1.0), (1.19, 0.5, 0.85), (1.53, 0.32, 0.7),
                 (2.0, 0.55, 0.6), (2.51, 0.28, 0.46), (2.64, 0.22, 0.42), (3.0, 0.26, 0.36),
                 (4.0, 0.16, 0.26), (5.33, 0.1, 0.2), (6.8, 0.06, 0.15)],
    }
    parts = sets.get(part_set, sets["bell"])
    f = mtof(midi) * 2.0 ** (detune / 1200.0)
    n = int((dur + tail) * SR)
    if n < 8:
        return np.zeros(0)
    t = np.arange(n) / SR
    y = np.zeros(n)
    for ratio, amp, dk in parts:
        fk = f * ratio
        if fk > fmax:
            continue
        a = amp * (bright ** math.log2(max(ratio, 0.25) + 1.0))
        e = np.exp(-t / (decay * dk))
        s = np.sin(TWO_PI * fk * t + rng.uniform(0.0, TWO_PI))
        if beat > 0:
            s = 0.6 * s + 0.4 * np.sin(TWO_PI * fk * (1.0 + beat) * t + rng.uniform(0.0, TWO_PI))
        y += a * e * s
    y = _attack_fade(y, attack)
    if strike > 0:
        nc = min(n, int(0.02 * SR))
        c = rng.standard_normal(nc) * np.exp(-np.arange(nc) / (0.003 * SR))
        c = fft_filter(c, hp=min(1800.0, f * 2.0), lp=7000.0, lp_order=1, hp_order=1)
        y[:nc] += strike * 0.6 * c
    no = min(n, max(8, int(0.05 * SR)))
    y[n - no:] *= np.linspace(1.0, 0.0, no) ** 1.5
    return norm_peak(y, 0.9)


def brass_note(midi, dur, rng, attack=0.03, release=0.14, bright=1.0, detune=5.0,
               vib_cents=0.0, sustain=0.85, scoop=True, K=24, lp=5200.0):
    f = mtof(midi)
    n = int((dur + release) * SR)
    if n < 8:
        return np.zeros(0)
    t = np.arange(n) / SR
    y = np.zeros(n)
    glide = (-0.55, 0.028) if scoop else None
    for det, ph in ((-detune, 0.0), (detune, 0.6)):
        kw = dict(vib_rate=5.1 if vib_cents else 0.0, vib_cents=vib_cents, vib_delay=0.2, glide=glide)
        dark = saw_voice(f, t, K=10, rolloff=1.25 / bright, detune=det, phase=ph, **kw)
        brt = saw_voice(f, t, K=K, rolloff=0.34 / bright, detune=det, phase=ph, **kw)
        be = np.clip(t / 0.05, 0.0, 1.0) * (0.6 + 0.4 * np.exp(-np.maximum(t - 0.055, 0.0) / 0.4))
        y += dark * (1.0 - 0.5 * be) + brt * (0.8 * be)
    y *= 0.5
    y = fft_filter(y, lp=min(lp, 2600.0 * bright + 900.0), lp_order=2)
    env = env_adsr(n, attack, 0.3, sustain, release)
    if dur > 0.5:
        env *= 1.0 + 0.07 * np.sin(np.pi * np.clip(t / dur, 0.0, 1.0))
    y *= env
    return norm_peak(y, 0.9)


def horn_note(midi, dur, rng, attack=0.08, release=0.22, bright=0.7, vib_cents=13.0, detune=4.0,
              breath=0.0, sustain=0.88):
    """Mellow cello / horn-like sustained lead."""
    f = mtof(midi)
    n = int((dur + release) * SR)
    if n < 8:
        return np.zeros(0)
    t = np.arange(n) / SR
    y = np.zeros(n)
    for det, ph in ((-detune, 0.0), (detune, 0.5), (0.0, 1.1)):
        y += saw_voice(f, t, K=16, rolloff=1.0 / bright - 0.15, detune=det, phase=ph,
                       vib_rate=4.9, vib_cents=vib_cents, vib_delay=0.16, fmax=4500.0)
    y /= 3.0
    if breath > 0:
        nz = rng.standard_normal(n)
        nz = np.diff(nz, prepend=0.0)
        for _ in range(3):
            nz = 0.5 * (nz + np.roll(nz, 1))
        nz /= (np.std(nz) + 1e-9)
        y += breath * 0.5 * nz
    y *= env_adsr(n, attack, 0.35, sustain, release)
    return norm_peak(y, 0.9)


def lead_note(midi, dur, rng, attack=0.025, release=0.12, bright=0.72, vib_cents=14.0,
              vib_rate=5.4, detune=5.0, drive=1.5, sustain=0.86, glide_from=None, K=26, lp=None):
    """Aggressive synth lead, slightly overdriven."""
    f = mtof(midi)
    n = int((dur + release) * SR)
    if n < 8:
        return np.zeros(0)
    t = np.arange(n) / SR
    y = np.zeros(n)
    glide = None
    if glide_from:
        glide = (12.0 * math.log2(glide_from / f), 0.035)
    for det, ph in ((-detune, 0.0), (detune, 0.55)):
        y += saw_voice(f, t, K=K, rolloff=0.95 / max(bright, 0.05) - 0.55, detune=det, phase=ph,
                       vib_rate=vib_rate, vib_cents=vib_cents, vib_delay=0.17, glide=glide, fmax=6500.0)
        y += 0.35 * saw_voice(f, t, K=K, square=True, rolloff=1.2 / max(bright, 0.05), detune=det,
                              phase=ph + 0.3, vib_rate=vib_rate, vib_cents=vib_cents, vib_delay=0.17,
                              glide=glide, fmax=4500.0)
    y *= 0.5
    y = fft_filter(y, lp=lp or (2200.0 + 3000.0 * bright), lp_order=2)
    y *= env_adsr(n, attack, 0.25, sustain, release)
    y = norm_peak(y, 1.0)
    if drive > 0:
        y = np.tanh(y * drive) / np.tanh(drive)
    return norm_peak(y, 0.9)


def flute_note(midi, dur, rng, attack=0.055, release=0.14, breath=0.3, vib_cents=15.0,
               vib_rate=5.2, over=0.24, glide_from=None, scoop=0.0):
    f = mtof(midi)
    n = int((dur + release) * SR)
    if n < 8:
        return np.zeros(0)
    t = np.arange(n) / SR
    vt = np.clip(t - 0.11, 0.0, None)
    vib = vib_cents * np.sin(TWO_PI * vib_rate * vt + rng.uniform(0.0, 1.0)) * np.clip(vt / 0.26, 0.0, 1.0)
    inst = f * 2.0 ** (vib / 1200.0)
    if glide_from:
        inst = inst * 2.0 ** ((12.0 * math.log2(glide_from / f)) * np.exp(-t / 0.04) / 12.0)
    if scoop:
        inst = inst * 2.0 ** (scoop * np.exp(-t / 0.05) / 12.0)
    ph = TWO_PI * np.cumsum(inst) / SR
    tone = np.sin(ph) + over * np.sin(2 * ph + 0.3) + 0.08 * np.sin(3 * ph + 0.9) + 0.035 * np.sin(4 * ph + 0.2)
    nz = rng.standard_normal(n)
    nz = fft_filter(nz, hp=max(300.0, f * 0.9), lp=min(8000.0, f * 5.0 + 600.0), lp_order=1, hp_order=1)
    nz /= (np.std(nz) + 1e-9)
    chiff = np.exp(-t / 0.035)
    y = tone * (1.0 + 0.05 * np.sin(TWO_PI * 4.2 * t)) + breath * nz * (0.42 + 0.9 * chiff)
    y *= env_adsr(n, attack, 0.3, 0.9, release)
    return norm_peak(y, 0.9)


def organ_note(midi, dur, rng, attack=0.02, release=0.14, detune=3.0, click=0.06, drawbars=None,
               bright=1.0, attack_slow=False):
    f = mtof(midi)
    n = int((dur + release) * SR)
    if n < 8:
        return np.zeros(0)
    t = np.arange(n) / SR
    if drawbars is None:
        drawbars = [(0.5, 0.55), (1.0, 1.0), (1.5, 0.32), (2.0, 0.55), (2.5, 0.14), (3.0, 0.24),
                    (4.0, 0.26), (5.0, 0.1), (6.0, 0.09), (8.0, 0.08)]
    y = np.zeros(n)
    for det in (-detune, detune):
        ff = f * 2.0 ** (det / 1200.0)
        ph = TWO_PI * ff * t + rng.uniform(0.0, TWO_PI)
        ph *= 1.0 + 0.0008 * np.sin(TWO_PI * 0.38 * t + rng.uniform(0.0, TWO_PI))
        for ratio, amp in drawbars:
            if ff * ratio < 8500.0:
                y += amp * (bright ** max(0.0, ratio - 1.0)) * np.sin(ratio * ph + ratio * 0.35)
    y *= 0.5
    if click > 0 and not attack_slow:
        nc = min(n, int(0.012 * SR))
        c = rng.standard_normal(nc) * np.exp(-np.arange(nc) / (0.002 * SR))
        c = fft_filter(c, hp=1200.0, lp=6000.0, lp_order=1, hp_order=1)
        y[:nc] += click * 0.6 * c
    a = 0.38 if attack_slow else attack
    y *= env_adsr(n, a, 0.3, 0.96, release)
    y *= 1.0 + 0.04 * np.sin(TWO_PI * 0.27 * t + rng.uniform(0.0, TWO_PI))
    return norm_peak(y, 0.9)


def bass_note(midi, dur, rng, attack=0.006, release=0.05, bright=0.35, sub=0.6, drive=0.0,
              click=0.15, sustain=0.82, tail=0.0):
    f = mtof(midi)
    n = int((dur + release) * SR)
    if n < 8:
        return np.zeros(0)
    t = np.arange(n) / SR
    ph = TWO_PI * f * t
    saw = saw_voice(f, t, K=18, rolloff=1.05 - bright, fmax=3600.0)
    y = sub * np.sin(ph) + (1.0 - sub) * 0.9 * saw
    if click > 0:
        nc = min(n, int(0.008 * SR))
        c = rng.standard_normal(nc) * np.exp(-np.arange(nc) / (0.002 * SR))
        c = fft_filter(c, hp=600.0, lp=3500.0, lp_order=1, hp_order=1)
        y[:nc] += click * 0.5 * c
    y = fft_filter(y, lp=420.0 + 2100.0 * bright, lp_order=2)
    y *= env_adsr(n, attack, 0.2, sustain, release)
    y = norm_peak(y, 1.0)
    if drive > 0:
        y = np.tanh(y * (1.0 + drive)) / np.tanh(1.0 + drive)
    return norm_peak(y, 0.9)


def dist_bass_note(midi, dur, rng, attack=0.004, release=0.035, bright=0.65, drive=4.0,
                   sub=0.45, sustain=0.8, click=0.3):
    """Overdriven chugging bass: saw + square into tanh, sub sine blended after."""
    f = mtof(midi)
    n = int((dur + release) * SR)
    if n < 8:
        return np.zeros(0)
    t = np.arange(n) / SR
    saw = saw_voice(f, t, K=22, rolloff=0.55 / max(bright, 0.05), fmax=4200.0)
    sq = saw_voice(f, t, K=18, square=True, rolloff=0.75 / max(bright, 0.05), phase=0.4, fmax=3200.0)
    y = 0.7 * saw + 0.45 * sq + 0.35 * np.sin(TWO_PI * f * t)
    if click > 0:
        nc = min(n, int(0.01 * SR))
        c = rng.standard_normal(nc) * np.exp(-np.arange(nc) / (0.0025 * SR))
        c = fft_filter(c, hp=900.0, lp=4500.0, lp_order=1, hp_order=1)
        y[:nc] += click * 0.8 * c
    y = np.tanh(y * drive) / np.tanh(drive)
    y = fft_filter(y, lp=1400.0 + 1500.0 * bright, lp_order=2)
    y += sub * np.sin(TWO_PI * f * t)
    y *= env_adsr(n, attack, 0.15, sustain, release)
    return norm_peak(y, 0.9)


def sub_pulse(midi, dur, rng, decay=0.22, drop=1.6, drive=1.8, h2=0.45, h3=0.18):
    f = mtof(midi)
    n = int((dur + 0.12) * SR)
    if n < 8:
        return np.zeros(0)
    t = np.arange(n) / SR
    inst = f * (1.0 + (drop - 1.0) * np.exp(-t / 0.022))
    ph = TWO_PI * np.cumsum(inst) / SR
    y = (np.sin(ph) + h2 * np.sin(2 * ph + 0.3) + h3 * np.sin(3 * ph + 0.7)) * np.exp(-t / decay)
    y = np.tanh(y * drive) / np.tanh(drive)
    na = max(1, int(0.004 * SR))
    y[:na] *= np.linspace(0.0, 1.0, na)
    no = max(8, int(0.03 * SR))
    y[n - no:] *= np.linspace(1.0, 0.0, no)
    return norm_peak(y, 0.9)


# =============================================================================
#  Drums / percussion (signature: f(rng, **kw) -> mono array, peak ~1.0)
# =============================================================================

def dr_kick(rng, f_start=155.0, f_end=46.0, decay=0.16, click=0.5, drive=1.6, drop_tau=0.028,
            body=1.0, sub=0.35, dur=None):
    dur = dur or (decay * 5.0 + 0.06)
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = f_end + (f_start - f_end) * np.exp(-t / drop_tau)
    ph = TWO_PI * np.cumsum(f) / SR
    y = body * np.sin(ph) * np.exp(-t / decay) + sub * np.sin(2 * ph) * np.exp(-t / (decay * 0.5))
    if click > 0:
        nc = min(n, int(0.007 * SR))
        c = rng.standard_normal(nc) * np.exp(-np.arange(nc) / (0.0013 * SR))
        c = fft_filter(c, hp=1200.0, lp=4800.0, lp_order=1, hp_order=1)
        y[:nc] += click * 0.8 * c
    y = np.tanh(y * drive) / np.tanh(drive) * 0.85
    return fade_edges(norm_peak(y, 1.0), 0.001, 0.012)


def dr_snare(rng, tone=185.0, decay=0.11, noise_decay=0.09, tone_gain=0.6, noise_gain=0.8,
             hp=1200.0, lp=6500.0, snap=0.45, dur=None, drive=1.3):
    dur = dur or (max(decay, noise_decay) * 5.0 + 0.05)
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = tone * (1.0 + 0.5 * np.exp(-t / 0.012))
    ph = TWO_PI * np.cumsum(f) / SR
    y = tone_gain * np.sin(ph) * np.exp(-t / decay) + 0.35 * tone_gain * np.sin(1.7 * ph) * np.exp(-t / (decay * 0.6))
    nz = rng.standard_normal(n)
    nz = fft_filter(nz, hp=hp, lp=lp, lp_order=2, hp_order=2)
    nz /= (np.std(nz) + 1e-9)
    y += noise_gain * 0.52 * nz * np.exp(-t / noise_decay)
    if snap > 0:
        ns = min(n, int(0.012 * SR))
        s = rng.standard_normal(ns) * np.exp(-np.arange(ns) / (0.0016 * SR))
        s = fft_filter(s, hp=2000.0, lp=7500.0, lp_order=1, hp_order=1)
        y[:ns] += snap * 0.55 * s
    y = np.tanh(y * drive) / np.tanh(drive)
    return fade_edges(norm_peak(y, 1.0), 0.0008, 0.012)


def dr_hat(rng, decay=0.032, hp=6500.0, lp=10500.0, dur=None, metallic=0.35):
    dur = dur or (decay * 6.0 + 0.03)
    n = int(dur * SR)
    t = np.arange(n) / SR
    nz = rng.standard_normal(n)
    y = fft_filter(nz, hp=hp, lp=lp, lp_order=3, hp_order=3)
    if metallic > 0:
        for _ in range(3):
            f = rng.uniform(5000.0, 9000.0)
            y += metallic * 0.5 * np.sin(TWO_PI * f * t + rng.uniform(0.0, TWO_PI)) * np.exp(-t / (decay * 1.2))
    y *= np.exp(-t / decay)
    return fade_edges(norm_peak(y, 1.0), 0.0008, 0.008)


def dr_shaker(rng, decay=0.045, hp=4200.0, lp=8500.0, attack=0.006, dur=None):
    dur = dur or (decay * 5.0 + attack + 0.03)
    n = int(dur * SR)
    t = np.arange(n) / SR
    nz = fft_filter(rng.standard_normal(n), hp=hp, lp=lp, lp_order=2, hp_order=2)
    e = np.exp(-np.maximum(t - attack, 0.0) / decay)
    na = max(1, int(attack * SR))
    e[:na] *= 0.5 - 0.5 * np.cos(np.linspace(0.0, np.pi, na))
    return fade_edges(norm_peak(nz * e, 1.0), 0.001, 0.01)


def dr_crash(rng, decay=0.55, hp=2200.0, lp=9000.0, dur=None, metallic=0.4):
    dur = dur or (decay * 4.2 + 0.08)
    n = int(dur * SR)
    t = np.arange(n) / SR
    nz = rng.standard_normal(n)
    y = fft_filter(nz, hp=hp, lp=lp, lp_order=2, hp_order=3)
    if metallic > 0:
        for _ in range(8):
            f = rng.uniform(hp, lp)
            y += metallic * 0.4 * np.sin(TWO_PI * f * t + rng.uniform(0.0, TWO_PI)) * np.exp(-t / (decay * rng.uniform(0.4, 0.9)))
    e = (1.0 - np.exp(-t / 0.006)) * np.exp(-t / decay)
    return fade_edges(norm_peak(y * e, 1.0), 0.002, 0.05)


def dr_taiko(rng, f=72.0, decay=0.32, drop=0.6, stick=0.35, drive=1.5, dur=None, noise=0.35, lp=900.0):
    dur = dur or (decay * 4.5 + 0.06)
    n = int(dur * SR)
    t = np.arange(n) / SR
    inst = f * (1.0 + drop * np.exp(-t / 0.03))
    ph = TWO_PI * np.cumsum(inst) / SR
    y = np.sin(ph) * np.exp(-t / decay)
    y += 0.42 * np.sin(1.59 * ph + 0.4) * np.exp(-t / (decay * 0.36))
    y += 0.2 * np.sin(2.3 * ph + 0.2) * np.exp(-t / (decay * 0.22))
    if noise > 0:
        nz = fft_filter(rng.standard_normal(n), hp=120.0, lp=lp, lp_order=2, hp_order=1)
        nz /= (np.std(nz) + 1e-9)
        y += noise * nz * np.exp(-t / (decay * 0.2))
    if stick > 0:
        ns = min(n, int(0.014 * SR))
        s = rng.standard_normal(ns) * np.exp(-np.arange(ns) / (0.0022 * SR))
        s = fft_filter(s, hp=800.0, lp=3600.0, lp_order=1, hp_order=1)
        y[:ns] += stick * 0.55 * s
    y = np.tanh(y * drive) / np.tanh(drive)
    return fade_edges(norm_peak(y, 1.0), 0.001, 0.02)


def dr_tom(rng, f=120.0, decay=0.2, drive=1.3, dur=None):
    return dr_taiko(rng, f=f, decay=decay, drop=0.55, stick=0.2, drive=drive, dur=dur, noise=0.25, lp=1100.0)


def dr_djembe_bass(rng, f=105.0, decay=0.16):
    return dr_taiko(rng, f=f, decay=decay, drop=0.7, stick=0.1, drive=1.3, noise=0.25, lp=1200.0)


def dr_djembe_tone(rng, f=230.0, decay=0.085):
    n = int((decay * 5.0 + 0.04) * SR)
    t = np.arange(n) / SR
    inst = f * (1.0 + 0.25 * np.exp(-t / 0.015))
    ph = TWO_PI * np.cumsum(inst) / SR
    y = np.sin(ph) * np.exp(-t / decay) + 0.35 * np.sin(1.52 * ph + 0.3) * np.exp(-t / (decay * 0.4))
    ns = min(n, int(0.012 * SR))
    s = rng.standard_normal(ns) * np.exp(-np.arange(ns) / (0.0025 * SR))
    s = fft_filter(s, hp=900.0, lp=3800.0, lp_order=1, hp_order=1)
    y[:ns] += 0.4 * s
    return fade_edges(norm_peak(y, 1.0), 0.0008, 0.012)


def dr_djembe_slap(rng, decay=0.05):
    n = int((decay * 5.0 + 0.04) * SR)
    t = np.arange(n) / SR
    nz = fft_filter(rng.standard_normal(n), hp=1600.0, lp=6000.0, lp_order=2, hp_order=2)
    nz /= (np.std(nz) + 1e-9)
    y = 0.55 * nz * np.exp(-t / decay) + 0.4 * np.sin(TWO_PI * 310.0 * t) * np.exp(-t / 0.03)
    ns = min(n, int(0.006 * SR))
    y[:ns] += 0.5 * rng.standard_normal(ns) * np.exp(-np.arange(ns) / (0.0012 * SR))
    return fade_edges(norm_peak(y, 1.0), 0.0006, 0.01)


def dr_clank(rng, base=620.0, decay=0.25, bright=1.0, drive=1.2, noise=0.4, dur=None, bend=0.0):
    ratios = [1.0, 1.47, 2.09, 2.56, 3.37, 4.13, 5.43, 6.79, 8.21, 9.6]
    dur = dur or (decay * 4.0 + 0.06)
    n = int(dur * SR)
    t = np.arange(n) / SR
    y = np.zeros(n)
    for k, r in enumerate(ratios):
        fk = base * r * (1.0 + bend * np.exp(-t / 0.03))
        if fk[0] > 10000.0:
            continue
        a = (1.0 / (k + 1) ** (1.0 / max(bright, 0.3))) * (1.0 if k < 5 else 0.7)
        ph = TWO_PI * np.cumsum(fk) / SR + rng.uniform(0.0, TWO_PI)
        y += a * np.sin(ph) * np.exp(-t * (1.0 / decay + 0.35 * k))
    if noise > 0:
        nc = min(n, int(0.03 * SR))
        s = rng.standard_normal(nc) * np.exp(-np.arange(nc) / (0.004 * SR))
        s = fft_filter(s, hp=1800.0, lp=6500.0, lp_order=1, hp_order=1)
        y[:nc] += noise * 0.8 * s
    y = np.tanh(y * drive) / np.tanh(drive)
    return fade_edges(norm_peak(y, 1.0), 0.0008, 0.02)


def dr_rim(rng, f=1750.0, decay=0.018):
    n = int(0.09 * SR)
    t = np.arange(n) / SR
    y = np.sin(TWO_PI * f * t) * np.exp(-t / decay) + 0.5 * np.sin(TWO_PI * f * 1.62 * t) * np.exp(-t / (decay * 0.6))
    ns = min(n, int(0.012 * SR))
    y[:ns] += 0.8 * fft_filter(rng.standard_normal(ns), hp=1500.0, lp=6000.0, lp_order=1, hp_order=1) * np.exp(-np.arange(ns) / (0.002 * SR))
    return fade_edges(norm_peak(y, 1.0), 0.0005, 0.01)


def dr_clap(rng, decay=0.11):
    n = int((decay * 5.0 + 0.08) * SR)
    t = np.arange(n) / SR
    nz = fft_filter(rng.standard_normal(n), hp=900.0, lp=3800.0, lp_order=2, hp_order=2)
    nz /= (np.std(nz) + 1e-9)
    e = np.zeros(n)
    for off in (0.0, 0.011, 0.023, 0.036):
        s = int(off * SR)
        e[s:] += np.exp(-(t[:n - s]) / (decay if off > 0.03 else 0.008))
    return fade_edges(norm_peak(nz * e, 1.0), 0.0008, 0.015)


# =============================================================================
#  Track builder / mixer
# =============================================================================


def _freeze(v):
    """Recursively convert lists/dicts to hashable tuples (for sample cache keys)."""
    if isinstance(v, dict):
        return tuple(sorted((k, _freeze(val)) for k, val in v.items()))
    if isinstance(v, (list, tuple)):
        return tuple(_freeze(x) for x in v)
    return v


def master_eq(y, low=None, high=None):
    """Zero-phase circular master shelves (applied to the loop buffer).
    low=(gain_db, fc, width) shapes everything below fc; high=(gain_db, fc, width) above fc."""
    n = len(y)
    Y = np.fft.rfft(y)
    f = np.fft.rfftfreq(n, 1.0 / SR)
    fs = np.maximum(f, 1.0)
    H = np.ones(len(f))
    if low:
        g, fc, w = low
        H *= 10.0 ** ((g * 0.5 * (1.0 - np.tanh(np.log2(fs / fc) / w))) / 20.0)
    if high:
        g, fc, w = high
        H *= 10.0 ** ((g * 0.5 * (1.0 + np.tanh(np.log2(fs / fc) / w))) / 20.0)
    if low:
        H[0] = 0.0
    return np.fft.irfft(Y * H, n)


class Track:
    def __init__(self, name, bpm, bars, bpb=4, ir=None, delay=None, loop=True):
        self.name = name
        self.bpm = float(bpm)
        self.bars = bars
        self.bpb = bpb
        self.beat = 60.0 / self.bpm
        self.bar = self.beat * bpb
        self.dur = self.bars * self.bar
        self.N = int(round(self.dur * SR))
        self.rng = rng_for("music", name)
        self.buses = {}
        self.gains = {}
        self.revs = {}
        self.dlys = {}
        self.fx = {}
        self.sample_cache = {}
        self.ir = ir or dict(dur=2.4, decay=0.55, hf_decay=0.22, lp=5200.0, hp=140.0, predelay=0.02)
        self.delay = delay  # None or dict(beats, fb, mix, lp)
        self.loop = loop

    def bus(self, name, gain=1.0, rev=0.0, dly=0.0, fx=None):
        """fx: optional circular filter spec, e.g. dict(lp=1500, peaks=[(760, 9, 0.4)])"""
        if name not in self.buses:
            self.buses[name] = np.zeros(self.N, dtype=np.float32)
        self.gains[name] = gain
        self.revs[name] = rev
        self.dlys[name] = dly
        if fx is not None:
            self.fx[name] = fx
        return self.buses[name]

    def get_sample(self, key, fn):
        c = self.sample_cache
        if key not in c:
            c[key] = fn()
        return c[key]

    def add(self, bus, sig, start_sec, gain=1.0):
        buf = self.buses[bus]
        s = int(round(start_sec * SR))
        n = len(sig)
        if n == 0 or gain == 0.0:
            return
        if self.loop:
            s %= self.N
            if s + n <= self.N:
                buf[s:s + n] += sig * gain
            else:
                first = self.N - s
                buf[s:] += sig[:first] * gain
                rest = sig[first:]
                while len(rest) > 0:
                    m = min(len(rest), self.N)
                    buf[:m] += rest[:m] * gain
                    rest = rest[m:]
        else:
            if s >= self.N:
                return
            m = min(n, self.N - s)
            buf[s:s + m] += sig[:m] * gain

    def at(self, bus, sig, beat, gain=1.0):
        self.add(bus, sig, beat * self.beat, gain)

    # --- convenience wrappers -------------------------------------------------
    def note(self, bus, synth, beat, dur_beats, midi, vel=1.0, cache=True, **kw):
        if cache:
            key = (synth.__name__, round(float(midi), 2), round(dur_beats * self.beat, 4),
                   tuple(sorted((k, _freeze(v)) for k, v in kw.items())))
            sig = self.sample_cache.get(key)
            if sig is None:
                sig = synth(midi, dur_beats * self.beat, self.rng, **kw)
                self.sample_cache[key] = sig
        else:
            sig = synth(midi, dur_beats * self.beat, self.rng, **kw)
        self.at(bus, sig, beat, vel)
        return sig

    def chord(self, bus, synth, beat, dur_beats, midis, vel=1.0, **kw):
        for m in midis:
            self.note(bus, synth, beat, dur_beats, m, vel, **kw)

    def play(self, bus, gen, pattern, bar0, nbars, gain=1.0, human=0.002, bpb=None, swing=0.0):
        """pattern: iterable of (step_beats, velocity). gen(vel, rng) -> signal."""
        bpb = bpb or self.bpb
        for bar in range(bar0, bar0 + nbars):
            base = bar * bpb
            for s, v in pattern:
                if v <= 0:
                    continue
                sig = gen(v, self.rng)
                jit = self.rng.uniform(-human, human) if human else 0.0
                step = s
                if swing and abs((s % 1.0) - 0.5) < 1e-6:
                    step = s + swing
                self.add(bus, sig, (base + step) * self.beat + jit, gain * v)

    def dplay(self, bus, gen, pattern, bar0, nbars, gain=1.0, human=0.002, bpb=None,
              swing=0.0, cache=False, **kw):
        bpb = bpb or self.bpb
        key = ("d", gen.__name__, tuple(sorted((k, _freeze(v)) for k, v in kw.items())))
        for bar in range(bar0, bar0 + nbars):
            base = bar * bpb
            for s, v in pattern:
                if v <= 0:
                    continue
                if cache:
                    sig = self.get_sample(key, lambda: gen(self.rng, **kw))
                else:
                    sig = gen(self.rng, **kw)
                step = s + (swing if abs((s % 1.0) - 0.5) < 1e-6 else 0.0)
                jit = self.rng.uniform(-human, human) if human else 0.0
                self.add(bus, sig, (base + step) * self.beat + jit, gain * v)

    def finalize(self, peak_db=-1.5, drive=1.0, wet=1.0, verbose=True, eq=None):
        N = self.N
        dry = np.zeros(N)
        send = np.zeros(N)
        dsend = np.zeros(N)
        stats = {}
        for name, buf in self.buses.items():
            g = self.gains[name]
            r = self.revs[name]
            b = buf.astype(np.float64, copy=False)
            if name in self.fx:
                b = fft_filter(b, pad=False, **self.fx[name])
            dry += b * g
            send += b * g * r
            dsend += b * g * self.dlys.get(name, 0.0)
            stats[name] = lin_to_db(float(np.sqrt(np.mean((b * g) ** 2))))
        ir = make_ir(self.rng, **self.ir)
        wet_sig = fold_to_loop(convolve(send, ir), N)
        y = dry + wet_sig * wet
        if self.delay:
            d = self.delay
            dsmp = d["beats"] * self.beat * SR
            cur = dsend.copy()
            acc = np.zeros(N)
            gk = 1.0
            dint = int(round(dsmp))
            for _ in range(d.get("reps", 5)):
                cur = np.roll(cur, dint)
                # cheap 3-tap smoothing on every repeat: echoes get progressively darker
                cur = 0.25 * cur + 0.5 * np.roll(cur, 1) + 0.25 * np.roll(cur, 2)
                acc += cur * gk
                gk *= d.get("fb", 0.4)
            y += acc * d.get("mix", 0.4)
        if eq:
            y = master_eq(y, **eq)
        if drive and drive > 0:
            y = y / (np.max(np.abs(y)) + 1e-12)
            y = np.tanh(y * drive) / np.tanh(drive)
        y = y - np.mean(y)
        y = norm_peak(y, db_to_lin(peak_db))
        if verbose:
            rms = lin_to_db(float(np.sqrt(np.mean(y ** 2))))
            # band energy distribution
            Y = np.abs(np.fft.rfft(y[:min(N, 1 << 20)])) ** 2
            f = np.fft.rfftfreq(min(N, 1 << 20), 1.0 / SR)
            tot = float(np.sum(Y)) + 1e-12
            bands = [(0, 120), (120, 500), (500, 2000), (2000, 6000), (6000, 12000), (12000, 22050)]
            be = [10 * math.log10(float(np.sum(Y[(f >= a) & (f < b)])) / tot + 1e-12) for a, b in bands]
            print(f"[{self.name:15s}] {self.dur:6.2f}s  rms={rms:6.1f} dB  peak={peak_db:.1f}  bands(dB) "
                  + " ".join(f"{v:5.1f}" for v in be))
            print("    buses: " + "  ".join(f"{k}={v:.1f}" for k, v in stats.items()))
        return y


# =============================================================================
#  MUSIC COMPOSITIONS
# =============================================================================

# -----------------------------------------------------------------------------
#  Pattern helpers
# -----------------------------------------------------------------------------
_VEL = {"x": 1.0, "X": 1.25, "o": 0.68, "g": 0.38, "-": 0.52}

CHOIR_FX = {
    "ah": dict(hp=110.0, lp=3600.0, lp_order=2, peaks=[(760.0, 10.0, 0.42), (1150.0, 7.0, 0.38), (2700.0, 4.0, 0.42)]),
    "oh": dict(hp=110.0, lp=3200.0, lp_order=2, peaks=[(460.0, 10.0, 0.42), (800.0, 7.0, 0.38), (2830.0, 2.0, 0.45)]),
    "oo": dict(hp=110.0, lp=2500.0, lp_order=2, peaks=[(330.0, 9.0, 0.42), (690.0, 5.0, 0.38)]),
    "ee": dict(hp=110.0, lp=3400.0, lp_order=2, peaks=[(300.0, 9.0, 0.42), (2250.0, 6.0, 0.38), (3000.0, 4.0, 0.40)]),
}


def pad_chord(midis, dur, rng, attack=0.6, release=1.0, bright=0.3, voices=2, detune=8.0, lfo=0.1, vib=0.0):
    """Warm synth-string pad chord: detuned saw ensemble + slow attack/release (bus fx shapes the tone)."""
    n = int((dur + release) * SR)
    if n < 8:
        return np.zeros(0)
    t = np.arange(n) / SR
    y = np.zeros(n)
    for m in midis:
        f = mtof(m)
        for v in range(voices):
            det = detune * (v - (voices - 1) / 2.0)
            y += saw_voice(f, t, K=8, rolloff=1.05 - bright, detune=det, phase=rng.uniform(0.0, TWO_PI),
                           vib_rate=4.6 if vib else 0.0, vib_cents=vib, fmax=4200.0)
    y /= (len(midis) * voices)
    if lfo:
        y *= 1.0 + lfo * np.sin(TWO_PI * 0.19 * t + rng.uniform(0.0, TWO_PI))
    y *= env_adsr(n, attack, 0.7, 0.9, release)
    return norm_peak(y, 0.9)


def drone_sig(N, dur, midi, rng, bright=0.2, sub=0.8, K=6, lfo_cycles=(2, 3)):
    """Loop-safe sustained drone: every partial is quantized to a whole number of cycles over the loop."""
    t = np.arange(N) / SR
    f = mtof(midi)
    fq = max(1.0, round(f * dur)) / dur
    y = np.zeros(N)
    expo = 1.0 + 0.6 / max(bright, 0.05)
    for k in range(1, K + 1):
        fk = k * fq
        if fk > 4200.0:
            break
        y += (1.0 / k ** expo) * np.sin(TWO_PI * fk * t + rng.uniform(0.0, TWO_PI))
    y /= (np.max(np.abs(y)) + 1e-9)
    if sub > 0:
        fs = max(1.0, round(0.5 * f * dur)) / dur
        y += sub * np.sin(TWO_PI * fs * t + rng.uniform(0.0, TWO_PI))
    l1, l2 = (lfo_cycles if isinstance(lfo_cycles, (tuple, list)) else (int(lfo_cycles), int(lfo_cycles) + 1))
    y *= 0.74 + 0.26 * np.sin(TWO_PI * (l1 / dur) * t + rng.uniform(0.0, TWO_PI)) * np.sin(TWO_PI * (l2 / dur) * t + rng.uniform(0.0, TWO_PI))
    return y * 0.5


def P(s, div=4):
    """Drum/rhythm pattern string -> [(beat, velocity)]. div = steps per beat."""
    s = s.replace("|", "").replace(" ", "")
    out = []
    for i, c in enumerate(s):
        v = _VEL.get(c, 0.0)
        if v > 0:
            out.append((i / div, v))
    return out


def run_arp(T, bus, synth, notes, start_beat, step, count, vel=0.85, dur=0.45, accent_every=4, **kw):
    for i in range(count):
        m = notes[i % len(notes)]
        v = vel * (1.0 if i % accent_every == 0 else 0.8)
        T.note(bus, synth, start_beat + i * step, dur, m, v, **kw)


# =============================================================================
#  1. MENU - "Ashen Vigil" (D minor, 66 BPM, 16 bars)
# =============================================================================
def music_menu():
    T = Track("menu", 66, 16,
              ir=dict(dur=3.6, decay=0.95, hf_decay=0.38, lp=4600.0, hp=110.0, predelay=0.03),
              delay=dict(beats=1.5, fb=0.42, mix=0.38, lp=2500.0, reps=5))
    T.bus("drone", 0.36, rev=0.08, fx=dict(lp=700.0, lp_order=2))
    T.bus("choir_oh", 0.22, rev=0.55, fx=CHOIR_FX["oh"])
    T.bus("choir_ah", 0.22, rev=0.55, fx=CHOIR_FX["ah"])
    T.bus("bell", 0.95, rev=0.45, dly=0.22)
    T.bus("lead", 0.46, rev=0.38, dly=0.30)
    T.bus("perc", 0.74, rev=0.30)
    T.bus("low", 0.42, rev=0.08, fx=dict(lp=800.0, lp_order=2))
    rng = T.rng

    # Low drone: D1 + D2 + A2, slow swells, re-struck every 2 bars
    for bar in range(0, 16, 2):
        b = bar * 4
        T.note("drone", pad_note, b, 8.0, n2m("D2"), 0.85, attack=1.3, release=1.6, bright=0.24,
               cutoff=520.0, detune=9.0, voices=3, lfo=0.16)
        T.note("drone", pad_note, b, 8.0, n2m("D1"), 0.95, attack=1.6, release=1.6, bright=0.18,
               cutoff=300.0, detune=4.0, voices=2, lfo=0.10)
        T.note("drone", pad_note, b, 8.0, n2m("A2"), 0.36, attack=2.2, release=1.8, bright=0.20,
               cutoff=480.0, detune=10.0, voices=2, lfo=0.2)
        T.note("low", pad_note, b, 8.0, n2m("D3"), 0.5, attack=2.0, release=1.8, bright=0.2,
               cutoff=700.0, detune=12.0, voices=3, lfo=0.3)

    # Distant choir pad: Dm - Bb - Gm - A | Dm - F - C - A (2 bars each)
    prog = [ch("D3", "A3", "D4", "F4"), ch("Bb2", "F3", "Bb3", "D4"),
            ch("G2", "D3", "G3", "Bb3"), ch("A2", "E3", "A3", "C#4"),
            ch("D3", "A3", "D4", "F4"), ch("F2", "C3", "F3", "A3"),
            ch("C3", "G3", "C4", "E4"), ch("A2", "E3", "A3", "C#4")]
    for i, chord in enumerate(prog):
        b = i * 8
        vowel = "oh" if i % 2 == 0 else "ah"
        for j, m in enumerate(chord):
            T.note("choir_" + vowel, choir_note, b, 7.3, m, 0.86, vowel=vowel, attack=1.4, release=1.4,
                   voices=3, detune=9.0, breath=0.10)

    # Sparse mournful bells (D5 / A5 / F5 / E5) with long decays
    bell_notes = [(0, "D5"), (6, "A5"), (12, "F5"), (20, "D5"), (26, "E5"), (32, "D5"),
                  (38, "A5"), (44, "Bb5"), (52, "A5"), (60, "D5")]
    for b, nm in bell_notes:
        T.note("bell", bell_note, b, 1.0, n2m(nm), 0.8, decay=2.8, bright=0.78, part_set="bell",
               tail=1.6, strike=0.07)

    # Mournful horn lead (bars 2-14)
    mel = [(8, 3.0, "D4"), (11, 1.0, "F4"), (12, 3.0, "E4"), (15, 1.0, "D4"),
           (16, 4.0, "A3"), (20, 2.0, "Bb3"), (22, 2.0, "C4"),
           (24, 3.0, "D4"), (27, 1.0, "F4"), (28, 2.0, "G4"), (30, 2.0, "A4"),
           (32, 4.0, "F4"), (36, 2.0, "E4"), (38, 2.0, "D4"),
           (40, 3.0, "C4"), (43, 1.0, "E4"), (44, 4.0, "A3"),
           (48, 2.0, "D4"), (50, 2.0, "F4"), (52, 3.0, "E4"), (55, 1.0, "C#4"), (56, 6.5, "D4")]
    for b, d, nm in mel:
        T.note("lead", horn_note, b, d * 0.97, n2m(nm), 0.86, attack=0.15, release=0.4, bright=0.5,
               vib_cents=16.0, breath=0.06)
        if d >= 3.0:  # octave shimmer on long notes
            T.note("bell", bell_note, b, 1.0, n2m(nm) + 12, 0.22, decay=1.6, bright=0.7,
                   part_set="celesta", tail=1.0, strike=0.03)

    # Sparse low drums
    for bar in range(2, 16):
        b = bar * 4
        if bar % 2 == 0:
            T.at("perc", dr_taiko(rng, f=58.0, decay=0.55, drive=1.2, noise=0.25, stick=0.12), b, 0.8)
        if bar % 4 == 1:
            T.at("perc", dr_taiko(rng, f=68.0, decay=0.36, drive=1.1, noise=0.2, stick=0.08), b + 2.5, 0.46)
        if bar in (7, 15):
            for k, (s, v) in enumerate([(3.0, 0.42), (3.5, 0.52), (3.75, 0.6)]):
                T.at("perc", dr_taiko(rng, f=64.0 + k * 7, decay=0.26, drive=1.1, noise=0.2, stick=0.1),
                     b + s, v)
    return T.finalize(peak_db=-2.0, drive=1.05,
                      eq=dict(low=(-2.0, 90.0, 0.8), high=(9.0, 1100.0, 0.9)))


# =============================================================================
#  2. SANCTUARY - "Hearth of the Unburned" (F major, 70 BPM, 16 bars)
# =============================================================================
def music_sanctuary():
    T = Track("sanctuary", 70, 16,
              ir=dict(dur=2.6, decay=0.7, hf_decay=0.3, lp=5200.0, hp=160.0, predelay=0.02),
              delay=dict(beats=0.75, fb=0.35, mix=0.22, lp=2800.0, reps=4))
    T.bus("pad", 0.3, rev=0.35, fx=dict(hp=140.0, lp=1400.0, lp_order=2))
    T.bus("harp", 0.54, rev=0.30, dly=0.10)
    T.bus("bass", 0.4, rev=0.05)
    T.bus("perc", 0.74, rev=0.22)
    T.bus("lead", 0.3, rev=0.36, dly=0.20)
    T.bus("bell", 0.85, rev=0.40, dly=0.20)
    rng = T.rng

    # Chords: F | C/E | Dm | Bb | F/A | C | Dm | Bb | F | C/E | Dm7 | Bb | Gm7 | C | F | F
    chords = [
        ("F2", ["F3", "C4", "F4", "A4", "C5", "E5"], "F3", ["A3", "C4", "F4", "A4"]),
        ("E2", ["E3", "C4", "E4", "G4", "C5", "E5"], "E3", ["G3", "C4", "E4", "G4"]),
        ("D2", ["D3", "A3", "D4", "F4", "A4", "C5"], "D3", ["F3", "A3", "D4", "F4"]),
        ("Bb1", ["Bb2", "F3", "Bb3", "D4", "F4", "A4"], "Bb2", ["F3", "Bb3", "D4", "F4"]),
        ("A1", ["A2", "F3", "A3", "C4", "F4", "A4"], "A2", ["F3", "A3", "C4", "F4"]),
        ("C2", ["C3", "G3", "C4", "E4", "G4", "C5"], "C3", ["E3", "G3", "C4", "E4"]),
        ("D2", ["D3", "A3", "D4", "F4", "A4", "C5"], "D3", ["F3", "A3", "D4", "F4"]),
        ("Bb1", ["Bb2", "F3", "Bb3", "D4", "F4", "A4"], "Bb2", ["F3", "Bb3", "D4", "F4"]),
        ("F2", ["F3", "C4", "F4", "A4", "C5", "F5"], "F3", ["A3", "C4", "F4", "A4"]),
        ("E2", ["E3", "C4", "E4", "G4", "C5", "E5"], "E3", ["G3", "C4", "E4", "G4"]),
        ("D2", ["D3", "A3", "C4", "F4", "A4", "C5"], "D3", ["F3", "A3", "C4", "F4"]),
        ("Bb1", ["Bb2", "F3", "Bb3", "D4", "F4", "A4"], "Bb2", ["F3", "Bb3", "D4", "F4"]),
        ("G2", ["G3", "D4", "F4", "Bb4", "D5", "F5"], "G3", ["Bb3", "D4", "F4", "Bb4"]),
        ("C2", ["C3", "G3", "C4", "E4", "G4", "C5"], "C3", ["E3", "G3", "C4", "E4"]),
        ("F2", ["F3", "C4", "F4", "A4", "C5", "F5"], "F3", ["A3", "C4", "F4", "A4"]),
        ("F2", ["F3", "C4", "F4", "A4", "C5", "F5"], "F3", ["A3", "C4", "F4", "A4"]),
    ]
    arp_shape = [0, 2, 3, 4, 5, 4, 3, 2]  # 8th-note rolling harp figure
    for bar, (bass, arp_notes, pad_root, pad_notes) in enumerate(chords):
        b = bar * 4
        arp = [n2m(x) for x in arp_notes]
        # harp arpeggio (8ths) with gentle accents
        for i, idx in enumerate(arp_shape):
            if bar >= 1 and (bar % 8 == 7) and i >= 6:
                continue
            m = arp[idx] + (12 if (i == 4 and bar >= 8) else 0)
            T.note("harp", pluck_note, b + i * 0.5, 0.42, m, 0.82 if i % 4 == 0 else 0.66,
                   decay=1.05, damp=1.4, bright=1.35, tail=0.5, click=0.08, body=0.06)
        # bass: long root + fifth pickup
        T.note("bass", bass_note, b, 2.6, n2m(bass), 0.85, bright=0.22, sub=0.72, click=0.05,
               attack=0.02, release=0.25, sustain=0.7)
        T.note("bass", bass_note, b + 2.5, 1.3, n2m(bass), 0.6, bright=0.2, sub=0.72, click=0.04,
               attack=0.02, release=0.2, sustain=0.65)
        # warm pad
        for j, nm in enumerate(pad_notes):
            T.note("pad", pad_note, b, 3.85, n2m(nm), 0.72, attack=0.7, release=0.9, bright=0.26,
                   detune=8.0, voices=3, lfo=0.1)
        T.note("pad", pad_note, b, 3.85, n2m(pad_root), 0.55, attack=0.8, release=0.9, bright=0.22,
               detune=5.0, voices=2, lfo=0.1)

    # Gentle low percussion + soft shaker
    for bar in range(1, 16):
        b = bar * 4
        T.at("perc", dr_kick(rng, f_start=90.0, f_end=44.0, decay=0.2, click=0.12, drive=1.1), b, 0.55)
        if bar % 2 == 1:
            T.at("perc", dr_kick(rng, f_start=82.0, f_end=44.0, decay=0.18, click=0.08, drive=1.1), b + 2.5, 0.38)
        T.dplay("perc", dr_shaker, P("g.o.g.o.g.o.g.o.", 4), bar, 1, gain=0.22, decay=0.04, hp=4500.0, lp=9000.0)
        if bar % 2 == 0:
            T.at("perc", dr_rim(rng, f=1400.0, decay=0.016), b + 3.0, 0.2)
        if bar in (7, 15):
            for s, v, f in [(2.5, 0.35, 92.0), (3.0, 0.42, 84.0), (3.5, 0.5, 76.0)]:
                T.at("perc", dr_taiko(rng, f=f, decay=0.22, drive=1.1, noise=0.2, stick=0.08), b + s, v)

    # Slow hopeful melody (horn + celesta sparkle), bars 2-14
    mel = [(8, 2.0, "A4"), (10, 1.0, "C5"), (11, 1.0, "A4"), (12, 3.0, "F4"), (15, 1.0, "G4"),
           (16, 2.0, "A4"), (18, 2.0, "C5"), (20, 1.5, "D5"), (21.5, 0.5, "C5"), (22, 2.0, "A4"),
           (24, 2.0, "F4"), (26, 1.0, "G4"), (27, 1.0, "A4"), (28, 2.0, "C5"), (30, 2.0, "A4"),
           (32, 2.0, "C5"), (34, 1.0, "A4"), (35, 1.0, "G4"), (36, 2.0, "F4"), (38, 2.0, "G4"),
           (40, 2.0, "A4"), (42, 2.0, "C5"), (44, 2.0, "D5"), (46, 2.0, "F5"),
           (48, 3.0, "D5"), (51, 1.0, "C5"), (52, 2.0, "A4"), (54, 2.0, "Bb4"),
           (56, 2.0, "A4"), (58, 1.0, "G4"), (59, 1.0, "F4"), (60, 4.0, "G4"),
           (64, 2.0, "A4"), (66, 1.0, "C5"), (67, 1.0, "D5"), (68, 4.5, "C5")]
    for b, d, nm in mel:
        T.note("lead", horn_note, b, d * 0.95, n2m(nm), 0.78, attack=0.1, release=0.3, bright=0.42,
               vib_cents=12.0, detune=3.5)
    # Celesta / bell sparkles
    for b, nm, v in [(0, "F5", 0.5), (2, "C6", 0.35), (8, "A5", 0.4), (16, "D6", 0.35), (24, "F5", 0.4),
                     (28, "C6", 0.3), (32, "F5", 0.45), (40, "A5", 0.35), (48, "D6", 0.4), (52, "A5", 0.32),
                     (56, "G5", 0.4), (60, "E5", 0.38), (62, "G5", 0.3), (64, "F5", 0.45), (68, "C6", 0.35),
                     (70, "F6", 0.3)]:
        T.note("bell", bell_note, b, 1.0, n2m(nm), v, decay=1.5, bright=0.85, part_set="celesta",
               tail=1.2, strike=0.05)
    return T.finalize(peak_db=-2.0, drive=1.05,
                      eq=dict(low=(-2.0, 90.0, 0.8), high=(11.0, 1700.0, 0.7)))
def stack_chord(midis, dur, rng, synth=None, **kw):
    """Render one note per midi with `synth` and sum them (single normalized chord)."""
    synth = synth or brass_note
    ys = [synth(m, dur, rng, **kw) for m in midis]
    L = max(len(v) for v in ys)
    out = np.zeros(L)
    for v in ys:
        out[:len(v)] += v
    return norm_peak(out, 0.9)


def chord_c(tr, bus, fn, beat, dur_beats, midis, vel=1.0, **kw):
    """Play a chord at `beat`. fn may be a chord function (pad_chord/stack_chord, takes midi list)
    or a single-note instrument (choir_note, ...), in which case the notes are stacked here."""
    name = getattr(fn, "__name__", str(fn))
    key = (name, tuple(int(m) for m in midis), round(dur_beats * tr.beat, 4),
           tuple(sorted((k, _freeze(v)) for k, v in kw.items())))
    sig = tr.sample_cache.get(key)
    if sig is None:
        sec = dur_beats * tr.beat
        if name in ("pad_chord", "stack_chord"):
            sig = fn(midis, sec, tr.rng, **kw)
        else:
            ys = [fn(m, sec, tr.rng, **kw) for m in midis]
            L = max(len(v) for v in ys)
            sig = np.zeros(L)
            for v in ys:
                sig[:len(v)] += v
            sig = norm_peak(sig, 0.9)
        tr.sample_cache[key] = sig
    tr.at(bus, sig, beat, vel)


def play_spec(T, bus, synth, spec, start_beat=0.0, vel=1.0, transpose=0, **kw):
    """Play a whitespace separated 'Pitch:beats' melody string ('r:1' = rest)."""
    t = start_beat
    for tok in spec.split():
        p, d = tok.rsplit(":", 1)
        d = float(d)
        if p != "r":
            T.note(bus, synth, t, d, n2m(p) + transpose, vel, **kw)
        t += d
    return t


# =============================================================================
#  3. REGION 1 - "The Fallen Kingdom" (D minor, 108 BPM, 24 bars)
# =============================================================================
def music_region1():
    T = Track("region1", 108, 24,
              ir=dict(dur=2.2, decay=0.5, hf_decay=0.24, lp=5000.0, hp=160.0, predelay=0.018),
              delay=dict(beats=0.75, fb=0.28, mix=0.14, lp=3000.0, reps=4))
    T.bus("pad", 0.36, rev=0.30, fx=dict(hp=150.0, lp=1300.0, lp_order=2))
    T.bus("arp", 0.5, rev=0.24, dly=0.12)
    T.bus("bass", 0.52, rev=0.03)
    T.bus("drums", 0.72, rev=0.16)
    T.bus("lead", 0.68, rev=0.28, dly=0.18)
    T.bus("stab", 0.62, rev=0.28)
    rng = T.rng

    CH = {
        "Dm": (38, ch("D4", "A4", "D5", "F5", "A5", "D6"), ch("D3", "A3", "D4", "F4"), ch("D3", "A3", "D4")),
        "Bb": (34, ch("Bb3", "F4", "Bb4", "D5", "F5", "Bb5"), ch("Bb2", "F3", "Bb3", "D4"), ch("Bb2", "F3", "Bb3")),
        "C":  (36, ch("C4", "G4", "C5", "E5", "G5", "C6"), ch("C3", "G3", "C4", "E4"), ch("C3", "G3", "C4")),
        "F":  (41, ch("F3", "C4", "F4", "A4", "C5", "F5"), ch("F2", "C3", "F3", "A3"), ch("F2", "C3", "F3")),
        "Gm": (43, ch("G3", "D4", "G4", "Bb4", "D5", "G5"), ch("G2", "D3", "G3", "Bb3"), ch("G2", "D3", "G3")),
        "A":  (33, ch("A3", "E4", "A4", "C#5", "E5", "A5"), ch("A2", "E3", "A3", "C#4"), ch("A2", "E3", "A3")),
        "G":  (31, ch("G3", "D4", "G4", "B4", "D5", "G5"), ch("G2", "D3", "G3", "B3"), ch("G2", "D3", "G3")),
    }
    prog = (["Dm", "Dm", "Bb", "A"] +                                   # intro
            ["Dm", "Dm", "Bb", "C", "Dm", "F", "Gm", "A"] +             # A
            ["Bb", "F", "C", "G", "Bb", "F", "Gm", "A"] +               # B
            ["Dm", "Bb", "A", "A"])                                     # bridge

    # ---- pads ----
    for bar, name in enumerate(prog):
        chord_c(T, "pad", pad_chord, bar * 4, 4.0, CH[name][2], 0.9, attack=0.3, release=0.5,
                bright=0.28, voices=2, lfo=0.08)

    # ---- harpsichord-like plucked arps ----
    hk = dict(tail=0.28, decay=0.5, damp=2.5, bright=1.45, K=20, inharm=0.00004, click=0.2, fmax=8500.0)
    arp_pat = [0, 1, 2, 3, 4, 3, 2, 1, 0, 1, 2, 3, 4, 3, 5, 4]
    arp_acc = [1.0, 0.58, 0.78, 0.58, 0.86, 0.58, 0.78, 0.58, 1.0, 0.58, 0.78, 0.58, 0.86, 0.58, 0.8, 0.64]
    for bar, name in enumerate(prog):
        notes = CH[name][1]
        if bar < 4 or bar >= 20:
            run_arp(T, "arp", pluck_note, notes, bar * 4, 0.5, 8, vel=0.86, dur=0.4, accent_every=4, **hk)
        else:
            run_arp(T, "arp", pluck_note, notes, bar * 4, 0.25, 16, vel=0.84, dur=0.22, accent_every=4, **hk)

    # ---- bass: marching 8ths ----
    bk = dict(bright=0.4, drive=0.9, attack=0.005, release=0.05, sub=0.55, click=0.18)
    offs = [0, 0, 0, 0, 0, 0, 12, 0]
    bacc = [1.0, 0.68, 0.86, 0.68, 1.0, 0.7, 0.9, 0.76]
    for bar, name in enumerate(prog):
        root = CH[name][0]
        if bar < 4 or bar >= 20:
            T.note("bass", bass_note, bar * 4, 3.7, root, 0.92, **bk)
            T.note("bass", bass_note, bar * 4, 3.7, root + 12, 0.3, **bk)
        else:
            for i, off in enumerate(offs):
                T.note("bass", bass_note, bar * 4 + i * 0.5, 0.42, root + off, bacc[i], **bk)

    # ---- drums ----
    tk = dict(f=61.0, decay=0.3, drive=1.5, stick=0.3, noise=0.3)
    sn = dict(tone=195.0, decay=0.11, noise_decay=0.085, hp=1100.0, lp=6200.0)
    ht = dict(decay=0.03, hp=6500.0, lp=10500.0)
    cr = dict(decay=0.65, hp=2400.0, lp=8800.0)
    tom_h = dict(f=150.0, decay=0.16)
    tom_m = dict(f=112.0, decay=0.2)
    tom_l = dict(f=84.0, decay=0.24)
    p_taiko = P("X.....o.x...o.g.")
    p_snare = P("....x.......x...")
    p_ghost = P(".......g......g.")
    p_hat = P("x.o.x.o.x.o.x.o.")
    for bar in range(24):
        if bar < 4 or bar >= 20:
            T.dplay("drums", dr_taiko, p_taiko, bar, 1, gain=0.72, cache=True, **tk)
            T.dplay("drums", dr_hat, p_hat, bar, 1, gain=0.34, cache=True, **ht)
            if bar == 2:
                T.dplay("drums", dr_snare, p_snare, bar, 1, gain=0.4, cache=True, **sn)
        else:
            T.dplay("drums", dr_taiko, p_taiko, bar, 1, gain=0.86, cache=True, **tk)
            T.dplay("drums", dr_snare, p_snare, bar, 1, gain=0.78, cache=True, **sn)
            T.dplay("drums", dr_snare, p_ghost, bar, 1, gain=0.5, cache=True, **sn)
            T.dplay("drums", dr_hat, p_hat, bar, 1, gain=0.42, cache=True, **ht)
    for bar, g in [(0, 0.36), (4, 0.5), (12, 0.55), (20, 0.55)]:
        T.at("drums", T.get_sample(("cr",), lambda: dr_crash(rng, **cr)), bar * 4, g)
    # tom fills at section ends
    for bar, pat in [(3, [(2, 0.45, "h"), (2.5, 0.5, "m"), (3, 0.6, "m"), (3.5, 0.7, "l")]),
                     (11, [(3, 0.55, "h"), (3.25, 0.55, "h"), (3.5, 0.7, "m"), (3.75, 0.8, "l")]),
                     (19, [(2.5, 0.5, "h"), (2.75, 0.55, "h"), (3, 0.65, "m"), (3.25, 0.65, "m"), (3.5, 0.8, "l"), (3.75, 0.9, "l")]),
                     (23, [(2, 0.55, "h"), (2.5, 0.65, "h"), (2.75, 0.6, "m"), (3, 0.75, "m"), (3.25, 0.7, "l"), (3.5, 0.85, "l"), (3.75, 0.95, "l")])]:
        for s, v, k in pat:
            kw = {"h": tom_h, "m": tom_m, "l": tom_l}[k]
            T.at("drums", T.get_sample(("tom", k), lambda kw=kw: dr_tom(rng, **kw)), bar * 4 + s, v)

    # ---- brass stabs ----
    sk = dict(synth=brass_note, attack=0.012, release=0.07, bright=1.08, detune=4.0, sustain=0.7)
    for bar, name in enumerate(prog):
        if bar < 4 or bar >= 20 or bar == 20:
            continue
        chord = CH[name][3]
        chord_c(T, "stab", stack_chord, bar * 4, 0.32, chord, 0.78, **sk)
        chord_c(T, "stab", stack_chord, bar * 4 + 2.5, 0.26, chord, 0.66, **sk)
        if bar % 2 == 1:
            chord_c(T, "stab", stack_chord, bar * 4 + 1.5, 0.22, chord, 0.55, **sk)

    # ---- melody ----
    hk_lead = dict(attack=0.035, release=0.14, bright=0.72, vib_cents=9.0, detune=4.0, sustain=0.88)
    lk_lead = dict(attack=0.03, release=0.12, bright=0.8, vib_cents=9.0, drive=1.2)
    # A (bars 4-11)
    spec_a = ("D5:1 F5:.5 A5:.5 G5:1 F5:1  E5:.5 F5:.5 D5:2 A4:1  Bb4:1 D5:.5 F5:.5 E5:1 D5:1  "
              "E5:2 G5:1 E5:1  F5:1 A5:.5 D6:.5 C6:1 A5:1  Bb5:.5 A5:.5 G5:.5 F5:.5 E5:1 D5:1  "
              "G5:1 F5:.5 D5:.5 Bb4:1 D5:1  C#5:2 E5:1 A5:1")
    play_spec(T, "lead", horn_note, spec_a, 16, vel=0.92, **hk_lead)
    # B (bars 12-19): brass lead
    spec_b = ("D5:1 F5:1 Bb5:1.5 A5:.5  G5:1 E5:1 C5:1 E5:1  E5:1.5 D5:.5 C5:1 G4:1  B4:1 D5:1 G5:1.5 F5:.5  "
              "Bb4:1 D5:1 F5:1 Bb5:1  A5:1.5 G5:.5 F5:1 C5:1  G5:1 F5:.5 D5:.5 Bb4:1 G4:1  A4:1 C#5:1 E5:1 A5:1")
    play_spec(T, "lead", brass_note, spec_b, 48, vel=0.95, attack=0.035, release=0.14, bright=0.92,
              vib_cents=9.0, detune=4.0)
    # B counter melody (horn, octave below, softer) and A' (bars 20-23) horn answer
    play_spec(T, "lead", horn_note, spec_b, 48, vel=0.5, transpose=-12, **hk_lead)
    spec_c = "D5:1.5 F5:.5 A5:1 F5:1  Bb5:1 A5:.5 G5:.5 D5:2  E5:1 C#5:1 A4:1 C#5:1  E5:1 C#5:1 A4:2"
    play_spec(T, "lead", horn_note, spec_c, 80, vel=0.8, **hk_lead)
    return T.finalize(peak_db=-2.0, drive=1.25,
                      eq=dict(low=(-2.5, 100.0, 0.8), high=(4.0, 1600.0, 0.8)))


# =============================================================================
#  4. REGION 2 - "The Hollow Mines" (E phrygian, 100 BPM, 20 bars)
# =============================================================================
def music_region2():
    T = Track("region2", 100, 20,
              ir=dict(dur=4.2, decay=1.1, hf_decay=0.42, lp=4200.0, hp=110.0, predelay=0.035),
              delay=dict(beats=0.75, fb=0.5, mix=0.5, lp=2800.0, reps=6))
    T.bus("pad", 0.34, rev=0.35, fx=dict(hp=130.0, lp=900.0, lp_order=2))
    T.bus("drone", 0.36, rev=0.10, fx=dict(lp=420.0, lp_order=2))
    T.bus("sub", 0.50, rev=0.02)
    T.bus("bass", 0.34, rev=0.05)
    T.bus("drums", 0.80, rev=0.24)
    T.bus("clank", 0.56, rev=0.42, dly=0.65)
    T.bus("ping", 0.48, rev=0.5, dly=0.55)
    T.bus("lead", 0.58, rev=0.45, dly=0.25)
    T.bus("choir", 0.36, rev=0.55, fx=CHOIR_FX["oo"])
    rng = T.rng

    CH = {
        "Em": (28, 40, ch("E3", "B3", "E4", "G4"), ch("E3", "G3", "B3")),
        "F":  (29, 41, ch("F3", "C4", "F4", "A4"), ch("F3", "A3", "C4")),
        "C":  (36, 48, ch("C3", "G3", "C4", "E4"), ch("C3", "E3", "G3")),
        "D":  (38, 50, ch("D3", "A3", "D4", "F4"), ch("D3", "F3", "A3")),
        "Am": (33, 45, ch("A2", "E3", "A3", "C4"), ch("A2", "C3", "E3")),
    }
    prog = (["Em", "Em", "F", "Em", "Em", "C", "D", "Em"] +
            ["Am", "Am", "F", "Em", "C", "D", "Em", "Em"] +
            ["Em", "F", "D", "Em"])

    # ---- pads / drones ----
    for bar, name in enumerate(prog):
        chord_c(T, "pad", pad_chord, bar * 4, 4.0, CH[name][2], 0.9, attack=0.5, release=0.8,
                bright=0.22, voices=2, lfo=0.15)
        T.note("choir", choir_note, bar * 4 + 2, 1.6, CH[name][3][1] + 12, 0.55, vowel="oo",
               attack=0.4, release=0.6, voices=2, detune=8.0, breath=0.14)
    T.add("drone", drone_sig(T.N, T.dur, 28, rng, bright=0.2, sub=0.85, K=6, lfo_cycles=(2, 3)), 0.0, 0.9)
    T.add("drone", drone_sig(T.N, T.dur, 35, rng, bright=0.16, sub=0.0, K=4, lfo_cycles=(3, 5)), 0.0, 0.4)

    # ---- sub-bass pulses + saw bass ----
    sub_offs = [(0.0, 1.0), (0.75, 0.5), (1.5, 0.82), (2.5, 0.95), (3.25, 0.55)]
    for bar, name in enumerate(prog):
        root = CH[name][0]
        for i, (s, v) in enumerate(sub_offs):
            if bar < 4 and i in (1, 4):
                continue
            T.note("sub", sub_pulse, bar * 4 + s, 0.45, root, v, decay=0.26, drop=1.6, drive=2.0)
        # low saw bass answers
        T.note("bass", bass_note, bar * 4, 1.6, CH[name][1], 0.75, bright=0.28, sub=0.35, drive=1.2,
               attack=0.02, release=0.1, sustain=0.7)
        if bar % 2 == 1:
            T.note("bass", bass_note, bar * 4 + 2.75, 0.7, CH[name][1], 0.6, bright=0.26, sub=0.35,
                   drive=1.2, attack=0.02, release=0.1, sustain=0.65)

    # ---- heavy slow half-time drums ----
    big_kick = dict(f_start=118.0, f_end=44.0, decay=0.28, click=0.35, drive=2.0, drop_tau=0.035, dur=1.1)
    big_snare = dict(tone=145.0, decay=0.2, noise_decay=0.17, tone_gain=0.75, noise_gain=0.7, hp=650.0,
                     lp=4200.0, snap=0.3, drive=1.7)
    low_taiko = dict(f=54.0, decay=0.45, drive=1.6, stick=0.16, noise=0.35)
    hat_slow = dict(decay=0.026, hp=6800.0, lp=10000.0)
    p_kick = P("X.....g...x.....")
    p_snare = P("........x.....g.")
    p_taiko = P("o.......o.......")
    p_hat = P("o.g.o.g.o.g.o.g.")
    for bar in range(20):
        full = 8 <= bar < 16
        T.dplay("drums", dr_kick, p_kick, bar, 1, gain=0.92, cache=True, **big_kick)
        T.dplay("drums", dr_taiko, p_taiko, bar, 1, gain=0.66, cache=True, **low_taiko)
        if bar >= 4:
            T.dplay("drums", dr_snare, p_snare, bar, 1, gain=0.82 if full else 0.7, cache=True, **big_snare)
        T.dplay("drums", dr_hat, p_hat, bar, 1, gain=0.34 if full else 0.25, cache=True, **hat_slow)
    for bar, g in [(0, 0.42), (8, 0.5), (16, 0.42)]:
        T.at("drums", T.get_sample(("cr2",), lambda: dr_crash(rng, decay=1.0, hp=1800.0, lp=7000.0, metallic=0.3)), bar * 4, g)
    # deep tom hits at phrase ends
    for bar in (7, 11, 15, 19):
        for s, v, f in [(2.5, 0.6, 88.0), (3.0, 0.7, 74.0), (3.5, 0.8, 62.0)]:
            T.at("drums", T.get_sample(("tom2", f), lambda f=f: dr_taiko(rng, f=f, decay=0.32, drive=1.5, stick=0.2, noise=0.3)),
                 bar * 4 + s, v)

    # ---- echoing metallic clanks ----
    clank_specs = [(1, 2.5, 560.0, 0.45, 0.55), (3, 1.75, 780.0, 0.35, 0.42), (5, 3.25, 620.0, 0.4, 0.5),
                   (7, 2.0, 430.0, 0.5, 0.6), (9, 1.5, 720.0, 0.38, 0.5), (10, 3.0, 540.0, 0.42, 0.45),
                   (11, 2.25, 860.0, 0.32, 0.4), (13, 3.5, 600.0, 0.42, 0.5), (15, 1.25, 460.0, 0.5, 0.55),
                   (17, 2.75, 700.0, 0.38, 0.5), (18, 1.5, 520.0, 0.45, 0.5), (19, 3.0, 390.0, 0.55, 0.6)]
    for bar, s, base, dec, v in clank_specs:
        T.at("clank", T.get_sample(("clank", base), lambda base=base, dec=dec: dr_clank(rng, base=base, decay=dec, bright=0.9, noise=0.35)),
             bar * 4 + s, v)

    # ---- crystal bell pings ----
    ping_specs = [(0, 1.5, "E6", 0.55), (0, 2.75, "B5", 0.4), (1, 0.75, "G5", 0.35), (2, 1.0, "F6", 0.5), (2, 3.0, "C6", 0.4),
                  (3, 1.5, "E6", 0.45), (4, 2.5, "B5", 0.45), (4, 3.25, "E6", 0.38), (5, 0.5, "G5", 0.36), (5, 2.0, "C6", 0.42),
                  (6, 1.5, "D6", 0.5), (6, 3.0, "A5", 0.4), (7, 0.75, "E6", 0.46), (8, 1.25, "A5", 0.45), (8, 2.5, "E6", 0.5),
                  (9, 0.5, "C6", 0.4), (9, 3.0, "A5", 0.42), (10, 1.5, "F6", 0.48), (10, 2.75, "C6", 0.4), (11, 1.0, "E6", 0.48),
                  (12, 0.75, "G5", 0.4), (12, 2.5, "C6", 0.48), (13, 1.5, "D6", 0.48), (13, 3.25, "A5", 0.4), (14, 1.0, "E6", 0.5),
                  (14, 2.75, "B5", 0.42), (15, 1.5, "E6", 0.45), (16, 2.0, "B5", 0.4), (17, 1.0, "F6", 0.46), (17, 3.0, "C6", 0.38),
                  (18, 1.5, "D6", 0.45), (19, 0.75, "B5", 0.42), (19, 2.5, "E6", 0.48)]
    for bar, s, nm, v in ping_specs:
        T.at("ping", T.get_sample(("ping", nm), lambda nm=nm: bell_note(n2m(nm), 0.3, rng, decay=0.85, bright=1.0, part_set="crystal", tail=1.1, strike=0.05, beat=0.002)),
             bar * 4 + s, v)

    # ---- dark low lead (bars 8-15) ----
    spec = ("A4:2 C5:1 B4:1  A4:1.5 G4:.5 E4:2  F4:1 A4:1 C5:1.5 A4:.5  B4:3 G4:1  "
            "E4:1 G4:1 C5:1 B4:1  A4:1.5 F4:.5 D4:2  E4:1 G4:1 B4:1 E5:1  D5:2 B4:1 G4:1")
    play_spec(T, "lead", horn_note, spec, 32, vel=0.82, attack=0.16, release=0.45, bright=0.42, vib_cents=18.0, breath=0.1)
    return T.finalize(peak_db=-2.0, drive=1.2,
                      eq=dict(low=(-5.0, 85.0, 0.8), high=(5.0, 1100.0, 0.85)))


# =============================================================================
#  5. REGION 3 - "The Cursed Forest" (A dorian, 104 BPM, 24 bars)
# =============================================================================
def music_region3():
    T = Track("region3", 104, 24,
              ir=dict(dur=2.8, decay=0.72, hf_decay=0.32, lp=5000.0, hp=170.0, predelay=0.02),
              delay=dict(beats=0.75, fb=0.38, mix=0.26, lp=2800.0, reps=4))
    T.bus("arp", 0.48, rev=0.28, dly=0.16)
    T.bus("bass", 0.52, rev=0.04)
    T.bus("drone", 0.30, rev=0.1, fx=dict(lp=520.0, lp_order=2))
    T.bus("perc", 0.74, rev=0.18)
    T.bus("flute", 0.5, rev=0.42, dly=0.24)
    T.bus("choir_d", 0.44, rev=0.55, fx=CHOIR_FX["ee"])
    T.bus("choir_o", 0.36, rev=0.55, fx=CHOIR_FX["oh"])
    rng = T.rng

    CH = {
        "Am": (45, ch("A3", "E4", "A4", "C5", "E5", "A5"), ch("A3", "B3", "E4"), ch("A3", "E4", "A4", "C5")),
        "F":  (41, ch("F3", "C4", "F4", "A4", "C5", "F5"), ch("F3", "G3", "C4"), ch("F3", "C4", "F4", "A4")),
        "G":  (43, ch("G3", "D4", "G4", "B4", "D5", "G5"), ch("G3", "Ab3", "D4"), ch("G3", "D4", "G4", "B4")),
        "C":  (36, ch("C4", "G4", "C5", "E5", "G5", "C6"), ch("C4", "Db4", "G4"), ch("C4", "G4", "C5", "E5")),
        "D":  (38, ch("D4", "A4", "D5", "F#5", "A5", "D6"), ch("D4", "Eb4", "A4"), ch("D4", "A4", "D5", "F#5")),
        "Em": (40, ch("E3", "B3", "E4", "G4", "B4", "E5"), ch("E3", "F3", "B3"), ch("E3", "B3", "E4", "G4")),
    }
    prog = (["Am", "Am", "Am", "Am"] +
            ["Am", "Am", "F", "G", "Am", "C", "D", "Em"] +
            ["F", "F", "G", "G", "Am", "Am", "D", "Em"] +
            ["Am", "F", "G", "Am"])

    # ---- low drone + dissonant choir clusters + consonant choir pad ----
    for bar, name in enumerate(prog):
        root, arp_notes, cluster, pad_notes = CH[name]
        if bar >= 1:
            chord_c(T, "choir_d", choir_note, bar * 4, 3.8, cluster, 0.6, vowel="ee", attack=0.9, release=1.1,
                    voices=3, detune=11.0, breath=0.12)
        if bar >= 4:
            chord_c(T, "choir_o", choir_note, bar * 4, 3.8, pad_notes, 0.62, vowel="oh", attack=0.7, release=1.0,
                    voices=3, detune=9.0, breath=0.1)
    T.add("drone", drone_sig(T.N, T.dur, 45, rng, bright=0.22, sub=0.6, K=6, lfo_cycles=(3, 4)), 0.0, 0.8)
    T.add("drone", drone_sig(T.N, T.dur, 40, rng, bright=0.18, sub=0.35, K=5, lfo_cycles=(2, 5)), 0.0, 0.5)

    # ---- plucked arps ----
    pk = dict(tail=0.42, decay=0.8, damp=1.5, bright=1.3, K=18, inharm=0.0001, click=0.08)
    for bar, name in enumerate(prog):
        notes = CH[name][1]
        if bar < 4 or bar >= 20:
            run_arp(T, "arp", pluck_note, notes, bar * 4, 0.5, 8, vel=0.86, dur=0.42, accent_every=4,
                    **dict(pk, decay=1.1, damp=1.2))
        else:
            run_arp(T, "arp", pluck_note, notes, bar * 4, 0.25, 16, vel=0.82, dur=0.22, accent_every=4, **pk)

    # ---- bass ----
    bk = dict(bright=0.3, drive=0.7, attack=0.01, release=0.08, sub=0.6, click=0.08)
    for bar, name in enumerate(prog):
        root = CH[name][0]
        if bar < 4:
            T.note("bass", bass_note, bar * 4, 3.6, root, 0.8, **bk)
        else:
            for s, d, off, v in [(0, 1.3, 0, 0.92), (1.5, 0.45, 0, 0.62), (2, 0.9, 0, 0.82), (3, 0.45, 7, 0.62), (3.5, 0.45, 0, 0.7)]:
                T.note("bass", bass_note, bar * 4 + s, d, root + off, v, **bk)

    # ---- hand percussion ----
    p_bass = P("x..o..x...o.g.g.")
    p_tone = P("..o.x..o.....o..")
    p_slap = P("....x.......x...")
    p_shake = P("x.g.o.g.x.g.o.g.")
    p_rim = P("..............g.")
    p_clap = P("....x.......x...")
    for bar in range(24):
        full = bar >= 4
        T.dplay("perc", dr_djembe_bass, p_bass, bar, 1, gain=0.62 if full else 0.45, cache=True, f=104.0, decay=0.15)
        T.dplay("perc", dr_shaker, p_shake, bar, 1, gain=0.30 if full else 0.18, cache=True, decay=0.04, hp=4200.0, lp=8500.0)
        if full:
            T.dplay("perc", dr_djembe_tone, p_tone, bar, 1, gain=0.42, cache=True, f=230.0, decay=0.08)
            T.dplay("perc", dr_djembe_slap, p_slap, bar, 1, gain=0.36, cache=True, decay=0.05)
            T.dplay("perc", dr_rim, p_rim, bar, 1, gain=0.2 if bar % 2 else 0.0, cache=True, f=1650.0)
            if 12 <= bar < 20:
                T.dplay("perc", dr_clap, p_clap, bar, 1, gain=0.2, cache=True, decay=0.1)
    for bar, g in [(4, 0.42), (12, 0.46), (20, 0.4)]:
        T.at("perc", T.get_sample(("cr3",), lambda: dr_crash(rng, decay=0.6, hp=2000.0, lp=6500.0, metallic=0.25)), bar * 4, g)

    # ---- breathy flute lead ----
    fk = dict(attack=0.07, release=0.16, breath=0.26, vib_cents=16.0, over=0.22)
    spec_a = ("E5:1.5 G5:.5 B5:1 A5:1  G5:2 E5:1 D5:1  E5:1 G5:1 C6:1.5 B5:.5  A5:2 G5:1 D5:1  "
              "B5:1 A5:.5 G5:.5 E5:1 G5:1  A5:1.5 G5:.5 E5:1 C5:1  D5:1 F#5:1 A5:1 B5:1  B5:2 F#5:1 D5:1")
    spec_b = ("C6:2 A5:1 F5:1  A5:1.5 G5:.5 F5:1 C5:1  B5:2 D6:1 B5:1  A5:1 G5:1 D5:2  "
              "E5:1 G5:1 B5:1 E6:1  D6:2 B5:1 G5:1  A5:1.5 F#5:.5 D5:1 F#5:1  G5:1 B5:1 E6:2")
    spec_c = "E6:1.5 D6:.5 B5:1 G5:1  A5:1 C6:1 A5:1 F5:1  G5:1 B5:1 D6:1.5 B5:.5  A5:3 r:1"
    # intro: a single calling phrase
    play_spec(T, "flute", flute_note, "r:2 E5:1.5 G5:.5  B5:2 A5:1 G5:1  r:1.5 E5:.5 D5:1 E5:1  G5:2 r:2", 0, vel=0.75, **fk)
    play_spec(T, "flute", flute_note, spec_a, 16, vel=0.9, **fk)
    play_spec(T, "flute", flute_note, spec_b, 48, vel=0.92, **fk)
    play_spec(T, "flute", flute_note, spec_c, 80, vel=0.88, **fk)
    # low flute echo in the B section
    play_spec(T, "flute", flute_note, spec_b, 48, vel=0.32, transpose=-12, **dict(fk, breath=0.35))
    return T.finalize(peak_db=-2.0, drive=1.12,
                      eq=dict(low=(-4.0, 100.0, 0.8), high=(8.0, 1300.0, 0.8)))
# =============================================================================
#  6. REGION 4 - "The Sunken Cathedral" (C minor, 88 BPM, 20 bars)
# =============================================================================
def music_region4():
    T = Track("region4", 88, 20,
              ir=dict(dur=4.6, decay=1.15, hf_decay=0.5, lp=4200.0, hp=110.0, predelay=0.04),
              delay=dict(beats=1.0, fb=0.4, mix=0.3, lp=2400.0, reps=5))
    T.bus("organ", 0.62, rev=0.55, dly=0.10, fx=dict(hp=80.0, lp=3200.0, lp_order=2))
    T.bus("pedal", 0.52, rev=0.12, fx=dict(hp=28.0, lp=1300.0, lp_order=2))
    T.bus("choir_oh", 0.44, rev=0.60, fx=CHOIR_FX["oh"])
    T.bus("choir_ah", 0.46, rev=0.60, fx=CHOIR_FX["ah"])
    T.bus("bell", 0.62, rev=0.50, dly=0.18)
    T.bus("drums", 0.72, rev=0.34)
    T.bus("drone", 0.34, rev=0.10, fx=dict(lp=420.0, lp_order=2))
    T.bus("lead", 0.54, rev=0.50, dly=0.22)
    rng = T.rng

    # name: (organ chord, pedal, choir top notes, bell note)
    CH = {
        "Cm": (ch("C3", "G3", "C4", "Eb4"), 36, ch("G4", "C5", "Eb5"), 48),
        "Ab": (ch("Ab2", "Eb3", "Ab3", "C4"), 32, ch("Ab4", "C5", "Eb5"), 44),
        "Fm": (ch("F2", "C3", "F3", "Ab3"), 29, ch("Ab4", "C5", "F5"), 41),
        "G":  (ch("G2", "D3", "G3", "B3"), 31, ch("G4", "B4", "D5"), 43),
        "Eb": (ch("Eb3", "Bb3", "Eb4", "G4"), 39, ch("Bb4", "Eb5", "G5"), 51),
        "Db": (ch("Db3", "Ab3", "Db4", "F4"), 37, ch("Ab4", "Db5", "F5"), 49),
    }
    prog = (["Cm", "Cm", "Ab", "Ab"] +
            ["Cm", "Cm", "Ab", "Ab", "Fm", "Fm", "G", "G"] +
            ["Ab", "Ab", "Eb", "Eb", "Fm", "Fm", "Db", "G"])

    T.add("drone", drone_sig(T.N, T.dur, 36, rng, bright=0.2, sub=0.9, K=6, lfo_cycles=(2, 3)), 0.0, 0.9)
    T.add("drone", drone_sig(T.N, T.dur, 43, rng, bright=0.16, sub=0.0, K=4, lfo_cycles=(3, 4)), 0.0, 0.4)

    organ_kw = dict(synth=organ_note, attack=0.07, release=0.3, detune=3.0, bright=1.0, click=0.05)
    for bar, name in enumerate(prog):
        org, pedal, cnotes, bell = CH[name]
        b = bar * 4
        # organ chords (sustained, slight re-attack mid-bar in B)
        chord_c(T, "organ", stack_chord, b, 3.86, org, 0.82, **organ_kw)
        # pedal note
        T.note("pedal", organ_note, b, 3.8, pedal, 0.9, drawbars=[(0.5, 0.75), (1.0, 1.0), (2.0, 0.5), (3.0, 0.2)],
               attack=0.06, release=0.22, detune=1.5, click=0.02)
        # slow choir
        if bar >= 2:
            cb = "choir_ah" if bar >= 12 else "choir_oh"
            vw = "ah" if bar >= 12 else "oh"
            chord_c(T, cb, choir_note, b, 3.8, cnotes, 0.8 if bar >= 4 else 0.55, vowel=vw, attack=0.85,
                    release=1.2, voices=3, detune=10.0, breath=0.1)
        # deep bell toll every 2 bars
        if bar % 2 == 0:
            T.at("bell", T.get_sample(("toll", bell), lambda bell=bell: bell_note(bell, 2.2, rng, decay=3.2, tail=1.6,
                                                                                   part_set="toll", bright=0.86, strike=0.1)),
                 b, 0.85 if bar % 4 == 0 else 0.65)

    # sparse low drums
    for bar in range(1, 20):
        b = bar * 4
        T.at("drums", T.get_sample(("tk48",), lambda: dr_taiko(rng, f=48.0, decay=0.62, drive=1.5, stick=0.12, noise=0.3)), b, 0.62)
        T.at("drums", T.get_sample(("tk40",), lambda: dr_taiko(rng, f=40.0, decay=0.7, drive=1.4, stick=0.06, noise=0.25)), b + 2.5, 0.46)
        if bar in (7, 11, 15, 19):
            for s, v in [(3.0, 0.45), (3.5, 0.55)]:
                T.at("drums", T.get_sample(("tom4", s), lambda s=s: dr_tom(rng, f=76.0 - s * 6, decay=0.28)), b + s, v)
    for bar, g in [(0, 0.4), (12, 0.48)]:
        T.at("drums", T.get_sample(("cr4",), lambda: dr_crash(rng, decay=1.1, hp=1700.0, lp=6000.0, metallic=0.2)), bar * 4, g)

    # slow chant-like horn melody
    hk = dict(attack=0.14, release=0.45, bright=0.52, vib_cents=14.0, breath=0.08)
    spec_a = ("G4:2 C5:1 Eb5:1  D5:3 C5:1  C5:1 Eb5:1 Ab5:2  G5:2 Eb5:1 C5:1  Ab4:1 C5:1 F5:2  Eb5:1 Db5:1 C5:2  "
              "B4:2 D5:1 G5:1  F5:2 D5:2")
    spec_b = ("C5:2 Eb5:1 Ab5:1  G5:2 Eb5:1 C5:1  Bb4:1 Eb5:1 G5:2  F5:2 Eb5:2  Ab4:1 C5:1 F5:2  Eb5:1 Db5:1 C5:2  "
              "F5:1.5 Eb5:.5 Db5:1 Ab4:1  B4:1 D5:1 G5:2")
    play_spec(T, "lead", horn_note, spec_a, 16, vel=0.82, **hk)
    play_spec(T, "lead", horn_note, spec_b, 48, vel=0.92, **hk)
    # organ doubles the melody softly in the B section
    play_spec(T, "lead", organ_note, spec_b, 48, vel=0.42, transpose=-12, attack=0.05, release=0.2, detune=2.0,
              bright=1.1, click=0.02)
    return T.finalize(peak_db=-2.0, drive=1.12,
                      eq=dict(low=(-3.0, 80.0, 0.8), high=(8.5, 1300.0, 0.8)))


# =============================================================================
#  7. REGION 5 - "The Ashen Citadel" (F minor, 126 BPM, 28 bars)
# =============================================================================
def music_region5():
    T = Track("region5", 126, 28,
              ir=dict(dur=2.3, decay=0.52, hf_decay=0.25, lp=5000.0, hp=150.0, predelay=0.018),
              delay=dict(beats=0.75, fb=0.32, mix=0.18, lp=3000.0, reps=4))
    T.bus("pad", 0.38, rev=0.3, fx=dict(hp=140.0, lp=1600.0, lp_order=2))
    T.bus("arp", 0.52, rev=0.22, dly=0.14)
    T.bus("bass", 0.52, rev=0.03)
    T.bus("drums", 0.74, rev=0.14)
    T.bus("brass", 0.64, rev=0.26)
    T.bus("lead", 0.5, rev=0.26, dly=0.18)
    T.bus("choir_ah", 0.52, rev=0.5, fx=CHOIR_FX["ah"])
    T.bus("perc", 0.5, rev=0.2)
    rng = T.rng

    CH = {
        "Fm": (29, ch("F3", "C4", "F4", "Ab4", "C5", "F5"), ch("F3", "C4", "F4", "Ab4"), ch("F3", "C4", "F4", "Ab4")),
        "Db": (37, ch("Db4", "Ab4", "Db5", "F5", "Ab5", "Db6"), ch("Db3", "Ab3", "Db4", "F4"), ch("Db3", "Ab3", "Db4", "F4")),
        "Eb": (39, ch("Eb4", "Bb4", "Eb5", "G5", "Bb5", "Eb6"), ch("Eb3", "Bb3", "Eb4", "G4"), ch("Eb3", "Bb3", "Eb4", "G4")),
        "Ab": (32, ch("Ab3", "Eb4", "Ab4", "C5", "Eb5", "Ab5"), ch("Ab2", "Eb3", "Ab3", "C4"), ch("Ab3", "Eb4", "Ab4", "C5")),
        "Bb": (34, ch("Bb3", "F4", "Bb4", "D5", "F5", "Bb5"), ch("Bb2", "F3", "Bb3", "D4"), ch("Bb3", "F4", "Bb4", "D5")),
        "C":  (36, ch("C4", "G4", "C5", "E5", "G5", "C6"), ch("C3", "G3", "C4", "E4"), ch("C3", "G3", "C4", "E4")),
    }
    prog = (["Fm", "Fm", "Db", "Eb"] +
            ["Fm", "Fm", "Db", "Eb", "Fm", "Ab", "Bb", "C"] +
            ["Db", "Db", "Eb", "Eb", "Fm", "Fm", "Ab", "C"] +
            ["Fm", "Fm", "Db", "Eb", "Fm", "Ab", "Bb", "C"])

    # ---- pads & choir ----
    for bar, name in enumerate(prog):
        root, arp_n, pad_n, stab_n = CH[name]
        chord_c(T, "pad", pad_chord, bar * 4, 4.0, pad_n, 0.9, attack=0.25, release=0.45, bright=0.3,
                voices=2, lfo=0.1)
        if 12 <= bar < 20 or 24 <= bar < 28 or bar in (8, 9, 10, 11):
            chord_c(T, "choir_ah", choir_note, bar * 4, 3.8, pad_n, 0.8, vowel="ah", attack=0.4, release=0.6,
                    voices=3, detune=10.0, breath=0.1)

    # ---- urgent arps ----
    pk = dict(tail=0.25, decay=0.55, damp=2.0, bright=1.4, K=18, inharm=0.00005, click=0.15, fmax=9000.0)
    for bar, name in enumerate(prog):
        notes = CH[name][1]
        seq = list(notes) + [notes[4], notes[2]]
        if bar < 4:
            run_arp(T, "arp", pluck_note, seq, bar * 4, 0.5, 8, vel=0.86, dur=0.4, accent_every=4, **pk)
        else:
            run_arp(T, "arp", pluck_note, seq, bar * 4, 0.25, 16, vel=0.86, dur=0.22, accent_every=4, **pk)

    # ---- driving 16th bass ----
    bk = dict(bright=0.56, drive=2.3, sub=0.38, click=0.28, attack=0.003, release=0.03, sustain=0.75)
    offs = [0, 0, 0, 0, 0, 0, 0, 12, 0, 0, 0, 0, 0, 0, 12, 7]
    bacc = [1.0, 0.62, 0.82, 0.62, 0.95, 0.62, 0.82, 0.66, 1.0, 0.62, 0.82, 0.62, 0.95, 0.62, 0.86, 0.72]
    for bar, name in enumerate(prog):
        root = CH[name][0]
        g = 0.85 if bar < 4 else 1.0
        for i, off in enumerate(offs):
            T.note("bass", dist_bass_note, bar * 4 + i * 0.25, 0.19, root + off, g * bacc[i], **bk)

    # ---- war drums ----
    kick = dict(f_start=140.0, f_end=46.0, decay=0.16, click=0.45, drive=1.8, drop_tau=0.028)
    tk = dict(f=58.0, decay=0.32, drive=1.6, stick=0.3, noise=0.32)
    sn = dict(tone=185.0, decay=0.12, noise_decay=0.1, hp=1000.0, lp=6200.0, snap=0.5)
    ht = dict(decay=0.03, hp=6500.0, lp=10500.0)
    cr = dict(decay=0.7, hp=2300.0, lp=9000.0)
    tom_h, tom_m, tom_l = dict(f=150.0, decay=0.16), dict(f=110.0, decay=0.2), dict(f=82.0, decay=0.24)
    p_kick = P("X..x..x.X..x..x.")
    p_taiko = P("X.....o...o.x...")
    p_snare = P("....x.......x...")
    p_ghost = P(".......g.......g")
    p_hat = P("x.o.x.o.x.o.x.o.")
    p_kick8 = P("x.x.x.x.x.x.x.x.")
    for bar in range(28):
        if bar < 4:
            T.dplay("drums", dr_kick, p_kick8, bar, 1, gain=0.7, cache=True, **kick)
            T.dplay("drums", dr_taiko, p_taiko, bar, 1, gain=0.6, cache=True, **tk)
            T.dplay("drums", dr_hat, p_hat, bar, 1, gain=0.3, cache=True, **ht)
        elif 12 <= bar < 20:
            T.dplay("drums", dr_kick, p_kick, bar, 1, gain=0.82, cache=True, **kick)
            T.dplay("drums", dr_taiko, p_taiko, bar, 1, gain=0.86, cache=True, **tk)
            T.dplay("drums", dr_snare, p_snare, bar, 1, gain=0.78, cache=True, **sn)
            T.dplay("drums", dr_snare, p_ghost, bar, 1, gain=0.55, cache=True, **sn)
            T.dplay("drums", dr_hat, p_hat, bar, 1, gain=0.4, cache=True, **ht)
        else:
            T.dplay("drums", dr_kick, p_kick, bar, 1, gain=0.62, cache=True, **kick)
            T.dplay("drums", dr_kick, p_kick8, bar, 1, gain=0.35, cache=True, **kick)
            T.dplay("drums", dr_taiko, p_taiko, bar, 1, gain=0.84, cache=True, **tk)
            T.dplay("drums", dr_snare, p_snare, bar, 1, gain=0.76, cache=True, **sn)
            T.dplay("drums", dr_hat, p_hat, bar, 1, gain=0.4, cache=True, **ht)
    for bar, g in [(0, 0.36), (4, 0.52), (12, 0.56), (20, 0.56), (24, 0.46)]:
        T.at("drums", T.get_sample(("cr5",), lambda: dr_crash(rng, **cr)), bar * 4, g)
    for bar in (3, 11, 19, 27):
        for s, v, k in [(2.5, 0.5, "h"), (2.75, 0.55, "h"), (3.0, 0.65, "m"), (3.25, 0.65, "m"), (3.5, 0.8, "l"), (3.75, 0.9, "l")]:
            kw = {"h": tom_h, "m": tom_m, "l": tom_l}[k]
            T.at("drums", T.get_sample(("tom", k), lambda kw=kw: dr_tom(rng, **kw)), bar * 4 + s, v)

    # ---- brass-synth stabs ----
    ssk = dict(synth=brass_note, attack=0.012, release=0.07, bright=1.14, detune=5.0, sustain=0.7)
    for bar, name in enumerate(prog):
        if bar < 4:
            continue
        chord = CH[name][3]
        chord_c(T, "brass", stack_chord, bar * 4, 0.34, chord, 0.8, **ssk)
        chord_c(T, "brass", stack_chord, bar * 4 + 2.5, 0.26, chord, 0.68, **ssk)
        if bar % 2 == 1 and bar < 20:
            chord_c(T, "brass", stack_chord, bar * 4 + 1.5, 0.22, chord, 0.55, **ssk)
        if bar >= 20:
            chord_c(T, "brass", stack_chord, bar * 4 + 1.5, 0.22, chord, 0.58, **ssk)
            chord_c(T, "brass", stack_chord, bar * 4 + 3.5, 0.2, chord, 0.55, **ssk)

    # ---- lead ----
    lk = dict(attack=0.025, release=0.12, bright=0.74, vib_cents=12.0, drive=1.45)
    spec_a = ("F5:.5 F5:.5 Ab5:.5 G5:.5 F5:1 C5:1  Db5:.5 Db5:.5 F5:.5 Ab5:.5 G5:1 F5:1  Db5:.5 Db5:.5 F5:.5 Ab5:.5 F5:1 Db5:1  "
              "Eb5:.5 G5:.5 Bb5:.5 G5:.5 Eb5:1 Bb4:1  F5:.5 Ab5:.5 C6:.5 Ab5:.5 F5:1 C5:1  Ab5:.5 Ab5:.5 C6:.5 Bb5:.5 Ab5:1 Eb5:1  "
              "Bb5:.5 Bb5:.5 D6:.5 C6:.5 Bb5:1 F5:1  C6:.5 Bb5:.5 G5:.5 E5:.5 C5:2")
    spec_b = ("F5:1 Ab5:.5 F5:.5 Db5:1 F5:1  Ab5:1 F5:.5 Ab5:.5 Db6:2  G5:1 Bb5:.5 G5:.5 Eb5:1 G5:1  Bb5:1.5 Ab5:.5 G5:1 Bb5:1  "
              "C6:1 Ab5:.5 F5:.5 Ab5:1 C6:1  Db6:1 C6:.5 Ab5:.5 F5:2  Eb5:.5 Ab5:.5 C6:.5 Eb6:.5 C6:1 Ab5:1  C6:1 Bb5:.5 G5:.5 E5:1 G5:1")
    play_spec(T, "lead", lead_note, spec_a, 16, vel=0.92, **lk)
    play_spec(T, "lead", lead_note, spec_b, 48, vel=0.94, **lk)
    play_spec(T, "lead", lead_note, spec_a, 80, vel=0.95, **lk)
    # horn harmony an octave below in the final A'
    play_spec(T, "lead", horn_note, spec_a, 80, vel=0.45, transpose=-12, attack=0.04, release=0.15, bright=0.55, vib_cents=10.0)
    return T.finalize(peak_db=-2.0, drive=1.42,
                      eq=dict(low=(-6.0, 90.0, 0.8), high=(6.0, 1500.0, 0.8)))


# =============================================================================
#  8. BOSS - "Crown of Rust" (E minor, 150 BPM, 32 bars)
# =============================================================================
def music_boss():
    T = Track("boss", 150, 32,
              ir=dict(dur=2.2, decay=0.5, hf_decay=0.24, lp=5000.0, hp=150.0, predelay=0.016),
              delay=dict(beats=0.75, fb=0.3, mix=0.16, lp=3000.0, reps=4))
    T.bus("pad", 0.38, rev=0.3, fx=dict(hp=140.0, lp=1700.0, lp_order=2))
    T.bus("bass", 0.54, rev=0.03)
    T.bus("drums", 0.74, rev=0.14)
    T.bus("lead", 0.56, rev=0.24, dly=0.18)
    T.bus("choir_ah", 0.58, rev=0.5, fx=CHOIR_FX["ah"])
    T.bus("stab", 0.42, rev=0.25)
    T.bus("arp", 0.56, rev=0.22, dly=0.12)
    rng = T.rng

    CH = {
        "Em": (28, ch("E4", "B4", "E5", "G5", "B5", "E6"), ch("E3", "B3", "E4", "G4"), ch("E4", "G4", "B4"), ch("E3", "B3", "E4")),
        "C":  (36, ch("C4", "G4", "C5", "E5", "G5", "C6"), ch("C3", "G3", "C4", "E4"), ch("E4", "G4", "C5"), ch("C3", "G3", "C4")),
        "D":  (38, ch("D4", "A4", "D5", "F#5", "A5", "D6"), ch("D3", "A3", "D4", "F#4"), ch("F#4", "A4", "D5"), ch("D3", "A3", "D4")),
        "G":  (31, ch("G3", "D4", "G4", "B4", "D5", "G5"), ch("G2", "D3", "G3", "B3"), ch("G4", "B4", "D5"), ch("G2", "D3", "G3")),
        "Am": (33, ch("A3", "E4", "A4", "C5", "E5", "A5"), ch("A2", "E3", "A3", "C4"), ch("A4", "C5", "E5"), ch("A2", "E3", "A3")),
        "B":  (35, ch("B3", "F#4", "B4", "D#5", "F#5", "B5"), ch("B2", "F#3", "B3", "D#4"), ch("F#4", "B4", "D#5"), ch("B2", "F#3", "B3")),
    }
    prog = (["Em", "Em", "C", "D", "Em", "Em", "C", "D"] +
            ["Em", "Em", "C", "D", "Em", "G", "Am", "B"] +
            ["C", "D", "Em", "Em", "C", "D", "B", "B"] +
            ["Em", "G", "Am", "B", "Em", "C", "D", "B"])

    for bar, name in enumerate(prog):
        root, arp_n, pad_n, choir_n, stab_n = CH[name]
        chord_c(T, "pad", pad_chord, bar * 4, 4.0, pad_n, 0.9, attack=0.2, release=0.4, bright=0.32, voices=2, lfo=0.08)
        # choir stabs from bar 8 on
        if bar >= 8:
            chord_c(T, "choir_ah", choir_note, bar * 4, 0.42, choir_n, 0.85, vowel="ah", attack=0.025, release=0.24,
                    voices=3, detune=10.0, breath=0.08)
            if bar % 2 == 1:
                chord_c(T, "choir_ah", choir_note, bar * 4 + 2.5, 0.34, choir_n, 0.7, vowel="ah", attack=0.025,
                        release=0.22, voices=3, detune=10.0, breath=0.08)

    # ---- chugging 16th bass ----
    bk = dict(bright=0.64, drive=3.6, sub=0.35, click=0.3, attack=0.003, release=0.028, sustain=0.72)
    offs = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 12, 0, 0, 0, 12, 7]
    bacc = [1.0, 0.6, 0.8, 0.6, 0.95, 0.6, 0.8, 0.6, 1.0, 0.6, 0.86, 0.62, 0.95, 0.6, 0.86, 0.7]
    for bar, name in enumerate(prog):
        root = CH[name][0]
        g = 0.9 if bar < 8 else 1.0
        for i, off in enumerate(offs):
            T.note("bass", dist_bass_note, bar * 4 + i * 0.25, 0.185, root + off, g * bacc[i], **bk)

    # ---- fast drums ----
    kick = dict(f_start=150.0, f_end=46.0, decay=0.15, click=0.5, drive=1.9, drop_tau=0.026)
    tk = dict(f=56.0, decay=0.3, drive=1.6, stick=0.32, noise=0.32)
    sn = dict(tone=190.0, decay=0.115, noise_decay=0.095, hp=1050.0, lp=6300.0, snap=0.55)
    ht = dict(decay=0.028, hp=6500.0, lp=10500.0)
    cr = dict(decay=0.7, hp=2300.0, lp=9000.0)
    tom_h, tom_m, tom_l = dict(f=155.0, decay=0.15), dict(f=112.0, decay=0.19), dict(f=84.0, decay=0.23)
    p_kick = P("X..x..x.X..x..x.")
    p_kick8 = P("x.x.x.x.x.x.x.x.")
    p_taiko = P("X.......o.x.....")
    p_snare = P("....x.......x...")
    p_ghost = P(".......g.......g")
    p_hat = P("x.oox.oox.oox.o.")
    p_hat16 = P("xoxoxoxoxoxoxoxo")
    for bar in range(32):
        if bar < 8:
            T.dplay("drums", dr_kick, p_kick8, bar, 1, gain=0.78, cache=True, **kick)
            T.dplay("drums", dr_taiko, p_taiko, bar, 1, gain=0.66, cache=True, **tk)
            T.dplay("drums", dr_hat, p_hat, bar, 1, gain=0.36, cache=True, **ht)
        elif 16 <= bar < 24:
            T.dplay("drums", dr_kick, p_kick, bar, 1, gain=0.88, cache=True, **kick)
            T.dplay("drums", dr_taiko, p_taiko, bar, 1, gain=0.88, cache=True, **tk)
            T.dplay("drums", dr_snare, p_snare, bar, 1, gain=0.82, cache=True, **sn)
            T.dplay("drums", dr_snare, p_ghost, bar, 1, gain=0.55, cache=True, **sn)
            T.dplay("drums", dr_hat, p_hat16, bar, 1, gain=0.36, cache=True, **ht)
        else:
            T.dplay("drums", dr_kick, p_kick, bar, 1, gain=0.84, cache=True, **kick)
            T.dplay("drums", dr_kick, p_kick8, bar, 1, gain=0.42, cache=True, **kick)
            T.dplay("drums", dr_taiko, p_taiko, bar, 1, gain=0.86, cache=True, **tk)
            T.dplay("drums", dr_snare, p_snare, bar, 1, gain=0.82, cache=True, **sn)
            T.dplay("drums", dr_ghost if False else dr_snare, p_ghost, bar, 1, gain=0.52, cache=True, **sn)
            T.dplay("drums", dr_hat, p_hat, bar, 1, gain=0.4, cache=True, **ht)
    for bar, g in [(0, 0.4), (8, 0.52), (16, 0.58), (24, 0.56), (28, 0.46)]:
        T.at("drums", T.get_sample(("crb",), lambda: dr_crash(rng, **cr)), bar * 4, g)
    for bar in (7, 15, 23, 31):
        for s, v, k in [(2.5, 0.5, "h"), (2.75, 0.56, "h"), (3.0, 0.66, "m"), (3.25, 0.68, "m"), (3.5, 0.82, "l"), (3.75, 0.95, "l")]:
            kw = {"h": tom_h, "m": tom_m, "l": tom_l}[k]
            T.at("drums", T.get_sample(("tom", k), lambda kw=kw: dr_tom(rng, **kw)), bar * 4 + s, v)

    # ---- choir swells in B and final A ----
    for bar, name in enumerate(prog):
        if 16 <= bar < 24 or 24 <= bar < 32:
            root, arp_n, pad_n, choir_n, stab_n = CH[name]
            chord_c(T, "choir_ah", choir_note, bar * 4, 3.8, pad_n, 0.7, vowel="ah", attack=0.45, release=0.5,
                    voices=3, detune=10.0, breath=0.1)

    # ---- arps in the second half ----
    pk = dict(tail=0.22, decay=0.5, damp=2.2, bright=1.45, K=18, inharm=0.00005, click=0.15, fmax=9000.0)
    for bar in range(16, 32):
        name = prog[bar]
        notes = CH[name][1]
        run_arp(T, "arp", pluck_note, notes, bar * 4, 0.25, 16, vel=0.82, dur=0.21, accent_every=4, **pk)

    # ---- lead ----
    lk = dict(attack=0.02, release=0.1, bright=0.8, vib_cents=12.0, drive=1.65)
    spec_a = ("E5:.5 E5:.5 G5:.5 F#5:.5 E5:1 B4:1  E5:.5 E5:.5 G5:.5 A5:.5 B5:1 G5:1  C5:.5 C5:.5 E5:.5 G5:.5 E5:1 D5:1  "
              "D5:.5 F#5:.5 A5:.5 D6:.5 C6:1 A5:1  B5:1 A5:.5 G5:.5 E5:1 G5:1  A5:.5 G5:.5 F#5:.5 E5:.5 D5:1 B4:1  "
              "B4:.5 D5:.5 G5:.5 F#5:.5 G5:1 B5:1  B5:1.5 A5:.5 F#5:1 D#5:1")
    spec_b = ("G5:.5 G5:.5 E5:.5 G5:.5 C6:1 B5:1  A5:.5 A5:.5 F#5:.5 A5:.5 D6:1 C6:1  B5:1 G5:.5 E5:.5 G5:.5 B5:.5 E6:1  "
              "D6:.5 B5:.5 G5:.5 E5:.5 F#5:1 B4:1  C6:.5 B5:.5 G5:.5 E5:.5 G5:1 C6:1  D6:.5 C6:.5 A5:.5 F#5:.5 A5:1 D6:1  "
              "D#6:.5 D#6:.5 B5:.5 F#5:.5 B5:1 A5:1  F#5:.5 A5:.5 B5:.5 D#6:.5 F#6:2")
    play_spec(T, "lead", lead_note, spec_a, 32, vel=0.94, **lk)
    play_spec(T, "lead", lead_note, spec_b, 64, vel=0.95, **lk)
    play_spec(T, "lead", lead_note, spec_a, 96, vel=0.96, **lk)
    play_spec(T, "lead", horn_note, spec_a, 96, vel=0.42, transpose=-12, attack=0.03, release=0.12, bright=0.6, vib_cents=9.0)
    return T.finalize(peak_db=-2.0, drive=1.42,
                      eq=dict(low=(-6.0, 90.0, 0.8), high=(6.0, 1500.0, 0.8)))


# =============================================================================
#  9. BOSS_WARDEN - "The Eternal Warden" (C minor, 12/8, 154 dotted-quarters/min, 36 bars)
# =============================================================================
def music_boss_warden():
    # 12/8: beat = dotted quarter (154 BPM), 4 beats per bar; one beat = 3 eighths (e = 1/3 below).
    T = Track("boss_warden", 154, 36, bpb=4,
              ir=dict(dur=3.4, decay=0.85, hf_decay=0.36, lp=4800.0, hp=130.0, predelay=0.028),
              delay=dict(beats=1.5, fb=0.34, mix=0.2, lp=2800.0, reps=4))
    T.bus("pad", 0.52, rev=0.35, fx=dict(hp=130.0, lp=1700.0, lp_order=2))
    T.bus("bass", 0.7, rev=0.03)
    T.bus("drums", 0.72, rev=0.2)
    T.bus("lead", 0.66, rev=0.3, dly=0.2)
    T.bus("choir_ah", 0.56, rev=0.6, fx=CHOIR_FX["ah"])
    T.bus("choir_oh", 0.58, rev=0.6, fx=CHOIR_FX["oh"])
    T.bus("organ", 0.58, rev=0.5, dly=0.1, fx=dict(hp=80.0, lp=3100.0, lp_order=2))
    T.bus("brass", 0.6, rev=0.3)
    T.bus("arp", 0.46, rev=0.24, dly=0.14)
    T.bus("timp", 0.46, rev=0.35)
    T.bus("bell", 0.6, rev=0.5, dly=0.2)
    rng = T.rng

    # name: (bass root, arp notes, choir notes, organ/stab notes, pad notes)
    CH = {
        "Cm": (36, ch("C4", "G4", "C5", "Eb5", "G5", "C6"), ch("C4", "Eb4", "G4", "C5"), ch("C3", "G3", "C4", "Eb4"), ch("C3", "G3", "C4", "Eb4")),
        "Ab": (32, ch("Ab3", "Eb4", "Ab4", "C5", "Eb5", "Ab5"), ch("Ab3", "C4", "Eb4", "Ab4"), ch("Ab2", "Eb3", "Ab3", "C4"), ch("Ab2", "Eb3", "Ab3", "C4")),
        "Bb": (34, ch("Bb3", "F4", "Bb4", "D5", "F5", "Bb5"), ch("Bb3", "D4", "F4", "Bb4"), ch("Bb2", "F3", "Bb3", "D4"), ch("Bb2", "F3", "Bb3", "D4")),
        "Fm": (29, ch("F3", "C4", "F4", "Ab4", "C5", "F5"), ch("C4", "F4", "Ab4", "C5"), ch("F2", "C3", "F3", "Ab3"), ch("F2", "C3", "F3", "Ab3")),
        "Eb": (39, ch("Eb4", "Bb4", "Eb5", "G5", "Bb5", "Eb6"), ch("Eb4", "G4", "Bb4", "Eb5"), ch("Eb3", "Bb3", "Eb4", "G4"), ch("Eb3", "Bb3", "Eb4", "G4")),
        "Db": (37, ch("Db4", "Ab4", "Db5", "F5", "Ab5", "Db6"), ch("Db4", "F4", "Ab4", "Db5"), ch("Db3", "Ab3", "Db4", "F4"), ch("Db3", "Ab3", "Db4", "F4")),
        "G":  (31, ch("G3", "D4", "G4", "B4", "D5", "G5"), ch("B3", "D4", "G4", "B4"), ch("G2", "D3", "G3", "B3"), ch("G2", "D3", "G3", "B3")),
    }
    prog = (["Cm", "Cm", "Ab", "G"] +
            ["Cm", "Cm", "Ab", "Bb", "Cm", "Cm", "Fm", "G"] +
            ["Cm", "Cm", "Ab", "Bb", "Cm", "Eb", "Fm", "G"] +
            ["Ab", "Ab", "Eb", "Eb", "Fm", "Fm", "Db", "G"] +
            ["Cm", "Cm", "Ab", "Bb", "Cm", "Ab", "Fm", "G"])
    e = 1.0 / 3.0  # one eighth note in beat units (dotted-quarter beats)

    # ---- organ chords, choir, pads ----
    organ_kw = dict(synth=organ_note, attack=0.06, release=0.25, detune=3.0, bright=1.0, click=0.05)
    for bar, name in enumerate(prog):
        root, arp_n, choir_n, org_n, pad_n = CH[name]
        b = bar * 4
        chord_c(T, "pad", pad_chord, b, 4.0, pad_n, 0.9, attack=0.25, release=0.45, bright=0.3, voices=2, lfo=0.1)
        slow = 20 <= bar < 28
        chord_c(T, "organ", stack_chord, b, 3.9, org_n, 0.8, **dict(organ_kw, attack_slow=slow, attack=0.3 if slow else 0.06))
        # choir: "oh" in intro/A, big "ah" chords from bar 12
        if bar < 12:
            chord_c(T, "choir_oh", choir_note, b, 3.85, pad_n, 0.72, vowel="oh", attack=0.5, release=0.7,
                    voices=3, detune=9.0, breath=0.1)
        else:
            chord_c(T, "choir_ah", choir_note, b, 3.88, choir_n, 0.92, vowel="ah", attack=0.45 if slow else 0.22,
                    release=0.55, voices=3, detune=10.0, breath=0.1)
            if slow:
                chord_c(T, "choir_oh", choir_note, b, 3.88, [m - 12 for m in choir_n], 0.6, vowel="oh",
                        attack=0.6, release=0.6, voices=2, detune=8.0, breath=0.1)

    # ---- triple-time arps (12 eighths per bar) ----
    pk = dict(tail=0.22, decay=0.5, damp=2.2, bright=1.42, K=18, inharm=0.00005, click=0.14, fmax=9000.0)
    pat12 = [0, 1, 2, 3, 4, 5, 4, 3, 4, 5, 4, 3]
    for bar, name in enumerate(prog):
        root, arp_n, choir_n, org_n, pad_n = CH[name]
        seq = [arp_n[i] for i in pat12]
        g = 0.85 if bar < 4 else 1.0
        for i in range(12):
            m = seq[i]
            v = (1.0 if i % 3 == 0 else 0.72) * g
            T.note("arp", pluck_note, bar * 4 + i * e, e * 0.82, m, v * 0.9, **pk)

    # ---- galloping bass (12 eighths per bar) ----
    bk = dict(bright=0.6, drive=3.2, sub=0.38, click=0.3, attack=0.003, release=0.028, sustain=0.74)
    boffs = [0, 0, 0, 0, 0, 0, 0, 0, 12, 0, 7, 12]
    for bar, name in enumerate(prog):
        root = CH[name][0]
        g = 0.88 if bar < 4 else 1.0
        for i in range(12):
            v = (1.0 if i % 3 == 0 else (0.82 if i % 3 == 1 else 0.66)) * g
            T.note("bass", dist_bass_note, bar * 4 + i * e, e * 0.78, root + boffs[i], v, **bk)

    # ---- rolling war drums (12 eighths / bar), patterns in dotted-quarter beats ----
    kick = dict(f_start=150.0, f_end=45.0, decay=0.15, click=0.48, drive=1.9, drop_tau=0.026)
    tk = dict(f=55.0, decay=0.34, drive=1.6, stick=0.32, noise=0.34)
    sn = dict(tone=188.0, decay=0.115, noise_decay=0.095, hp=1000.0, lp=6300.0, snap=0.55)
    ht = dict(decay=0.028, hp=6500.0, lp=10500.0)
    cr = dict(decay=0.8, hp=2200.0, lp=8800.0)
    tom_h, tom_m, tom_l = dict(f=158.0, decay=0.15), dict(f=114.0, decay=0.19), dict(f=84.0, decay=0.23)
    p_kick = P("X.x.x.X.x.x.", 3)          # 6 kicks per bar (gallop)
    p_taiko = P("X.....o.....", 3)         # 1 and 3
    p_snare = P(".....x.....x", 3)         # 2 and 4
    p_ghost = P("..g.....g...", 3)
    p_hat = P("o.o.o.o.o.o.", 3)
    p_hat2 = P("o.g.o.g.o.g.", 3)
    for bar in range(36):
        if bar < 4 or 28 <= bar < 36:
            T.dplay("drums", dr_kick, p_kick, bar, 1, gain=0.86, cache=True, **kick)
            T.dplay("drums", dr_taiko, p_taiko, bar, 1, gain=0.74, cache=True, **tk)
            T.dplay("drums", dr_snare, p_snare, bar, 1, gain=0.76, cache=True, **sn)
            T.dplay("drums", dr_hat, p_hat, bar, 1, gain=0.4, cache=True, **ht)
        elif 20 <= bar < 28:
            T.dplay("drums", dr_kick, p_kick, bar, 1, gain=0.8, cache=True, **kick)
            T.dplay("drums", dr_taiko, p_taiko, bar, 1, gain=0.86, cache=True, **tk)
            T.dplay("drums", dr_snare, p_snare, bar, 1, gain=0.82, cache=True, **sn)
            T.dplay("drums", dr_hat, p_hat2, bar, 1, gain=0.38, cache=True, **ht)
        else:
            T.dplay("drums", dr_kick, p_kick, bar, 1, gain=0.88, cache=True, **kick)
            T.dplay("drums", dr_taiko, p_taiko, bar, 1, gain=0.8, cache=True, **tk)
            T.dplay("drums", dr_snare, p_snare, bar, 1, gain=0.82, cache=True, **sn)
            T.dplay("drums", dr_snare, p_ghost, bar, 1, gain=0.5, cache=True, **sn)
            T.dplay("drums", dr_hat, p_hat, bar, 1, gain=0.42, cache=True, **ht)
    for bar, g in [(0, 0.4), (4, 0.5), (12, 0.54), (20, 0.58), (28, 0.56)]:
        T.at("drums", T.get_sample(("crw",), lambda: dr_crash(rng, **cr)), bar * 4, g)
    # timpani-style low hits on the two strong beats of each 12/8 bar
    for bar in range(4, 36):
        for s, v in [(0.0, 0.7), (2.0, 0.58)]:
            T.at("timp", T.get_sample(("timp",), lambda: dr_taiko(rng, f=46.0, decay=0.5, drive=1.5, stick=0.1, noise=0.3)),
                 bar * 4 + s, v)
    # tom/timpani fills at phrase ends (last dotted-quarter beat)
    for bar in (11, 19, 27, 35):
        for s, v, k in [(3.0, 0.6, "h"), (3.3333, 0.62, "h"), (3.6667, 0.8, "l")]:
            kw = {"h": tom_h, "l": tom_l}[k]
            T.at("drums", T.get_sample(("tom", k), lambda kw=kw: dr_tom(rng, **kw)), bar * 4 + s, v)

    # ---- brass fanfare stabs ----
    ssk = dict(synth=brass_note, attack=0.018, release=0.09, bright=1.12, detune=5.0, sustain=0.75)
    for bar, name in enumerate(prog):
        org_n = CH[name][3]
        chord = CH[name][2]
        if bar < 20:
            for step, dur, v in [(0, 1.5 * e * 3, 0.85), (2.0, 0.7, 0.7), (3.0, 1.3, 0.78)]:
                chord_c(T, "brass", stack_chord, bar * 4 + step, dur, list(org_n) + [org_n[0] + 12], v, **ssk)
        else:
            for step, dur, v in [(0, 1.8, 0.9), (2.0, 0.9, 0.75)]:
                chord_c(T, "brass", stack_chord, bar * 4 + step, dur, list(org_n) + [org_n[0] + 12], v, **ssk)

    # ---- lead melody (dotted-quarter beats) ----
    lk = dict(attack=0.03, release=0.16, bright=0.78, vib_cents=13.0, drive=1.55, glide_from=None)
    spec_a = ("C5:1 Eb5:1 G5:1.5 F5:.5  Eb5:1 D5:1 C5:2  Ab4:1 C5:1 Eb5:1.5 D5:.5  D5:1 F5:1 Bb5:2  "
              "C6:1.5 Bb5:.5 G5:1 Eb5:1  G5:1 F5:1 Eb5:1 D5:1  C5:.5 F5:.5 Ab5:1 G5:1 C6:1  B5:1.5 D6:.5 G5:2")
    spec_b = ("Eb5:1 Ab5:1 C6:1.5 Bb5:.5  Ab5:2 G5:1 Eb5:1  Bb4:1 Eb5:1 G5:1.5 F5:.5  Eb5:2 D5:1 Bb4:1  "
              "C5:1 F5:1 Ab5:2  G5:1 Ab5:.5 C6:.5 F5:2  Db5:1 F5:1 Ab5:1.5 F5:.5  G5:1 B5:1 D6:1 B5:1")
    play_spec(T, "lead", lead_note, spec_a, 12 * 4, vel=0.94, **lk)      # bar 12 (A2)
    play_spec(T, "lead", lead_note, spec_b, 20 * 4, vel=0.95, **lk)      # bar 20 (B)
    play_spec(T, "lead", lead_note, spec_a, 28 * 4, vel=0.96, **lk)      # bar 28 (A3)
    # horn/choir-like doubling an octave lower in the big choir section
    play_spec(T, "lead", horn_note, spec_b, 20 * 4, vel=0.48, transpose=-12, attack=0.08, release=0.3, bright=0.6, vib_cents=12.0)
    # bells marking section starts
    for bar, nm, v in [(0, "C5", 0.7), (12, "G5", 0.6), (20, "Eb5", 0.65), (28, "C5", 0.65), (4, "C6", 0.5)]:
        T.note("bell", bell_note, bar * 4, 0.5, n2m(nm), v, decay=1.6, bright=0.9, part_set="bell", tail=1.2, strike=0.08)
    return T.finalize(peak_db=-2.0, drive=1.34,
                      eq=dict(low=(-5.5, 90.0, 0.8), high=(6.0, 1400.0, 0.8)))
# =============================================================================
#  10. BOSS_HEART - "Cinderheart" (F# minor, 144 BPM, 32 bars)
# =============================================================================
def music_boss_heart():
    T = Track("boss_heart", 144, 32,
              ir=dict(dur=2.4, decay=0.56, hf_decay=0.25, lp=5000.0, hp=150.0, predelay=0.018),
              delay=dict(beats=0.75, fb=0.3, mix=0.16, lp=3000.0, reps=4))
    T.bus("pad", 0.36, rev=0.3, fx=dict(hp=140.0, lp=1800.0, lp_order=2))
    T.bus("bass", 0.54, rev=0.03)
    T.bus("drums", 0.74, rev=0.14)
    T.bus("lead", 0.60, rev=0.26, dly=0.18)
    T.bus("brass", 0.56, rev=0.26)
    T.bus("choir_ah", 0.50, rev=0.5, fx=CHOIR_FX["ah"])
    T.bus("arp", 0.46, rev=0.22, dly=0.12)
    rng = T.rng

    CH = {
        "F#m": (30, ch("F#3", "C#4", "F#4", "A4", "C#5", "F#5"), ch("F#3", "C#4", "F#4", "A4"), ch("A4", "C#5", "F#5"), ch("F#3", "C#4", "F#4", "A4")),
        "D":   (38, ch("D4", "A4", "D5", "F#5", "A5", "D6"), ch("D3", "A3", "D4", "F#4"), ch("F#4", "A4", "D5"), ch("D3", "A3", "D4", "F#4")),
        "E":   (40, ch("E4", "B4", "E5", "G#5", "B5", "E6"), ch("E3", "B3", "E4", "G#4"), ch("G#4", "B4", "E5"), ch("E3", "B3", "E4", "G#4")),
        "A":   (33, ch("A3", "E4", "A4", "C#5", "E5", "A5"), ch("A2", "E3", "A3", "C#4"), ch("A4", "C#5", "E5"), ch("A2", "E3", "A3", "C#4")),
        "Bm":  (35, ch("B3", "F#4", "B4", "D5", "F#5", "B5"), ch("B2", "F#3", "B3", "D4"), ch("B4", "D5", "F#5"), ch("B2", "F#3", "B3", "D4")),
        "C#":  (37, ch("C#4", "G#4", "C#5", "F5", "G#5", "C#6"), ch("C#3", "G#3", "C#4", "F4"), ch("G#4", "C5", "F5"), ch("C#3", "G#3", "C#4", "F4")),
    }
    prog = (["F#m", "F#m", "D", "E"] +
            ["F#m", "F#m", "D", "E", "F#m", "A", "Bm", "C#"] +
            ["D", "D", "E", "E", "F#m", "F#m", "A", "C#"] +
            ["F#m", "F#m", "D", "E", "F#m", "A", "Bm", "C#"] +
            ["F#m", "D", "E", "C#"])

    for bar, name in enumerate(prog):
        root, arp_n, pad_n, choir_n, stab_n = CH[name]
        chord_c(T, "pad", pad_chord, bar * 4, 4.0, pad_n, 0.9, attack=0.2, release=0.4, bright=0.32, voices=2, lfo=0.1)
        if 4 <= bar < 32:
            chord_c(T, "choir_ah", choir_note, bar * 4, 0.45, choir_n, 0.85, vowel="ah", attack=0.025, release=0.25,
                    voices=3, detune=10.0, breath=0.08)
            if bar % 2 == 1:
                chord_c(T, "choir_ah", choir_note, bar * 4 + 2.5, 0.35, choir_n, 0.7, vowel="ah", attack=0.025,
                        release=0.22, voices=3, detune=10.0, breath=0.08)
        if 20 <= bar < 28:
            chord_c(T, "choir_ah", choir_note, bar * 4, 3.8, pad_n, 0.7, vowel="ah", attack=0.4, release=0.5,
                    voices=3, detune=10.0, breath=0.1)

    # ---- distorted bass ----
    bk = dict(bright=0.66, drive=4.2, sub=0.36, click=0.32, attack=0.003, release=0.028, sustain=0.72)
    offs = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 12, 0, 0, 12, 7]
    bacc = [1.0, 0.6, 0.82, 0.6, 0.95, 0.6, 0.82, 0.6, 1.0, 0.6, 0.82, 0.7, 0.95, 0.6, 0.86, 0.72]
    for bar, name in enumerate(prog):
        root = CH[name][0]
        g = 0.9 if bar < 4 else 1.0
        for i, off in enumerate(offs):
            T.note("bass", dist_bass_note, bar * 4 + i * 0.25, 0.185, root + off, g * bacc[i], **bk)

    # ---- heavy drums ----
    kick = dict(f_start=145.0, f_end=44.0, decay=0.16, click=0.5, drive=2.0, drop_tau=0.03)
    tk = dict(f=52.0, decay=0.34, drive=1.7, stick=0.32, noise=0.36)
    sn = dict(tone=170.0, decay=0.13, noise_decay=0.12, hp=900.0, lp=6000.0, snap=0.55, drive=1.6)
    ht = dict(decay=0.028, hp=6500.0, lp=10500.0)
    cr = dict(decay=0.75, hp=2200.0, lp=8800.0)
    tom_h, tom_m, tom_l = dict(f=150.0, decay=0.16), dict(f=108.0, decay=0.2), dict(f=80.0, decay=0.25)
    p_kick = P("X..x..x.X..x..x.")
    p_kick8 = P("x.x.x.x.x.x.x.x.")
    p_taiko = P("X.......x.x.....")
    p_snare = P("....x.......x...")
    p_ghost = P(".......g.......g")
    p_hat = P("x.o.x.o.x.o.x.o.")
    p_hat16 = P("xoxoxoxoxoxoxoxo")
    for bar in range(32):
        if bar < 4:
            T.dplay("drums", dr_kick, p_kick8, bar, 1, gain=0.8, cache=True, **kick)
            T.dplay("drums", dr_taiko, p_taiko, bar, 1, gain=0.7, cache=True, **tk)
            T.dplay("drums", dr_hat, p_hat, bar, 1, gain=0.36, cache=True, **ht)
        elif 12 <= bar < 20:
            T.dplay("drums", dr_kick, p_kick, bar, 1, gain=0.9, cache=True, **kick)
            T.dplay("drums", dr_taiko, p_taiko, bar, 1, gain=0.88, cache=True, **tk)
            T.dplay("drums", dr_snare, p_snare, bar, 1, gain=0.86, cache=True, **sn)
            T.dplay("drums", dr_snare, p_ghost, bar, 1, gain=0.55, cache=True, **sn)
            T.dplay("drums", dr_hat, p_hat16, bar, 1, gain=0.36, cache=True, **ht)
        else:
            T.dplay("drums", dr_kick, p_kick, bar, 1, gain=0.86, cache=True, **kick)
            T.dplay("drums", dr_kick, p_kick8, bar, 1, gain=0.45, cache=True, **kick)
            T.dplay("drums", dr_taiko, p_taiko, bar, 1, gain=0.86, cache=True, **tk)
            T.dplay("drums", dr_snare, p_snare, bar, 1, gain=0.86, cache=True, **sn)
            T.dplay("drums", dr_snare, p_ghost, bar, 1, gain=0.52, cache=True, **sn)
            T.dplay("drums", dr_hat, p_hat, bar, 1, gain=0.4, cache=True, **ht)
    for bar, g in [(0, 0.4), (4, 0.52), (12, 0.58), (20, 0.58), (28, 0.5)]:
        T.at("drums", T.get_sample(("crh",), lambda: dr_crash(rng, **cr)), bar * 4, g)
    for bar in (3, 11, 19, 27, 31):
        for s, v, k in [(2.5, 0.5, "h"), (2.75, 0.56, "h"), (3.0, 0.66, "m"), (3.25, 0.68, "m"), (3.5, 0.82, "l"), (3.75, 0.95, "l")]:
            kw = {"h": tom_h, "m": tom_m, "l": tom_l}[k]
            T.at("drums", T.get_sample(("tom", k), lambda kw=kw: dr_tom(rng, **kw)), bar * 4 + s, v)

    # ---- arps & brass stabs ----
    pk = dict(tail=0.22, decay=0.5, damp=2.2, bright=1.45, K=18, inharm=0.00005, click=0.15, fmax=9000.0)
    for bar in range(12, 32):
        notes = CH[prog[bar]][1]
        seq = list(notes) + [notes[4], notes[2]]
        run_arp(T, "arp", pluck_note, seq, bar * 4, 0.25, 16, vel=0.84, dur=0.21, accent_every=4, **pk)
    ssk = dict(synth=brass_note, attack=0.012, release=0.07, bright=1.16, detune=5.0, sustain=0.7)
    for bar, name in enumerate(prog):
        if bar < 4:
            continue
        stab_n = CH[name][4]
        chord_c(T, "brass", stack_chord, bar * 4, 0.34, stab_n, 0.82, **ssk)
        chord_c(T, "brass", stack_chord, bar * 4 + 2.5, 0.26, stab_n, 0.7, **ssk)
        if bar % 2 == 1:
            chord_c(T, "brass", stack_chord, bar * 4 + 1.5, 0.22, stab_n, 0.56, **ssk)

    # ---- dramatic lead ----
    lk = dict(attack=0.022, release=0.11, bright=0.84, vib_cents=13.0, drive=1.8)
    spec_a = ("F#5:.5 F#5:.5 A5:.5 G#5:.5 F#5:1 C#5:1  F#5:.5 F#5:.5 A5:.5 B5:.5 C#6:1 A5:1  "
              "D5:.5 D5:.5 F#5:.5 A5:.5 F#5:1 E5:1  E5:.5 G#5:.5 B5:.5 E6:.5 D6:1 B5:1  "
              "C#6:1 B5:.5 A5:.5 F#5:1 A5:1  B5:.5 A5:.5 G#5:.5 F#5:.5 C#5:1 F#5:1  "
              "B5:.5 A5:.5 F#5:.5 D5:.5 F#5:1 B5:1  C#6:1.5 B5:.5 G#5:1 F5:1")
    spec_b = ("A5:.5 A5:.5 F#5:.5 A5:.5 D6:1 C#6:1  B5:1 A5:.5 F#5:.5 D5:1 F#5:1  "
              "B5:.5 B5:.5 G#5:.5 B5:.5 E6:1 D6:1  C#6:1 B5:.5 G#5:.5 B5:1 E6:1  "
              "F#6:1 C#6:.5 A5:.5 F#5:1 A5:.5 C#6:.5  B5:.5 C#6:.5 D6:.5 C#6:.5 A5:1 F#5:1  "
              "E5:.5 A5:.5 C#6:.5 E6:.5 C#6:1 A5:1  C#6:1 B5:.5 G#5:.5 F5:1 G#5:1")
    play_spec(T, "lead", lead_note, spec_a, 16, vel=0.94, **lk)
    play_spec(T, "lead", lead_note, spec_b, 48, vel=0.95, **lk)
    play_spec(T, "lead", lead_note, spec_a, 80, vel=0.96, **lk)
    play_spec(T, "lead", horn_note, spec_b, 48, vel=0.42, transpose=-12, attack=0.03, release=0.12, bright=0.6, vib_cents=10.0)
    return T.finalize(peak_db=-2.0, drive=1.4,
                      eq=dict(low=(-6.0, 90.0, 0.8), high=(5.0, 1500.0, 0.8)))


# =============================================================================
#  11. BOSS_SHATTERED - "The Shattered Soul" (D minor / chromatic, 162 BPM, 36 bars)
# =============================================================================
def music_boss_shattered():
    T = Track("boss_shattered", 162, 36,
              ir=dict(dur=2.2, decay=0.48, hf_decay=0.22, lp=5000.0, hp=160.0, predelay=0.014),
              delay=dict(beats=0.75, fb=0.34, mix=0.18, lp=3000.0, reps=4))
    T.bus("pad", 0.36, rev=0.3, fx=dict(hp=150.0, lp=1800.0, lp_order=2))
    T.bus("bass", 0.54, rev=0.03)
    T.bus("drums", 0.74, rev=0.13)
    T.bus("lead", 0.60, rev=0.26, dly=0.18)
    T.bus("choir_d", 0.50, rev=0.55, fx=CHOIR_FX["ee"])
    T.bus("stab", 0.54, rev=0.25)
    T.bus("arp", 0.46, rev=0.22, dly=0.12)
    rng = T.rng

    CH = {
        "Dm": (38, ch("D4", "A4", "D5", "F5", "A5", "D6"), ch("D3", "A3", "D4", "F4"), ch("D4", "Eb4", "A4"), ch("D3", "A3", "D4", "F4")),
        "Bb": (34, ch("Bb3", "F4", "Bb4", "D5", "F5", "Bb5"), ch("Bb2", "F3", "Bb3", "D4"), ch("Bb3", "B3", "F4"), ch("Bb2", "F3", "Bb3", "D4")),
        "C":  (36, ch("C4", "G4", "C5", "E5", "G5", "C6"), ch("C3", "G3", "C4", "E4"), ch("C4", "Db4", "G4"), ch("C3", "G3", "C4", "E4")),
        "F":  (41, ch("F3", "C4", "F4", "A4", "C5", "F5"), ch("F2", "C3", "F3", "A3"), ch("F4", "Gb4", "C5"), ch("F3", "C4", "F4", "A4")),
        "Gm": (31, ch("G3", "D4", "G4", "Bb4", "D5", "G5"), ch("G2", "D3", "G3", "Bb3"), ch("G4", "Ab4", "D5"), ch("G2", "D3", "G3", "Bb3")),
        "A":  (33, ch("A3", "E4", "A4", "C#5", "E5", "A5"), ch("A2", "E3", "A3", "C#4"), ch("A4", "Bb4", "E5"), ch("A2", "E3", "A3", "C#4")),
        "Eb": (39, ch("Eb4", "Bb4", "Eb5", "G5", "Bb5", "Eb6"), ch("Eb3", "Bb3", "Eb4", "G4"), ch("Eb4", "E4", "Bb4"), ch("Eb3", "Bb3", "Eb4", "G4")),
    }
    prog = (["Dm", "Dm", "Bb", "A"] +
            ["Dm", "Dm", "Bb", "C", "Dm", "F", "Gm", "A"] +
            ["Bb", "Bb", "C", "C", "Dm", "Dm", "Eb", "A"] +
            ["Gm", "Gm", "Dm", "Dm", "Eb", "Eb", "A", "A"] +
            ["Dm", "Dm", "C", "C", "Bb", "Bb", "A", "A"])

    for bar, name in enumerate(prog):
        root, arp_n, pad_n, choir_n, stab_n = CH[name]
        chord_c(T, "pad", pad_chord, bar * 4, 4.0, pad_n, 0.9, attack=0.2, release=0.4, bright=0.34, voices=2, lfo=0.12)
        # dissonant choir: clusters held in B/C/D, stabs in A
        if bar >= 12:
            chord_c(T, "choir_d", choir_note, bar * 4, 3.85, choir_n, 0.86, vowel="ee", attack=0.22, release=0.4,
                    voices=3, detune=13.0, breath=0.1)
        elif bar >= 4:
            chord_c(T, "choir_d", choir_note, bar * 4, 0.45, choir_n, 0.8, vowel="ee", attack=0.02, release=0.22,
                    voices=3, detune=13.0, breath=0.08)
            chord_c(T, "choir_d", choir_note, bar * 4 + 2.5, 0.32, choir_n, 0.62, vowel="ee", attack=0.02,
                    release=0.2, voices=3, detune=13.0, breath=0.08)

    # ---- distorted 16th bass ----
    bk = dict(bright=0.64, drive=3.6, sub=0.35, click=0.3, attack=0.003, release=0.026, sustain=0.72)
    offs = [0, 0, 0, 0, 0, 0, 0, 12, 0, 0, 0, 0, 0, 0, 12, 7]
    bacc = [1.0, 0.6, 0.82, 0.6, 0.95, 0.6, 0.82, 0.66, 1.0, 0.6, 0.82, 0.6, 0.95, 0.6, 0.86, 0.7]
    for bar, name in enumerate(prog):
        root = CH[name][0]
        g = 0.9 if bar < 4 else 1.0
        for i, off in enumerate(offs):
            T.note("bass", dist_bass_note, bar * 4 + i * 0.25, 0.18, root + off, g * bacc[i], **bk)

    # ---- heavy double-kick drums ----
    kick = dict(f_start=152.0, f_end=45.0, decay=0.13, click=0.5, drive=2.0, drop_tau=0.025)
    tk = dict(f=56.0, decay=0.3, drive=1.6, stick=0.32, noise=0.32)
    sn = dict(tone=195.0, decay=0.105, noise_decay=0.09, hp=1100.0, lp=6500.0, snap=0.6)
    ht = dict(decay=0.026, hp=6600.0, lp=10500.0)
    cr = dict(decay=0.7, hp=2300.0, lp=9000.0)
    tom_h, tom_m, tom_l = dict(f=158.0, decay=0.14), dict(f=114.0, decay=0.18), dict(f=84.0, decay=0.22)
    p_kick = P("X.xxX.xxX.xxX.xx")
    p_taiko = P("X.......X.......")
    p_snare = P("....x.......x...")
    p_ghost = P("..g...g...g...g.")
    p_hat = P("xoxoxoxoxoxoxoxo")
    for bar in range(36):
        if bar < 4:
            T.dplay("drums", dr_kick, p_kick, bar, 1, gain=0.84, cache=True, **kick)
            T.dplay("drums", dr_taiko, p_taiko, bar, 1, gain=0.7, cache=True, **tk)
            T.dplay("drums", dr_hat, p_hat, bar, 1, gain=0.32, cache=True, **ht)
        else:
            T.dplay("drums", dr_kick, p_kick, bar, 1, gain=0.9, cache=True, **kick)
            T.dplay("drums", dr_taiko, p_taiko, bar, 1, gain=0.86, cache=True, **tk)
            T.dplay("drums", dr_snare, p_snare, bar, 1, gain=0.84, cache=True, **sn)
            T.dplay("drums", dr_snare, p_ghost, bar, 1, gain=0.52, cache=True, **sn)
            T.dplay("drums", dr_hat, p_hat, bar, 1, gain=0.34, cache=True, **ht)
    for bar, g in [(0, 0.4), (4, 0.52), (12, 0.56), (20, 0.56), (28, 0.58), (32, 0.46)]:
        T.at("drums", T.get_sample(("crs",), lambda: dr_crash(rng, **cr)), bar * 4, g)
    for bar in (11, 19, 27, 35):
        for s, v, k in [(2.5, 0.5, "h"), (2.75, 0.56, "h"), (3.0, 0.66, "m"), (3.25, 0.68, "m"), (3.5, 0.82, "l"), (3.75, 0.96, "l")]:
            kw = {"h": tom_h, "m": tom_m, "l": tom_l}[k]
            T.at("drums", T.get_sample(("tom", k), lambda kw=kw: dr_tom(rng, **kw)), bar * 4 + s, v)

    # ---- chaotic quick arps (16ths every bar) ----
    pk = dict(tail=0.2, decay=0.45, damp=2.3, bright=1.45, K=18, inharm=0.00005, click=0.14, fmax=9000.0)
    for bar, name in enumerate(prog):
        notes = CH[name][1]
        seq = list(notes) + [notes[4], notes[2]]
        run_arp(T, "arp", pluck_note, seq, bar * 4, 0.25, 16, vel=0.84, dur=0.2, accent_every=4, **pk)
        if bar >= 20:
            # 16th-note upper octave sparkle on the off-beats
            for i in range(8):
                T.note("arp", pluck_note, bar * 4 + i * 0.5 + 0.25, 0.2, notes[(i * 2 + 1) % 6] + 12, 0.5, **pk)

    # ---- brass/synth stabs ----
    ssk = dict(synth=brass_note, attack=0.01, release=0.06, bright=1.2, detune=6.0, sustain=0.7)
    for bar, name in enumerate(prog):
        if bar < 4:
            continue
        stab_n = CH[name][4]
        chord_c(T, "stab", stack_chord, bar * 4, 0.3, stab_n, 0.8, **ssk)
        chord_c(T, "stab", stack_chord, bar * 4 + 2.5, 0.24, stab_n, 0.66, **ssk)
        if bar % 2 == 1:
            chord_c(T, "stab", stack_chord, bar * 4 + 1.5, 0.2, stab_n, 0.54, **ssk)

    # ---- cathartic lead ----
    lk = dict(attack=0.018, release=0.1, bright=0.88, vib_cents=12.0, drive=1.85)
    spec_a = ("D5:.5 D5:.5 F5:.5 E5:.5 D5:1 A4:1  D5:.5 D5:.5 F5:.5 G5:.5 A5:1 F5:1  "
              "Bb4:.5 Bb4:.5 D5:.5 F5:.5 E5:.5 D5:.5 C5:1  C5:.5 E5:.5 G5:.5 E5:.5 C5:1 D5:1  "
              "D5:.5 F5:.5 A5:.5 D6:.5 C6:.5 A5:.5 F5:1  F5:.5 A5:.5 C6:.5 A5:.5 F5:1 C5:1  "
              "G5:.5 G5:.5 Bb5:.5 A5:.5 G5:.5 D5:.5 Bb4:1  A4:.5 C#5:.5 E5:.5 A5:.5 G5:.5 E5:.5 C#5:1")
    spec_b = ("D5:.5 F5:.5 Bb5:.5 A5:.5 F5:.5 D5:.5 F5:1  Bb5:.5 A5:.5 G5:.5 F5:.5 D5:1 F5:1  "
              "E5:.5 G5:.5 C6:.5 Bb5:.5 G5:.5 E5:.5 G5:1  C6:.5 Bb5:.5 G5:.5 E5:.5 C5:1 E5:1  "
              "D5:.5 F5:.5 A5:.5 D6:.5 E6:.5 D6:.5 A5:1  F6:.5 E6:.5 D6:.5 A5:.5 F5:1 D5:1  "
              "Eb5:.5 G5:.5 Bb5:.5 Eb6:.5 D6:1 Bb5:1  A5:.5 C#6:.5 E6:.5 C#6:.5 A5:1 E5:1")
    spec_c = ("G5:.5 G5:.5 Bb5:.5 A5:.5 G5:.5 D5:.5 Bb4:1  D5:.5 G5:.5 Bb5:.5 A5:.5 G5:1 D5:1  "
              "A5:.5 A5:.5 D6:.5 C6:.5 A5:.5 F5:.5 D5:1  F5:.5 A5:.5 D6:.5 F6:.5 E6:.5 D6:.5 A5:1  "
              "Bb5:.5 Bb5:.5 Eb6:.5 D6:.5 Bb5:.5 G5:.5 Eb5:1  G5:.5 Bb5:.5 Eb6:.5 D6:.5 Bb5:1 G5:1  "
              "A5:.5 C#6:.5 E6:.5 A6:.5 G6:.5 E6:.5 C#6:1  E6:.5 C#6:.5 A5:.5 E5:.5 A5:1 C#6:1")
    spec_d = ("D6:.5 D6:.5 C6:.5 A5:.5 F5:.5 A5:.5 D6:1  F6:.5 E6:.5 D6:.5 C6:.5 A5:1 D6:1  "
              "E6:.5 E6:.5 D6:.5 C6:.5 G5:.5 C6:.5 E6:1  G6:.5 E6:.5 C6:.5 G5:.5 E5:1 G5:1  "
              "F6:.5 F6:.5 D6:.5 Bb5:.5 F5:.5 Bb5:.5 D6:1  F6:.5 D6:.5 Bb5:.5 F5:.5 D5:1 F5:1  "
              "E6:.5 E6:.5 C#6:.5 A5:.5 E5:.5 A5:.5 C#6:1  A5:.5 C#6:.5 E6:.5 G6:.5 A6:2")
    play_spec(T, "lead", lead_note, spec_a, 16, vel=0.94, **lk)
    play_spec(T, "lead", lead_note, spec_b, 48, vel=0.95, **lk)
    play_spec(T, "lead", lead_note, spec_c, 80, vel=0.95, **lk)
    play_spec(T, "lead", lead_note, spec_d, 112, vel=0.97, **lk)
    play_spec(T, "lead", horn_note, spec_d, 112, vel=0.42, transpose=-12, attack=0.025, release=0.1, bright=0.62, vib_cents=9.0)
    return T.finalize(peak_db=-2.0, drive=1.3,
                      eq=dict(low=(-6.0, 90.0, 0.8), high=(5.0, 1500.0, 0.8)))


# =============================================================================
#  12. VICTORY - "Ash and Morning" (D major, 76 BPM, 12 bars)
# =============================================================================
def music_victory():
    T = Track("victory", 76, 12,
              ir=dict(dur=4.2, decay=1.05, hf_decay=0.45, lp=4600.0, hp=130.0, predelay=0.03),
              delay=dict(beats=0.75, fb=0.36, mix=0.24, lp=2800.0, reps=4))
    T.bus("pad", 0.28, rev=0.45, fx=dict(hp=130.0, lp=1800.0, lp_order=2))
    T.bus("harp", 0.52, rev=0.35, dly=0.12)
    T.bus("bass", 0.42, rev=0.05)
    T.bus("bell", 0.58, rev=0.45, dly=0.2)
    T.bus("lead", 0.44, rev=0.45, dly=0.2)
    T.bus("choir_ah", 0.40, rev=0.58, fx=CHOIR_FX["ah"])
    T.bus("perc", 0.56, rev=0.26)
    T.bus("strings", 0.85, rev=0.4)
    rng = T.rng

    CH = {
        "D":    (38, ch("D3", "A3", "D4", "F#4", "A4", "D5"), ch("D3", "A3", "D4", "F#4"), ch("F#4", "A4", "D5")),
        "A/C#": (37, ch("A3", "E4", "A4", "C#5", "E5", "A5"), ch("A2", "E3", "A3", "C#4"), ch("E4", "A4", "C#5")),
        "Bm":   (35, ch("B3", "F#4", "B4", "D5", "F#5", "B5"), ch("B2", "F#3", "B3", "D4"), ch("D4", "F#4", "B4")),
        "G":    (31, ch("G3", "D4", "G4", "B4", "D5", "G5"), ch("G2", "D3", "G3", "B3"), ch("B3", "D4", "G4")),
        "A":    (33, ch("A3", "E4", "A4", "C#5", "E5", "A5"), ch("A2", "E3", "A3", "C#4"), ch("E4", "A4", "C#5")),
    }
    prog = ["D", "A/C#", "Bm", "G", "D", "A", "G", "D", "Bm", "G", "A", "D"]

    # ---- warm pad, choir, harp, bass ----
    for bar, name in enumerate(prog):
        root, arp_n, pad_n, choir_n = CH[name]
        b = bar * 4
        for m in pad_n:
            T.note("pad", pad_note, b, 3.88, m, 0.72, attack=0.55, release=0.9, bright=0.26, detune=8.0,
                   voices=3, lfo=0.1)
        T.note("pad", pad_note, b, 3.88, pad_n[0] + 12, 0.4, attack=0.6, release=0.9, bright=0.25, detune=8.0,
               voices=2, lfo=0.12)
        if bar >= 2:
            chord_c(T, "choir_ah", choir_note, b, 3.85, choir_n, 0.7 if bar < 8 else 0.82, vowel="ah", attack=0.6,
                    release=0.8, voices=3, detune=9.0, breath=0.1)
        # harp 8ths
        seq = [arp_n[i] for i in [0, 2, 3, 4, 5, 4, 3, 2]]
        for i, m in enumerate(seq):
            T.note("harp", pluck_note, b + i * 0.5, 0.42, m + (12 if (bar >= 8 and i % 4 == 2) else 0),
                   0.86 if i % 4 == 0 else 0.68, decay=1.25, damp=1.25, bright=1.55, tail=0.55, click=0.06, body=0.05)
        # bass
        T.note("bass", bass_note, b, 2.5, root, 0.86, bright=0.24, sub=0.72, click=0.05, attack=0.02,
               release=0.25, sustain=0.72)
        T.note("bass", bass_note, b + 2.5, 1.3, root, 0.62, bright=0.22, sub=0.72, click=0.04, attack=0.02,
               release=0.2, sustain=0.68)

    # ---- gentle percussion ----
    for bar in range(1, 12):
        b = bar * 4
        T.at("perc", dr_kick(rng, f_start=92.0, f_end=44.0, decay=0.22, click=0.12, drive=1.1), b, 0.58)
        T.at("perc", dr_kick(rng, f_start=84.0, f_end=44.0, decay=0.2, click=0.08, drive=1.1), b + 2.5, 0.4)
        T.dplay("perc", dr_shaker, P("g.o.g.o.g.o.g.o.", 4), bar, 1, gain=0.22, decay=0.04, hp=4500.0, lp=9000.0, cache=True)
        if bar in (3, 7, 11):
            for s, v, f in [(2.5, 0.34, 90.0), (3.0, 0.42, 80.0), (3.5, 0.52, 70.0)]:
                T.at("perc", dr_taiko(rng, f=f, decay=0.26, drive=1.1, noise=0.22, stick=0.08), b + s, v)
    for bar, g in [(2, 0.36), (4, 0.42), (8, 0.5), (10, 0.44)]:
        T.at("perc", T.get_sample(("crv",), lambda: dr_crash(rng, decay=1.2, hp=2000.0, lp=6500.0, metallic=0.25)), bar * 4, g)
    for bar, g in [(4, 0.5), (8, 0.5)]:
        T.at("perc", T.get_sample(("tkv",), lambda: dr_taiko(rng, f=50.0, decay=0.6, drive=1.2, stick=0.1, noise=0.25)), bar * 4, g)

    # ---- bells + horn melody ----
    bk_lead = dict(decay=1.8, bright=0.96, part_set="celesta", tail=1.3, strike=0.06)
    hk_lead = dict(attack=0.1, release=0.35, bright=0.48, vib_cents=12.0, detune=3.5)
    line1 = "F#5:2 A5:1 D6:1  C#6:2 B5:1 A5:1  B5:1.5 A5:.5 F#5:1 D5:1  G5:2 B5:1 D6:1"
    line2 = "A5:1 F#5:1 A5:1 D6:1  E6:2 C#6:1 A5:1  B5:1.5 A5:.5 G5:1 B5:1  A5:2 F#5:2"
    line3 = "D6:1.5 C#6:.5 B5:1 F#5:1  G5:1 B5:1 D6:1.5 B5:.5  C#6:1 E6:1 A5:2  F#5:1 A5:1 D6:2"
    for spec, start in ((line1, 0), (line2, 16), (line3, 32)):
        play_spec(T, "bell", bell_note, spec, start, vel=0.9, **bk_lead)
        play_spec(T, "lead", horn_note, spec, start, vel=0.8, **hk_lead)
    # high strings/choir lift in the last four bars
    for bar in range(4, 12):
        name = prog[bar]
        chord_c(T, "strings", choir_note, bar * 4, 3.85, [m + 12 for m in CH[name][3]], 0.6, vowel="ah",
                attack=0.8, release=0.9, voices=3, detune=9.0, breath=0.1)
    return T.finalize(peak_db=-2.0, drive=1.12,
                      eq=dict(low=(-2.0, 90.0, 0.8), high=(10.0, 1200.0, 0.8)))

MUSIC_META = {
    "menu": (66, 16), "sanctuary": (70, 16), "region1": (108, 24), "region2": (100, 20),
    "region3": (104, 24), "region4": (88, 20), "region5": (126, 28), "boss": (150, 32),
    "boss_warden": (154, 36), "boss_heart": (144, 32), "boss_shattered": (162, 36),
    "victory": (76, 12),
}
MUSIC_TRACKS = {
    "menu": music_menu, "sanctuary": music_sanctuary, "region1": music_region1,
    "region2": music_region2, "region3": music_region3, "region4": music_region4,
    "region5": music_region5, "boss": music_boss, "boss_warden": music_boss_warden,
    "boss_heart": music_boss_heart, "boss_shattered": music_boss_shattered, "victory": music_victory,
}


# =============================================================================
#  SFX
# =============================================================================

# -----------------------------------------------------------------------------
#  SFX synthesis toolkit
# -----------------------------------------------------------------------------
SFX_FUNCS = {}
SFX_DESC = {}


def sfx(name, desc):
    def deco(fn):
        SFX_FUNCS[name] = fn
        SFX_DESC[name] = desc
        return fn
    return deco


def n_samp(dur):
    return max(16, int(round(dur * SR)))


def tt(dur):
    return np.arange(n_samp(dur)) / SR


def osc(ph, kind="sine", fref=200.0, fmax=7500.0):
    if kind == "sine":
        return np.sin(ph)
    if kind == "tri":
        return (2.0 / np.pi) * np.arcsin(np.sin(ph))
    kk = max(1, min(24, int(fmax / max(fref, 1.0))))
    y = np.zeros_like(ph)
    if kind == "saw":
        for k in range(1, kk + 1):
            y += (1.0 / k) * np.sin(k * ph)
        return y * (2.0 / np.pi)
    if kind == "square":
        for k in range(1, kk + 1, 2):
            y += (1.0 / k) * np.sin(k * ph)
        return y * (4.0 / np.pi) * 0.8
    raise ValueError(kind)


def sweep_ph(f0, f1, dur, curve=1.0):
    t = tt(dur)
    u = (t / dur) ** curve
    f = f0 * (f1 / f0) ** u
    return TWO_PI * np.cumsum(f) / SR, f


def chirp(f0, f1, dur, kind="sine", curve=1.0, fmax=7500.0, phase=0.0):
    ph, f = sweep_ph(f0, f1, dur, curve)
    return osc(ph + phase, kind, fref=max(f0, f1), fmax=fmax), f


def sfx_bp(x, lo=None, hi=None, lo_o=2, hi_o=2, peaks=None):
    return fft_filter(x, hp=lo, lp=hi, lp_order=lo_o, hp_order=hi_o, peaks=peaks)


def noise(rng, dur):
    return rng.standard_normal(n_samp(dur))


def nz_band(rng, dur, lo, hi, lo_o=2, hi_o=2):
    x = sfx_bp(noise(rng, dur), lo, hi, lo_o, hi_o)
    return x / (np.std(x) + 1e-9)


def ping_env(n, attack=0.002, decay=0.1, curve=1.0, hold=0.0):
    t = np.arange(n) / SR
    e = np.exp(-(np.maximum(t - attack - hold, 0.0) / max(decay, 1e-5)) ** curve)
    na = max(1, min(n, int(attack * SR)))
    e[:na] *= (0.5 - 0.5 * np.cos(np.linspace(0.0, np.pi, na)))
    return e


def swell_env(n, peak=0.3, rise=0.4, fall=0.4):
    """Smooth 0 -> 1 -> 0 envelope, peak time in seconds, rise/fall in seconds."""
    t = np.arange(n) / SR
    e = np.where(t < peak, (t / max(peak, 1e-4)) ** rise, np.exp(-(t - peak) / max(fall, 1e-4)))
    na = max(1, min(n, int(0.004 * SR)))
    e[:na] *= np.linspace(0.0, 1.0, na)
    return e


def thump(f0, f1, dur, decay, drop_tau=0.022, drive=1.2, attack=0.001, h2=0.25):
    t = tt(dur)
    f = f1 + (f0 - f1) * np.exp(-t / drop_tau)
    ph = TWO_PI * np.cumsum(f) / SR
    y = (np.sin(ph) + h2 * np.sin(2 * ph)) * np.exp(-t / decay)
    y = np.tanh(y * drive) / np.tanh(drive)
    na = max(1, min(len(y), int(attack * SR)))
    y[:na] *= np.linspace(0.0, 1.0, na)
    return y


def nz_burst(rng, dur, lo, hi, decay, attack=0.001, curve=1.0, lo_o=2, hi_o=2):
    n = n_samp(dur)
    return nz_band(rng, dur, lo, hi, lo_o, hi_o) * ping_env(n, attack, decay, curve)


def mix_parts(parts, dur=None):
    end = 0
    for st, s, g in parts:
        end = max(end, int(round(st * SR)) + len(s))
    if dur is not None:
        end = max(end, n_samp(dur))
    out = np.zeros(end)
    for st, s, g in parts:
        i = int(round(st * SR))
        j = min(end, i + len(s))
        if j > i:
            out[i:j] += s[:j - i] * g
    return out


def add_reverb(x, rng, dur=1.0, decay=0.25, wet=0.25, lp=4500.0, hp=180.0, predelay=0.012, hf=0.45):
    ir = make_ir(rng, dur=dur, decay=decay, hf_decay=decay * hf, lp=lp, hp=hp, predelay=predelay)
    w = convolve(x, ir)
    out = np.zeros(len(w))
    out[:len(x)] += x
    out += wet * w[:len(w)]
    return out


def limit(y, dur=None, peak=0.95, fout=0.02, drive=0.0):
    if dur is not None:
        n = n_samp(dur)
        if len(y) > n:
            y = y[:n].copy()
        elif len(y) < n:
            y = np.concatenate([y, np.zeros(n - len(y))])
    if drive and drive > 0:
        y = np.tanh(y * drive) / np.tanh(drive)
    y = fade_edges(y, 0.0006, fout)
    return norm_peak(y, peak)


def metal_hit(rng, base, ratios, decays, amps=None, dur=0.5, noise_amt=0.25, noise_hi=6500.0, drive=0.0):
    n = n_samp(dur)
    t = np.arange(n) / SR
    y = np.zeros(n)
    for k, r in enumerate(ratios):
        fk = base * r
        if fk > 11500.0:
            continue
        a = (amps[k] if amps else 1.0 / (1.0 + 0.55 * k))
        y += a * np.exp(-t / (decays[k % len(decays)])) * np.sin(TWO_PI * fk * t + rng.uniform(0.0, TWO_PI))
    if noise_amt > 0:
        nb = nz_burst(rng, min(dur, 0.08), 1400.0, noise_hi, 0.012)
        y[:len(nb)] += noise_amt * nb
    if drive > 0:
        y = np.tanh(y * drive) / np.tanh(drive)
    return y


def sparkle(rng, midis, spacing=0.06, decay=0.45, tail=0.8, bright=0.9, part_set="crystal", gain=0.0):
    parts = []
    for i, m in enumerate(midis):
        s = bell_note(m, 0.05, rng, decay=decay, bright=bright, part_set=part_set, tail=tail, strike=0.06, fmax=12000.0)
        parts.append((i * spacing, s, (1.0 - gain * i) if gain else 1.0 / (1.0 + 0.12 * i)))
    return mix_parts(parts)


# =============================================================================
#  Player / movement SFX
# =============================================================================
@sfx("jump", "Player jump: soft rising chirp with a small air puff.")
def _jump(rng):
    n = n_samp(0.16)
    tone, _ = chirp(270.0, 640.0, 0.16, "tri", 0.8)
    tone *= ping_env(n, 0.004, 0.06)
    puff = nz_burst(rng, 0.14, 600.0, 2600.0, 0.035, attack=0.006)
    y = mix_parts([(0.0, tone, 0.9), (0.0, puff, 0.28)])
    return limit(y, 0.16, fout=0.02)


@sfx("double_jump", "Double jump: higher sparkling chirp with an airy swirl.")
def _double_jump(rng):
    n = n_samp(0.18)
    tone, _ = chirp(470.0, 1180.0, 0.18, "tri", 0.75)
    tone *= ping_env(n, 0.004, 0.055)
    air = nz_burst(rng, 0.16, 1800.0, 5200.0, 0.05, attack=0.012) * (1.0 + 0.4 * np.sin(TWO_PI * 38.0 * tt(0.16)))
    glint = bell_note(n2m("C7"), 0.02, rng, decay=0.3, bright=1.0, part_set="crystal", tail=0.14, strike=0.04)
    y = mix_parts([(0.0, tone, 0.85), (0.0, air, 0.3), (0.03, glint, 0.28)])
    return limit(y, 0.19, fout=0.025)


@sfx("wall_jump", "Wall jump: gritty scrape plus a springy low chirp.")
def _wall_jump(rng):
    n = n_samp(0.17)
    scrape = nz_burst(rng, 0.15, 900.0, 3400.0, 0.028, attack=0.003)
    tone, _ = chirp(210.0, 560.0, 0.17, "saw", 0.7, fmax=4000.0)
    tone *= ping_env(n, 0.005, 0.06)
    th = thump(190.0, 85.0, 0.12, 0.035, drive=1.4)
    y = mix_parts([(0.0, scrape, 0.45), (0.0, tone, 0.7), (0.0, th, 0.5)])
    return limit(y, 0.18, fout=0.02, drive=1.3)


@sfx("land", "Landing thud: low body thump with a soft dust puff.")
def _land(rng):
    th = thump(130.0, 50.0, 0.2, 0.05, drop_tau=0.02, drive=1.5)
    dust = nz_burst(rng, 0.16, 500.0, 1900.0, 0.03, attack=0.002)
    y = mix_parts([(0.0, th, 1.0), (0.0, dust, 0.34)])
    return limit(y, 0.2, fout=0.03)


@sfx("dash", "Dash: fast airy whoosh with a downward doppler tone.")
def _dash(rng):
    n = n_samp(0.22)
    air1 = nz_band(rng, 0.22, 900.0, 4500.0) * swell_env(n, 0.055, 0.6, 0.055)
    air2 = nz_band(rng, 0.22, 3500.0, 8500.0) * swell_env(n, 0.05, 0.8, 0.04)
    tone, _ = chirp(820.0, 240.0, 0.22, "sine", 0.8)
    tone *= swell_env(n, 0.05, 0.7, 0.06)
    y = mix_parts([(0.0, air1, 0.75), (0.0, air2, 0.34), (0.0, tone, 0.36)])
    return limit(y, 0.23, fout=0.03)


@sfx("parry", "Parry whiff / setup: quick metallic shing.")
def _parry(rng):
    sh = metal_hit(rng, 2450.0, [1.0, 1.47, 2.05, 2.9], [0.045, 0.035, 0.028, 0.02], dur=0.14, noise_amt=0.7, noise_hi=8000.0)
    sh *= ping_env(len(sh), 0.001, 0.075)
    air = nz_burst(rng, 0.1, 3000.0, 8000.0, 0.018, attack=0.004)
    y = mix_parts([(0.0, sh, 0.9), (0.0, air, 0.35)])
    return limit(y, 0.14, fout=0.015)


@sfx("parry_success", "Successful parry: bright resonant clang, sparkle and whoosh tail.")
def _parry_success(rng):
    clang = metal_hit(rng, 1180.0, [1.0, 1.52, 2.31, 3.08, 4.37, 5.8], [0.15, 0.12, 0.095, 0.075, 0.06, 0.05],
                       dur=0.42, noise_amt=0.8, noise_hi=7500.0, drive=1.2)
    th = thump(170.0, 80.0, 0.2, 0.06, drive=1.5)
    n = n_samp(0.44)
    whoosh = nz_band(rng, 0.44, 900.0, 4200.0) * swell_env(n, 0.1, 0.7, 0.1)
    ring = np.sin(TWO_PI * 5270.0 * tt(0.4)) * ping_env(n_samp(0.4), 0.002, 0.12)
    y = mix_parts([(0.0, clang, 1.0), (0.0, th, 0.55), (0.03, whoosh, 0.3), (0.0, ring, 0.2)])
    y = add_reverb(y, rng, dur=0.7, decay=0.18, wet=0.22, lp=6500.0, predelay=0.01)
    return limit(y, 0.52, fout=0.04)


@sfx("hurt", "Player hurt: sharp distorted downward buzz.")
def _hurt(rng):
    n = n_samp(0.28)
    tone, _ = chirp(340.0, 115.0, 0.28, "saw", 0.7, fmax=3500.0)
    tone *= ping_env(n, 0.004, 0.11)
    tone = sfx_bp(np.tanh(tone * 2.4) / np.tanh(2.4), 220.0, 2600.0)
    hitn = nz_burst(rng, 0.1, 900.0, 3600.0, 0.03)
    th = thump(150.0, 70.0, 0.16, 0.045, drive=1.5)
    y = mix_parts([(0.0, tone, 0.9), (0.0, hitn, 0.4), (0.0, th, 0.5)])
    return limit(y, 0.29, fout=0.03)


@sfx("death", "Player death: falling minor tone, low boom and dark tail.")
def _death(rng):
    n = n_samp(0.95)
    tone, _ = chirp(440.0, 104.0, 0.8, "saw", 1.25, fmax=3200.0)
    tone *= ping_env(len(tone), 0.008, 0.3) * (1.0 + 0.25 * np.sin(TWO_PI * 9.0 * tt(0.8)))
    tone = sfx_bp(np.tanh(tone * 1.8) / np.tanh(1.8), 90.0, 2200.0)
    sub = thump(95.0, 38.0, 0.7, 0.26, drive=1.6)
    fall = nz_band(rng, 0.9, 250.0, 2200.0) * ping_env(n_samp(0.9), 0.02, 0.3)
    bell = bell_note(n2m("A3"), 0.1, rng, decay=0.5, bright=0.8, part_set="bell", tail=0.8, strike=0.1)
    y = mix_parts([(0.0, tone, 0.85), (0.04, sub, 0.85), (0.0, fall, 0.28), (0.12, bell, 0.32)])
    y = add_reverb(y, rng, dur=1.2, decay=0.35, wet=0.3, lp=3600.0)
    return limit(y, 0.98, fout=0.08)


@sfx("respawn", "Respawn: rising shimmer with chimes and airy swell.")
def _respawn(rng):
    n = n_samp(0.8)
    rise, _ = chirp(170.0, 760.0, 0.7, "sine", 1.3)
    rise *= swell_env(len(rise), 0.42, 1.2, 0.1) * (1.0 + 0.3 * np.sin(TWO_PI * 14.0 * tt(0.7)))
    air = nz_band(rng, 0.7, 500.0, 4500.0) * swell_env(n_samp(0.7), 0.45, 1.5, 0.08)
    ch = sparkle(rng, [n2m("C5"), n2m("G5"), n2m("C6"), n2m("E6")], spacing=0.09, decay=0.35, tail=0.5, part_set="celesta")
    y = mix_parts([(0.0, rise, 0.45), (0.0, air, 0.3), (0.2, ch, 0.6)])
    y = add_reverb(y, rng, dur=1.0, decay=0.3, wet=0.28, lp=5500.0)
    return limit(y, 0.85, fout=0.08)


@sfx("heal", "Heal: warm ascending chime arpeggio with soft pad.")
def _heal(rng):
    ch = sparkle(rng, [n2m("C5"), n2m("E5"), n2m("G5"), n2m("C6")], spacing=0.075, decay=0.38, tail=0.45, part_set="celesta", bright=0.9)
    n = n_samp(0.6)
    warm = (np.sin(TWO_PI * 261.6 * tt(0.6)) + 0.6 * np.sin(TWO_PI * 392.0 * tt(0.6))) * swell_env(n, 0.25, 1.0, 0.15)
    air = nz_band(rng, 0.6, 2200.0, 6500.0) * swell_env(n, 0.3, 1.2, 0.12)
    y = mix_parts([(0.0, ch, 0.8), (0.0, warm, 0.2), (0.0, air, 0.12)])
    y = add_reverb(y, rng, dur=0.9, decay=0.28, wet=0.25, lp=6000.0)
    return limit(y, 0.68, fout=0.06)


@sfx("ledge_grab", "Ledge grab: short scrape and soft hand thud.")
def _ledge_grab(rng):
    scr = nz_burst(rng, 0.12, 800.0, 3200.0, 0.026, attack=0.004)
    th = thump(170.0, 78.0, 0.12, 0.035, drive=1.3)
    tick = metal_hit(rng, 1700.0, [1.0, 1.7], [0.02, 0.015], dur=0.07, noise_amt=0.5)
    y = mix_parts([(0.0, scr, 0.55), (0.0, th, 0.65), (0.0, tick, 0.2)])
    return limit(y, 0.14, fout=0.02)


# =============================================================================
#  Combat generic SFX
# =============================================================================
@sfx("hit_light", "Light hit: short snappy impact.")
def _hit_light(rng):
    nz = nz_burst(rng, 0.1, 1200.0, 4500.0, 0.024)
    th = thump(230.0, 120.0, 0.1, 0.03, drive=1.5)
    y = mix_parts([(0.0, nz, 0.7), (0.0, th, 0.8)])
    return limit(y, 0.13, fout=0.02, drive=1.3)


@sfx("hit_heavy", "Heavy hit: low thump with crunchy noise.")
def _hit_heavy(rng):
    th = thump(150.0, 58.0, 0.22, 0.055, drive=1.9)
    nz = nz_burst(rng, 0.2, 350.0, 2600.0, 0.04)
    crack = nz_burst(rng, 0.06, 1500.0, 5000.0, 0.012)
    y = mix_parts([(0.0, th, 1.0), (0.0, nz, 0.55), (0.0, crack, 0.35)])
    return limit(y, 0.24, fout=0.03, drive=1.5)


@sfx("hit_crit", "Critical hit: bright crack with ringing metallic ping.")
def _hit_crit(rng):
    th = thump(170.0, 62.0, 0.2, 0.05, drive=1.9)
    crack = nz_burst(rng, 0.1, 1800.0, 6500.0, 0.018)
    ping = metal_hit(rng, 3150.0, [1.0, 1.5, 2.2], [0.16, 0.11, 0.08], dur=0.34, noise_amt=0.0)
    y = mix_parts([(0.0, th, 0.9), (0.0, crack, 0.7), (0.0, ping, 0.42)])
    y = add_reverb(y, rng, dur=0.6, decay=0.16, wet=0.18, lp=7000.0)
    return limit(y, 0.34, fout=0.04, drive=1.3)


@sfx("hit_finish", "Finishing blow: heavy boom, metallic ring and debris tail.")
def _hit_finish(rng):
    th = thump(110.0, 38.0, 0.5, 0.11, drive=2.2)
    crunch = nz_burst(rng, 0.3, 250.0, 2800.0, 0.055)
    ring = metal_hit(rng, 1450.0, [1.0, 1.51, 2.3, 3.1], [0.22, 0.17, 0.13, 0.1], dur=0.45, noise_amt=0.0)
    crack = nz_burst(rng, 0.08, 2000.0, 6500.0, 0.015)
    y = mix_parts([(0.0, th, 1.0), (0.0, crunch, 0.6), (0.01, ring, 0.36), (0.0, crack, 0.45)])
    y = add_reverb(y, rng, dur=0.9, decay=0.26, wet=0.22, lp=5200.0)
    return limit(y, 0.56, fout=0.06, drive=1.5)


@sfx("enemy_hurt", "Enemy hurt: wet snapping growl.")
def _enemy_hurt(rng):
    n = n_samp(0.2)
    tone, _ = chirp(280.0, 120.0, 0.2, "saw", 0.8, fmax=3000.0)
    tone *= ping_env(n, 0.004, 0.06)
    tone = sfx_bp(np.tanh(tone * 2.0) / np.tanh(2.0), 180.0, 2400.0)
    nz = nz_burst(rng, 0.12, 600.0, 3000.0, 0.03)
    y = mix_parts([(0.0, tone, 0.85), (0.0, nz, 0.5)])
    return limit(y, 0.21, fout=0.025, drive=1.35)


@sfx("enemy_die", "Enemy dies: descending growl, crumble and poof.")
def _enemy_die(rng):
    n = n_samp(0.5)
    tone, _ = chirp(320.0, 72.0, 0.42, "saw", 1.1, fmax=3000.0)
    tone *= ping_env(len(tone), 0.006, 0.14)
    tone = sfx_bp(np.tanh(tone * 2.2) / np.tanh(2.2), 100.0, 2200.0)
    crumble = nz_band(rng, 0.4, 300.0, 2400.0) * ping_env(n_samp(0.4), 0.015, 0.09)
    poof = nz_burst(rng, 0.3, 180.0, 900.0, 0.07, attack=0.02)
    th = thump(120.0, 50.0, 0.25, 0.07)
    y = mix_parts([(0.0, tone, 0.85), (0.02, crumble, 0.4), (0.06, poof, 0.5), (0.1, th, 0.5)])
    y = add_reverb(y, rng, dur=0.7, decay=0.2, wet=0.16, lp=4200.0)
    return limit(y, 0.56, fout=0.06)


@sfx("enemy_telegraph", "Enemy attack warning: quick rising tick and hiss.")
def _enemy_telegraph(rng):
    n = n_samp(0.26)
    rise, _ = chirp(480.0, 1150.0, 0.24, "square", 1.4, fmax=5000.0)
    rise *= np.linspace(0.15, 1.0, len(rise)) ** 1.5 * ping_env(len(rise), 0.02, 0.09, hold=0.1)
    tick = metal_hit(rng, 1900.0, [1.0, 1.6], [0.03, 0.02], dur=0.09, noise_amt=0.4)
    hiss = nz_band(rng, 0.24, 2200.0, 6000.0) * np.linspace(0.2, 1.0, n_samp(0.24)) ** 2 * ping_env(n_samp(0.24), 0.02, 0.07, hold=0.12)
    y = mix_parts([(0.0, rise, 0.5), (0.0, tick, 0.65), (0.0, hiss, 0.4)])
    return limit(y, 0.27, fout=0.025)


@sfx("boss_hurt", "Boss hurt: deep, distorted growl.")
def _boss_hurt(rng):
    n = n_samp(0.38)
    tone, _ = chirp(150.0, 74.0, 0.34, "saw", 0.8, fmax=2200.0)
    tone *= ping_env(len(tone), 0.006, 0.11) * (1.0 + 0.3 * np.sin(TWO_PI * 27.0 * tt(0.34)))
    tone = sfx_bp(np.tanh(tone * 3.2) / np.tanh(3.2), 70.0, 1900.0)
    nz = nz_burst(rng, 0.2, 250.0, 2200.0, 0.05)
    th = thump(100.0, 46.0, 0.3, 0.09, drive=1.8)
    y = mix_parts([(0.0, tone, 0.95), (0.0, nz, 0.45), (0.0, th, 0.6)])
    y = add_reverb(y, rng, dur=0.6, decay=0.18, wet=0.16, lp=3600.0)
    return limit(y, 0.4, fout=0.04, drive=1.4)


@sfx("boss_roar", "Boss roar: low formant growl with flutter and rumble.")
def _boss_roar(rng):
    n = n_samp(1.15)
    t = np.arange(n) / SR
    env = swell_env(n, 0.28, 1.0, 0.33)
    f = 72.0 * (1.0 - 0.28 * np.clip((t - 0.3) / 0.8, 0.0, 1.0)) + 5.0 * np.sin(TWO_PI * 3.1 * t)
    ph = TWO_PI * np.cumsum(f) / SR
    src = np.zeros(n)
    for k in range(1, 28):
        src += (1.0 / k ** 0.8) * np.sin(k * ph + 0.3 * k)
    src *= 0.7 + 0.3 * np.sin(TWO_PI * 21.0 * t + 1.0) * np.sin(TWO_PI * 0.7 * t)  # flutter
    growl = sfx_bp(src, 70.0, 3200.0, 2, 2, peaks=[(420.0, 10.0, 0.45), (900.0, 7.0, 0.4), (1900.0, 6.0, 0.3)])
    growl = np.tanh(growl * 2.2) / np.tanh(2.2)
    air = nz_band(rng, 1.15, 250.0, 2800.0)
    air *= 0.6 + 0.4 * np.sin(TWO_PI * 17.0 * t)
    sub = np.sin(TWO_PI * 46.0 * t) * (0.8 + 0.2 * np.sin(TWO_PI * 11.0 * t))
    y = (0.75 * growl + 0.32 * air + 0.35 * sub) * env
    y = add_reverb(y, rng, dur=1.4, decay=0.42, wet=0.26, lp=3600.0, hp=100.0)
    return limit(y, 1.25, fout=0.08, drive=1.3)


@sfx("boss_die", "Boss death: long descending roar, quake and fading ring.")
def _boss_die(rng):
    n = n_samp(1.5)
    t = np.arange(n) / SR
    env = swell_env(n, 0.15, 0.7, 0.5)
    f = 36.0 + 150.0 * np.exp(-t / 0.45) + 4.0 * np.sin(TWO_PI * 2.3 * t)
    ph = TWO_PI * np.cumsum(f) / SR
    src = np.zeros(n)
    for k in range(1, 22):
        src += (1.0 / k ** 0.8) * np.sin(k * ph + 0.2 * k)
    src *= 0.65 + 0.35 * np.sin(TWO_PI * 16.0 * t + 0.5 * np.sin(TWO_PI * 1.7 * t))
    growl = sfx_bp(src, 60.0, 2600.0, 2, 2, peaks=[(380.0, 9.0, 0.45), (820.0, 7.0, 0.4)])
    growl = np.tanh(growl * 2.4) / np.tanh(2.4)
    quake = thump(84.0, 34.0, 1.3, 0.42, drop_tau=0.2, drive=1.8)
    rumb = nz_band(rng, 1.4, 60.0, 900.0) * ping_env(n_samp(1.4), 0.05, 0.5)
    fall = nz_band(rng, 1.4, 400.0, 3200.0) * ping_env(n_samp(1.4), 0.03, 0.4)
    ring = sparkle(rng, [n2m("D4"), n2m("A4"), n2m("D5")], spacing=0.05, decay=0.6, tail=0.9, part_set="bell")
    y = mix_parts([(0.0, growl * env, 0.8), (0.05, quake, 0.9), (0.0, rumb, 0.4), (0.0, fall, 0.26), (0.35, ring, 0.32)])
    y = add_reverb(y, rng, dur=1.6, decay=0.5, wet=0.3, lp=3600.0, hp=100.0)
    return limit(y, 1.6, fout=0.1, drive=1.3)


@sfx("explosion", "Explosion: bright noise burst, sub boom and rumbling tail.")
def _explosion(rng):
    blast = nz_band(rng, 0.8, 90.0, 3200.0, 2, 2) * ping_env(n_samp(0.8), 0.004, 0.075, curve=0.8)
    crack = nz_burst(rng, 0.12, 1500.0, 6500.0, 0.02)
    boom = thump(95.0, 30.0, 0.8, 0.22, drop_tau=0.06, drive=2.2)
    rumb = nz_band(rng, 0.8, 40.0, 320.0) * ping_env(n_samp(0.8), 0.02, 0.28)
    y = mix_parts([(0.0, blast, 0.95), (0.0, crack, 0.5), (0.0, boom, 1.0), (0.0, rumb, 0.55)])
    y = add_reverb(y, rng, dur=1.1, decay=0.32, wet=0.22, lp=3400.0, hp=80.0)
    return limit(y, 0.9, fout=0.09, drive=1.5)


@sfx("shoot", "Ranged shot: quick laser 'pew'.")
def _shoot(rng):
    n = n_samp(0.16)
    tone, _ = chirp(1500.0, 380.0, 0.16, "square", 0.7, fmax=6000.0)
    tone *= ping_env(n, 0.003, 0.045)
    tone = sfx_bp(tone, 300.0, 5000.0)
    spark = metal_hit(rng, 3900.0, [1.0, 1.66], [0.025, 0.02], dur=0.07, noise_amt=0.2)
    y = mix_parts([(0.0, tone, 0.9), (0.0, spark, 0.3)])
    return limit(y, 0.17, fout=0.02)


@sfx("magic", "Arcane cast: rising sparkle cluster with airy swirl.")
def _magic(rng):
    a, _ = chirp(520.0, 1250.0, 0.2, "sine", 1.3)
    b, _ = chirp(790.0, 1880.0, 0.2, "tri", 1.3)
    env = swell_env(len(a), 0.12, 1.2, 0.06)
    sp = sparkle(rng, [n2m("E6"), n2m("B6"), n2m("E7")], spacing=0.055, decay=0.3, tail=0.4)
    air = nz_band(rng, 0.36, 1800.0, 7000.0) * swell_env(n_samp(0.36), 0.18, 1.3, 0.08)
    y = mix_parts([(0.0, a * env, 0.45), (0.0, b * env, 0.3), (0.06, sp, 0.65), (0.0, air, 0.22)])
    y = add_reverb(y, rng, dur=0.8, decay=0.24, wet=0.26, lp=6500.0)
    return limit(y, 0.48, fout=0.05)


@sfx("arrow", "Arrow release: bowstring twang and airy flight.")
def _arrow(rng):
    tw = pluck_note(n2m("E3"), 0.05, rng, decay=0.3, damp=3.0, bright=1.1, K=16, tail=0.16, click=0.35)
    n = n_samp(0.2)
    air = nz_band(rng, 0.2, 1800.0, 6000.0) * swell_env(n, 0.025, 0.7, 0.05)
    zip_, _ = chirp(1400.0, 520.0, 0.18, "sine", 0.8)
    zip_ *= swell_env(len(zip_), 0.03, 0.8, 0.05)
    y = mix_parts([(0.0, tw, 0.85), (0.0, air, 0.45), (0.0, zip_, 0.25)])
    return limit(y, 0.22, fout=0.025)


@sfx("fire", "Fire burst: roaring filtered noise with crackle.")
def _fire(rng):
    n = n_samp(0.55)
    t = np.arange(n) / SR
    roar = sfx_bp(noise(rng, 0.55), 180.0, 2400.0, 2, 2) * swell_env(n, 0.06, 0.6, 0.16)
    roar *= 0.7 + 0.3 * np.sin(TWO_PI * 23.0 * t + 0.6 * np.sin(TWO_PI * 7.0 * t))
    crack = np.zeros(n)
    for _ in range(12):
        p = rng.uniform(0.01, 0.42)
        b = nz_burst(rng, 0.04, 1800.0, 6000.0, rng.uniform(0.004, 0.012))
        i = int(p * SR)
        crack[i:i + len(b)] += b[:max(0, min(len(b), n - i))] * rng.uniform(0.4, 1.0)
    hi = nz_band(rng, 0.45, 1200.0, 5500.0) * swell_env(n_samp(0.45), 0.05, 0.9, 0.1)
    y = mix_parts([(0.0, roar, 0.95), (0.0, crack, 0.42), (0.0, hi, 0.3)])
    return limit(y, 0.56, fout=0.06, drive=1.3)


@sfx("ice", "Ice spell: glassy high tinkles over a cold hiss.")
def _ice(rng):
    tinks = sparkle(rng, [n2m("C7"), n2m("G7"), n2m("D7"), n2m("A7")], spacing=0.04, decay=0.22, tail=0.3, part_set="crystal")
    n = n_samp(0.5)
    hiss = nz_band(rng, 0.5, 3800.0, 9000.0) * swell_env(n, 0.05, 0.7, 0.16)
    glass, _ = chirp(3400.0, 5200.0, 0.12, "sine", 0.8)
    glass *= ping_env(len(glass), 0.03, 0.14)
    y = mix_parts([(0.0, tinks, 0.62), (0.0, hiss, 0.28), (0.0, glass, 0.3)])
    y = add_reverb(y, rng, dur=0.8, decay=0.24, wet=0.28, lp=7500.0, hp=300.0)
    return limit(y, 0.52, fout=0.06)


@sfx("lightning", "Lightning strike: sharp crack, electric zap and thunder rumble.")
def _lightning(rng):
    crack = nz_burst(rng, 0.14, 900.0, 7500.0, 0.025, attack=0.0008)
    zap, _ = chirp(3200.0, 180.0, 0.25, "saw", 0.55, fmax=7000.0)
    zap *= ping_env(len(zap), 0.002, 0.05) * (0.6 + 0.4 * np.sign(np.sin(TWO_PI * 58.0 * tt(0.25))))
    zap = sfx_bp(zap, 250.0, 6000.0)
    th = thump(110.0, 38.0, 0.55, 0.16, drop_tau=0.04, drive=1.8)
    rumb = nz_band(rng, 0.55, 50.0, 900.0) * ping_env(n_samp(0.55), 0.03, 0.2)
    y = mix_parts([(0.0, crack, 0.9), (0.0, zap, 0.6), (0.03, th, 0.8), (0.05, rumb, 0.4)])
    y = add_reverb(y, rng, dur=0.9, decay=0.26, wet=0.2, lp=5000.0)
    return limit(y, 0.6, fout=0.06, drive=1.4)


@sfx("void", "Void magic: dark reversed swell and sub drop.")
def _void(rng):
    n = n_samp(0.72)
    t = np.arange(n) / SR
    env = swell_env(n, 0.42, 1.6, 0.1)
    f = 88.0 * (1.0 - 0.55 * np.clip((t - 0.3) / 0.42, 0.0, 1.0))
    det = 1.0 + 0.004 * np.sin(TWO_PI * 5.0 * t)
    ph = TWO_PI * np.cumsum(f * det) / SR
    tone = np.sin(ph) + 0.5 * np.sin(1.5 * ph + 0.4) + 0.3 * np.sin(2.0 * ph + 1.1) + 0.2 * np.sin(2.98 * ph)
    tone = np.tanh(tone * 1.4) / np.tanh(1.4)
    air = sfx_bp(noise(rng, 0.72), 150.0, 1800.0, 2, 2) * swell_env(n, 0.4, 2.0, 0.06)
    sub = np.sin(TWO_PI * 44.0 * t) * swell_env(n, 0.46, 1.8, 0.07)
    y = mix_parts([(0.0, tone * env, 0.6), (0.0, air, 0.42), (0.0, sub, 0.5)])
    y = add_reverb(y, rng, dur=1.1, decay=0.34, wet=0.3, lp=3000.0, hp=90.0)
    return limit(y, 0.78, fout=0.08)


@sfx("chain", "Chain rattle: fast cluster of metallic links.")
def _chain(rng):
    parts = []
    for i in range(6):
        f = rng.uniform(900.0, 2600.0)
        m = metal_hit(rng, f, [1.0, 1.53, 2.27, 3.1], [0.035, 0.03, 0.022, 0.016], dur=0.14, noise_amt=0.6, noise_hi=7000.0)
        parts.append((i * 0.045 + rng.uniform(0.0, 0.01), m, rng.uniform(0.5, 0.9)))
    y = mix_parts(parts)
    y = add_reverb(y, rng, dur=0.5, decay=0.14, wet=0.14, lp=6000.0)
    return limit(y, 0.36, fout=0.04)


@sfx("shield_block", "Shield block: dull metallic clang and thud.")
def _shield_block(rng):
    clang = metal_hit(rng, 330.0, [1.0, 1.52, 2.31, 3.14, 4.2], [0.11, 0.085, 0.065, 0.05, 0.04], dur=0.3, noise_amt=0.55, noise_hi=4200.0, drive=1.3)
    th = thump(160.0, 70.0, 0.2, 0.05, drive=1.6)
    nz = nz_burst(rng, 0.12, 700.0, 2800.0, 0.025)
    y = mix_parts([(0.0, clang, 0.85), (0.0, th, 0.7), (0.0, nz, 0.35)])
    y = add_reverb(y, rng, dur=0.5, decay=0.14, wet=0.16, lp=5000.0)
    return limit(y, 0.31, fout=0.035, drive=1.4)


@sfx("break", "Object breaks: brittle crack with scattering shards.")
def _break(rng):
    crack = nz_burst(rng, 0.12, 900.0, 6500.0, 0.022, attack=0.0008)
    cr = nz_burst(rng, 0.3, 300.0, 2200.0, 0.05)
    parts = [(0.0, crack, 0.9), (0.0, cr, 0.55)]
    for i in range(9):
        f = rng.uniform(1800.0, 5200.0)
        sh = metal_hit(rng, f, [1.0, 1.62, 2.41], [0.045, 0.035, 0.025], dur=0.14, noise_amt=0.2)
        parts.append((0.02 + i * 0.026 + rng.uniform(0.0, 0.012), sh, rng.uniform(0.25, 0.55) * (1 - i * 0.07)))
    y = mix_parts(parts)
    y = add_reverb(y, rng, dur=0.6, decay=0.16, wet=0.15, lp=6500.0)
    return limit(y, 0.45, fout=0.05)


@sfx("summon", "Summon: rising choral cluster and swirl.")
def _summon(rng):
    n = n_samp(0.72)
    t = np.arange(n) / SR
    env = swell_env(n, 0.4, 1.4, 0.12)
    y = np.zeros(n)
    for i, (f0, f1) in enumerate([(196.0, 392.0), (233.1, 466.2), (293.7, 587.3), (392.0, 784.0)]):
        f = f0 * (f1 / f0) ** (t / 0.72)
        ph = TWO_PI * np.cumsum(f) / SR + i * 1.3
        y += np.sin(ph + 0.5 * np.sin(2 * ph + 0.4 * np.sin(TWO_PI * 5.0 * t + i))) * (0.7 if i < 3 else 0.45)
    y = sfx_bp(y, 150.0, 3800.0, 2, 2, peaks=[(650.0, 8.0, 0.4), (1150.0, 5.0, 0.35)])
    air = nz_band(rng, 0.72, 600.0, 4200.0) * swell_env(n, 0.4, 1.6, 0.1)
    ding = bell_note(n2m("G5"), 0.05, rng, decay=0.35, bright=0.9, part_set="celesta", tail=0.5, strike=0.05)
    yy = mix_parts([(0.0, y * env, 0.62), (0.0, air, 0.25), (0.32, ding, 0.5)])
    yy = add_reverb(yy, rng, dur=1.1, decay=0.3, wet=0.28, lp=5500.0)
    return limit(yy, 0.78, fout=0.08)


@sfx("heal_cultist", "Cultist heal: soft eerie rising chimes and warm hum.")
def _heal_cultist(rng):
    ch = sparkle(rng, [n2m("A4"), n2m("C5"), n2m("E5"), n2m("A5")], spacing=0.07, decay=0.36, tail=0.45, part_set="bell", bright=0.85)
    n = n_samp(0.6)
    hum = (np.sin(TWO_PI * 220.0 * tt(0.6)) + 0.5 * np.sin(TWO_PI * 330.0 * tt(0.6)) + 0.25 * np.sin(TWO_PI * 440.0 * tt(0.6)))
    hum *= swell_env(n, 0.3, 1.2, 0.14) * (1.0 + 0.12 * np.sin(TWO_PI * 6.0 * tt(0.6)))
    y = mix_parts([(0.0, ch, 0.72), (0.0, hum, 0.26)])
    y = add_reverb(y, rng, dur=0.9, decay=0.26, wet=0.25, lp=5200.0)
    return limit(y, 0.64, fout=0.06)


@sfx("burrow", "Burrowing: earthy rumbling slide under the ground.")
def _burrow(rng):
    n = n_samp(0.55)
    t = np.arange(n) / SR
    env = swell_env(n, 0.16, 0.8, 0.16)
    low = sfx_bp(noise(rng, 0.55), 60.0, 620.0, 2, 2, peaks=[(160.0, 8.0, 0.5)])
    low *= (0.55 + 0.45 * np.sin(TWO_PI * 13.0 * t + 0.5 * np.sin(TWO_PI * 2.3 * t))) * env
    grit = nz_band(rng, 0.45, 500.0, 2400.0) * swell_env(n_samp(0.45), 0.12, 0.8, 0.1)
    sub = np.sin(TWO_PI * np.cumsum(58.0 - 14.0 * t / 0.55) / SR) * env
    y = mix_parts([(0.0, low, 1.0), (0.02, grit, 0.22), (0.0, sub, 0.5)])
    return limit(y, 0.56, fout=0.06, drive=1.4)


@sfx("teleport", "Teleport: quick up-down FM zip with shimmer.")
def _teleport(rng):
    n = n_samp(0.42)
    t = np.arange(n) / SR
    f = 380.0 + 1500.0 * np.sin(np.pi * np.clip(t / 0.34, 0.0, 1.0)) ** 1.5
    ph = TWO_PI * np.cumsum(f) / SR
    yv = np.sin(ph + 1.8 * np.sin(2.3 * ph)) * swell_env(n, 0.1, 0.8, 0.09)
    air = nz_band(rng, 0.42, 900.0, 6000.0) * swell_env(n, 0.12, 1.0, 0.08)
    sp = sparkle(rng, [n2m("B6"), n2m("F7")], spacing=0.04, decay=0.18, tail=0.35)
    y = mix_parts([(0.0, yv, 0.65), (0.0, air, 0.32), (0.05, sp, 0.38)])
    y = add_reverb(y, rng, dur=0.7, decay=0.22, wet=0.24, lp=6500.0)
    return limit(y, 0.45, fout=0.05)


@sfx("bell", "Bell strike: clear mid-sized bell with inharmonic shimmer.")
def _bell(rng):
    b = bell_note(n2m("E5"), 0.3, rng, decay=1.0, bright=0.9, part_set="bell", tail=1.0, strike=0.14)
    b2 = bell_note(n2m("B5"), 0.1, rng, decay=0.6, bright=0.8, part_set="crystal", tail=0.6, strike=0.04)
    y = mix_parts([(0.0, b, 1.0), (0.0, b2, 0.22)])
    y = add_reverb(y, rng, dur=1.2, decay=0.36, wet=0.24, lp=6500.0)
    return limit(y, 0.9, fout=0.1)


@sfx("wave", "Shockwave: wide sweeping whoosh with low punch.")
def _wave(rng):
    n = n_samp(0.5)
    t = np.arange(n) / SR
    sweep = np.zeros(n)
    for lo, hi, off in [(250.0, 900.0, 0.0), (700.0, 2200.0, 0.04), (1600.0, 5000.0, 0.08)]:
        e = swell_env(n, 0.16 + off, 0.9, 0.09)
        sweep += nz_band(rng, 0.5, lo, hi) * e * (0.75 if off == 0.0 else 0.5)
    th = thump(105.0, 46.0, 0.4, 0.11, drop_tau=0.05, drive=1.6)
    dopp, _ = chirp(620.0, 190.0, 0.48, "sine", 0.8)
    dopp *= swell_env(len(dopp), 0.14, 0.9, 0.08)
    y = mix_parts([(0.0, sweep, 0.8), (0.02, th, 0.85), (0.0, dopp, 0.3)])
    y = add_reverb(y, rng, dur=0.9, decay=0.28, wet=0.2, lp=4200.0, hp=90.0)
    return limit(y, 0.56, fout=0.06, drive=1.35)


@sfx("slam", "Ground slam: heavy low impact with crunch and debris.")
def _slam(rng):
    th = thump(105.0, 34.0, 0.45, 0.12, drop_tau=0.035, drive=2.2)
    cr = nz_burst(rng, 0.3, 170.0, 2200.0, 0.055)
    crack = nz_burst(rng, 0.08, 1500.0, 6000.0, 0.015)
    deb = nz_band(rng, 0.35, 400.0, 1800.0) * ping_env(n_samp(0.35), 0.025, 0.09)
    y = mix_parts([(0.0, th, 1.0), (0.0, cr, 0.65), (0.0, crack, 0.4), (0.04, deb, 0.3)])
    y = add_reverb(y, rng, dur=0.9, decay=0.24, wet=0.2, lp=3800.0, hp=70.0)
    return limit(y, 0.6, fout=0.07, drive=1.55)
# =============================================================================
#  Weapon attack SFX (25 - one per weapon, each designed to fit the weapon)
# =============================================================================
@sfx("atk_rustfang", "Rustfang sword swing: gritty, slightly rusty slash.")
def _atk_rustfang(rng):
    n = n_samp(0.26)
    whoosh = sfx_bp(noise(rng, 0.26), 500.0, 2600.0, 2, 2, peaks=[(1100.0, 7.0, 0.5), (2100.0, 5.0, 0.4)])
    whoosh *= swell_env(n, 0.055, 0.8, 0.055)
    grit = nz_band(rng, 0.2, 2200.0, 5500.0) * swell_env(n_samp(0.2), 0.05, 1.0, 0.035)
    rust = metal_hit(rng, 690.0, [1.0, 1.71, 2.63, 3.9], [0.05, 0.04, 0.03, 0.022], dur=0.22, noise_amt=0.3, drive=1.5)
    y = mix_parts([(0.0, whoosh, 0.9), (0.02, grit, 0.28), (0.03, rust, 0.32)])
    return limit(y, 0.27, fout=0.03, drive=1.3)


@sfx("atk_gravebreaker", "Gravebreaker greatsword swing: deep, heavy whoosh.")
def _atk_gravebreaker(rng):
    n = n_samp(0.4)
    low = sfx_bp(noise(rng, 0.4), 110.0, 750.0, 2, 2, peaks=[(260.0, 7.0, 0.55)]) * swell_env(n, 0.13, 0.9, 0.11)
    mid = nz_band(rng, 0.36, 600.0, 2400.0) * swell_env(n_samp(0.36), 0.11, 1.0, 0.09)
    dopp, _ = chirp(175.0, 68.0, 0.4, "sine", 0.8)
    dopp *= swell_env(len(dopp), 0.12, 0.9, 0.1)
    th = thump(105.0, 46.0, 0.3, 0.08, drop_tau=0.04, drive=1.6)
    y = mix_parts([(0.0, low, 1.0), (0.02, mid, 0.42), (0.0, dopp, 0.5), (0.07, th, 0.55)])
    return limit(y, 0.42, fout=0.05, drive=1.35)


@sfx("atk_blood_reaper", "Blood Reaper scythe swing: wide whistling arc with wet edge.")
def _atk_blood_reaper(rng):
    n = n_samp(0.42)
    whis, _ = chirp(1900.0, 520.0, 0.36, "sine", 0.9)
    whis *= swell_env(len(whis), 0.1, 1.0, 0.09) * (1.0 + 0.2 * np.sin(TWO_PI * 32.0 * tt(0.36)))
    air = nz_band(rng, 0.4, 500.0, 3800.0, 2, 2) * swell_env(n_samp(0.4), 0.12, 0.9, 0.11)
    wet = nz_band(rng, 0.16, 280.0, 1100.0) * ping_env(n_samp(0.16), 0.006, 0.04)
    wet *= 0.6 + 0.4 * np.sin(TWO_PI * 43.0 * tt(0.16))
    low = nz_band(rng, 0.38, 150.0, 520.0) * swell_env(n_samp(0.38), 0.14, 1.0, 0.1)
    y = mix_parts([(0.0, whis, 0.42), (0.0, air, 0.6), (0.0, low, 0.5), (0.2, wet, 0.62)])
    return limit(y, 0.44, fout=0.05)


@sfx("atk_twin_ashes", "Twin Ashes dual daggers: two rapid, light slashes.")
def _atk_twin_ashes(rng):
    def slash(seed):
        n = n_samp(0.15)
        s = sfx_bp(noise(rng, 0.15), 1800.0, 7500.0, 2, 2, peaks=[(3900.0, 7.0, 0.4)]) * swell_env(n, 0.028, 0.8, 0.035)
        sh = metal_hit(rng, 3100.0 + seed * 240.0, [1.0, 1.55, 2.25], [0.045, 0.032, 0.024], dur=0.14, noise_amt=0.2)
        return mix_parts([(0.0, s, 0.9), (0.012, sh, 0.3)])
    y = mix_parts([(0.0, slash(0), 1.0), (0.095, slash(1), 0.85)])
    return limit(y, 0.27, fout=0.03)


@sfx("atk_iron_verdict", "Iron Verdict warhammer swing: heavy whoosh with a low metallic hum.")
def _atk_iron_verdict(rng):
    n = n_samp(0.38)
    low = sfx_bp(noise(rng, 0.38), 130.0, 900.0, 2, 2, peaks=[(320.0, 6.0, 0.5)]) * swell_env(n, 0.11, 0.9, 0.1)
    ring = metal_hit(rng, 248.0, [1.0, 1.52, 2.04, 2.92, 3.8], [0.17, 0.14, 0.11, 0.08, 0.06], dur=0.36, noise_amt=0.15, drive=1.2)
    th = thump(125.0, 52.0, 0.26, 0.07, drive=1.6)
    whine, _ = chirp(420.0, 240.0, 0.3, "sine", 0.9)
    whine *= swell_env(len(whine), 0.1, 1.0, 0.08)
    y = mix_parts([(0.0, low, 0.95), (0.05, ring, 0.36), (0.06, th, 0.6), (0.0, whine, 0.2)])
    y = add_reverb(y, rng, dur=0.6, decay=0.18, wet=0.14, lp=4500.0)
    return limit(y, 0.4, fout=0.045, drive=1.3)


@sfx("atk_storm_pike", "Storm Pike thrust: fast air rip with an electric crackle.")
def _atk_storm_pike(rng):
    n = n_samp(0.22)
    rip = sfx_bp(noise(rng, 0.22), 1300.0, 7000.0, 2, 2, peaks=[(3800.0, 8.0, 0.45)]) * swell_env(n, 0.035, 0.7, 0.035)
    zap, _ = chirp(2700.0, 640.0, 0.16, "saw", 0.6, fmax=6500.0)
    zap *= ping_env(len(zap), 0.002, 0.03) * (0.55 + 0.45 * np.sign(np.sin(TWO_PI * 64.0 * tt(0.16))))
    zap = sfx_bp(zap, 400.0, 6000.0)
    poke = thump(220.0, 110.0, 0.1, 0.028, drive=1.5)
    y = mix_parts([(0.0, rip, 0.9), (0.01, zap, 0.42), (0.02, poke, 0.45)])
    return limit(y, 0.23, fout=0.03, drive=1.3)


@sfx("atk_hollow_claws", "Hollow Claws rake: three jagged, rasping swipes.")
def _atk_hollow_claws(rng):
    parts = []
    for i in range(3):
        n = n_samp(0.13)
        sc = sfx_bp(noise(rng, 0.13), 2000.0 + i * 350.0, 7500.0, 2, 2, peaks=[(3300.0 + i * 500.0, 8.0, 0.35)])
        sc *= swell_env(n, 0.022, 0.6, 0.032)
        grit = nz_burst(rng, 0.08, 900.0, 2600.0, 0.02)
        parts.append((i * 0.058, mix_parts([(0.0, sc, 0.9), (0.0, grit, 0.25)]), 1.0 - 0.14 * i))
    return limit(mix_parts(parts), 0.27, fout=0.03, drive=1.3)


@sfx("atk_bonecrusher", "Bonecrusher club swing: dull whoosh ending in a bony clack.")
def _atk_bonecrusher(rng):
    n = n_samp(0.32)
    low = sfx_bp(noise(rng, 0.32), 120.0, 700.0, 2, 2) * swell_env(n, 0.09, 0.9, 0.085)
    th = thump(118.0, 54.0, 0.26, 0.07, drop_tau=0.035, drive=1.7)
    clack = metal_hit(rng, 760.0, [1.0, 1.34, 1.92, 2.8], [0.055, 0.045, 0.035, 0.026], dur=0.2, noise_amt=0.4, noise_hi=4500.0, drive=1.4)
    crunch = nz_burst(rng, 0.12, 350.0, 2200.0, 0.03)
    y = mix_parts([(0.0, low, 0.85), (0.06, th, 0.9), (0.07, clack, 0.42), (0.07, crunch, 0.4)])
    return limit(y, 0.33, fout=0.04, drive=1.35)


@sfx("atk_moonblade", "Moonblade slash: clear singing steel ring over an airy cut.")
def _atk_moonblade(rng):
    n = n_samp(0.34)
    air = sfx_bp(noise(rng, 0.34), 1400.0, 6000.0, 2, 2, peaks=[(3000.0, 6.0, 0.4)]) * swell_env(n, 0.05, 0.7, 0.06)
    ring = metal_hit(rng, 1660.0, [1.0, 2.0, 2.99, 4.1], [0.2, 0.15, 0.11, 0.08], dur=0.34, noise_amt=0.1)
    sing, _ = chirp(2500.0, 3300.0, 0.18, "sine", 0.8)
    sing *= ping_env(len(sing), 0.01, 0.07)
    y = mix_parts([(0.0, air, 0.65), (0.015, ring, 0.5), (0.02, sing, 0.3)])
    y = add_reverb(y, rng, dur=0.7, decay=0.2, wet=0.2, lp=7500.0)
    return limit(y, 0.36, fout=0.04)


@sfx("atk_chainfang", "Chainfang flail: rattling chain links and a whipping swing.")
def _atk_chainfang(rng):
    n = n_samp(0.38)
    whip = sfx_bp(noise(rng, 0.38), 350.0, 3200.0, 2, 2, peaks=[(1300.0, 6.0, 0.5)]) * swell_env(n, 0.13, 0.8, 0.09)
    parts = [(0.0, whip, 0.72)]
    for i in range(6):
        f = rng.uniform(1000.0, 2900.0)
        cl = metal_hit(rng, f, [1.0, 1.48, 2.21, 3.05], [0.045, 0.035, 0.028, 0.02], dur=0.13, noise_amt=0.5, noise_hi=7000.0)
        parts.append((0.01 + i * 0.052 + rng.uniform(0.0, 0.008), cl, 0.55 - 0.04 * i))
    y = mix_parts(parts)
    y = add_reverb(y, rng, dur=0.5, decay=0.14, wet=0.14, lp=6000.0)
    return limit(y, 0.4, fout=0.04)


@sfx("atk_ashen_bow", "Ashen Bow shot: string twang, zipping arrow and airy release.")
def _atk_ashen_bow(rng):
    tw = pluck_note(n2m("D3"), 0.06, rng, decay=0.35, damp=3.4, bright=1.2, K=18, tail=0.2, click=0.3)
    n = n_samp(0.28)
    zip_, _ = chirp(1250.0, 380.0, 0.24, "sine", 0.75)
    zip_ *= swell_env(len(zip_), 0.035, 0.8, 0.06)
    air = nz_band(rng, 0.28, 1600.0, 6200.0) * swell_env(n, 0.04, 0.7, 0.07)
    y = mix_parts([(0.0, tw, 0.85), (0.0, zip_, 0.3), (0.0, air, 0.42)])
    return limit(y, 0.3, fout=0.03)


@sfx("atk_repeater_crossbow", "Repeater crossbow: mechanical clack, thunk and short bolt zip.")
def _atk_repeater_crossbow(rng):
    clack = metal_hit(rng, 540.0, [1.0, 1.61, 2.37, 3.2], [0.03, 0.024, 0.018, 0.014], dur=0.12, noise_amt=0.9, noise_hi=5000.0, drive=1.5)
    nz = nz_burst(rng, 0.05, 1200.0, 4200.0, 0.008)
    th = thump(175.0, 84.0, 0.12, 0.03, drive=1.5)
    click2 = metal_hit(rng, 1900.0, [1.0, 1.7], [0.016, 0.012], dur=0.06, noise_amt=0.6, noise_hi=7000.0)
    zipp, _ = chirp(1700.0, 520.0, 0.12, "sine", 0.8)
    zipp *= swell_env(len(zipp), 0.025, 0.8, 0.035)
    y = mix_parts([(0.0, clack, 0.7), (0.0, nz, 0.6), (0.048, click2, 0.5), (0.05, th, 0.75), (0.05, zipp, 0.32)])
    return limit(y, 0.24, fout=0.03, drive=1.35)


@sfx("atk_soul_cannon", "Soul Cannon: massive thump, noise blast and ghostly wail.")
def _atk_soul_cannon(rng):
    th = thump(96.0, 33.0, 0.45, 0.12, drop_tau=0.045, drive=2.2)
    blast = nz_band(rng, 0.4, 80.0, 1900.0) * ping_env(n_samp(0.4), 0.004, 0.06, curve=0.8)
    n = n_samp(0.5)
    wail, _ = chirp(700.0, 250.0, 0.5, "sine", 0.9)
    wail *= swell_env(n, 0.1, 0.8, 0.14) * (1.0 + 0.3 * np.sin(TWO_PI * 17.0 * tt(0.5)))
    wail = sfx_bp(wail, 180.0, 2600.0, 2, 2, peaks=[(700.0, 6.0, 0.5)])
    sp = sparkle(rng, [n2m("D5"), n2m("A5")], spacing=0.04, decay=0.25, tail=0.4, part_set="crystal")
    y = mix_parts([(0.0, th, 1.0), (0.0, blast, 0.75), (0.03, wail, 0.3), (0.08, sp, 0.22)])
    y = add_reverb(y, rng, dur=0.9, decay=0.26, wet=0.2, lp=3600.0, hp=90.0)
    return limit(y, 0.54, fout=0.06, drive=1.45)


@sfx("atk_throwing_blades", "Throwing blades: spinning metallic flutter and whir.")
def _atk_throwing_blades(rng):
    n = n_samp(0.26)
    t = np.arange(n) / SR
    am = 0.55 + 0.45 * np.sin(TWO_PI * 47.0 * t)
    ring = metal_hit(rng, 3650.0, [1.0, 1.61, 2.44, 3.3], [0.11, 0.085, 0.06, 0.045], dur=0.26, noise_amt=0.0)
    ring *= am * (0.5 + 0.5 * np.exp(-t / 0.16))
    whir = nz_band(rng, 0.26, 3000.0, 7500.0) * swell_env(n, 0.05, 0.8, 0.075) * (0.6 + 0.4 * np.sin(TWO_PI * 47.0 * t + 0.5))
    y = mix_parts([(0.0, ring, 0.5), (0.0, whir, 0.6)])
    return limit(y, 0.28, fout=0.03)


@sfx("atk_flame_launcher", "Flame launcher: roaring fire burst with crackles.")
def _atk_flame_launcher(rng):
    n = n_samp(0.46)
    t = np.arange(n) / SR
    roar = sfx_bp(noise(rng, 0.46), 140.0, 2100.0, 2, 2, peaks=[(360.0, 8.0, 0.55)]) * swell_env(n, 0.06, 0.6, 0.13)
    roar *= 0.68 + 0.32 * np.sin(TWO_PI * 21.0 * t + 0.7 * np.sin(TWO_PI * 6.0 * t))
    parts = [(0.0, roar, 0.95)]
    for _ in range(9):
        b = nz_burst(rng, 0.035, 1800.0, 6000.0, rng.uniform(0.004, 0.01))
        parts.append((rng.uniform(0.01, 0.36), b, rng.uniform(0.3, 0.6)))
    low = np.sin(TWO_PI * 62.0 * t) * swell_env(n, 0.08, 0.8, 0.1)
    parts.append((0.0, low, 0.35))
    return limit(mix_parts(parts), 0.48, fout=0.06, drive=1.3)


@sfx("atk_frost_needle", "Frost needle: bright icy tink with a fast zipping hiss.")
def _atk_frost_needle(rng):
    tink = bell_note(n2m("C7"), 0.03, rng, decay=0.3, bright=1.0, part_set="crystal", tail=0.22, strike=0.14, fmax=12500.0)
    zipp, _ = chirp(1700.0, 5200.0, 0.14, "sine", 0.8)
    zipp *= swell_env(len(zipp), 0.03, 0.8, 0.035)
    hiss = nz_burst(rng, 0.18, 4200.0, 9500.0, 0.045, attack=0.006)
    y = mix_parts([(0.0, tink, 0.8), (0.0, zipp, 0.36), (0.02, hiss, 0.32)])
    return limit(y, 0.23, fout=0.03)


@sfx("atk_phantom_daggers", "Phantom daggers: eerie reversed whoosh and two ghostly shings.")
def _atk_phantom_daggers(rng):
    n = n_samp(0.3)
    rev = nz_band(rng, 0.3, 1100.0, 5200.0) * swell_env(n, 0.085, 1.8, 0.035)
    sh1 = metal_hit(rng, 2050.0, [1.0, 1.49, 2.2], [0.12, 0.09, 0.065], dur=0.26, noise_amt=0.15)
    sh2 = metal_hit(rng, 2380.0, [1.0, 1.58, 2.31], [0.1, 0.08, 0.06], dur=0.24, noise_amt=0.15)
    y = mix_parts([(0.0, rev, 0.62), (0.085, sh1, 0.4), (0.12, sh2, 0.36)])
    y = add_reverb(y, rng, dur=0.7, decay=0.2, wet=0.26, lp=7000.0)
    return limit(y, 0.32, fout=0.04)


@sfx("atk_void_staff", "Void staff: dark sub swell with a downward pitch drop.")
def _atk_void_staff(rng):
    n = n_samp(0.52)
    t = np.arange(n) / SR
    env = swell_env(n, 0.2, 1.2, 0.13)
    f = 112.0 * np.exp(-t / 0.34) + 46.0
    ph = TWO_PI * np.cumsum(f) / SR
    tone = np.sin(ph) + 0.45 * np.sin(1.5 * ph + 0.3) + 0.28 * np.sin(2.02 * ph + 0.9) + 0.18 * np.sin(2.97 * ph)
    tone = np.tanh(tone * 1.6) / np.tanh(1.6)
    air = sfx_bp(noise(rng, 0.52), 140.0, 1600.0, 2, 2) * swell_env(n, 0.24, 2.0, 0.1)
    hi = nz_band(rng, 0.52, 1600.0, 5200.0) * swell_env(n, 0.12, 2.2, 0.08)
    y = mix_parts([(0.0, tone * env, 0.62), (0.0, air, 0.42), (0.0, hi, 0.16)])
    y = add_reverb(y, rng, dur=1.0, decay=0.3, wet=0.28, lp=3200.0, hp=80.0)
    return limit(y, 0.56, fout=0.06)


@sfx("atk_ember_wand", "Ember wand: bright ember pop, crackle and a tiny sparkle.")
def _atk_ember_wand(rng):
    pop = thump(210.0, 82.0, 0.1, 0.026, drive=1.5)
    cr = nz_burst(rng, 0.08, 1500.0, 5500.0, 0.02)
    parts = [(0.0, pop, 0.75), (0.0, cr, 0.5)]
    for _ in range(5):
        parts.append((rng.uniform(0.03, 0.16), nz_burst(rng, 0.03, 2200.0, 6500.0, 0.006), rng.uniform(0.25, 0.45)))
    fizz, _ = chirp(1900.0, 4200.0, 0.14, "sine", 0.9)
    fizz *= swell_env(len(fizz), 0.05, 0.8, 0.04)
    sp = bell_note(n2m("F7"), 0.02, rng, decay=0.2, bright=1.0, part_set="crystal", tail=0.2, strike=0.05)
    parts += [(0.03, fizz, 0.28), (0.08, sp, 0.28)]
    return limit(mix_parts(parts), 0.26, fout=0.03)


@sfx("atk_frost_orb", "Frost orb cast: glassy chord tinkle over cold air.")
def _atk_frost_orb(rng):
    ch = sparkle(rng, [n2m("E6"), n2m("B6"), n2m("E7"), n2m("G7")], spacing=0.035, decay=0.32, tail=0.4, part_set="crystal")
    n = n_samp(0.44)
    air = nz_band(rng, 0.44, 3200.0, 9000.0) * swell_env(n, 0.09, 1.0, 0.13)
    cold, _ = chirp(1200.0, 2600.0, 0.3, "sine", 1.0)
    cold *= swell_env(len(cold), 0.1, 1.2, 0.09)
    y = mix_parts([(0.0, ch, 0.62), (0.0, air, 0.32), (0.0, cold, 0.24)])
    y = add_reverb(y, rng, dur=0.9, decay=0.26, wet=0.26, lp=7800.0, hp=300.0)
    return limit(y, 0.48, fout=0.05)


@sfx("atk_storm_grimoire", "Storm grimoire: electric zap with crackling static and page rustle.")
def _atk_storm_grimoire(rng):
    zap, _ = chirp(2800.0, 220.0, 0.3, "saw", 0.55, fmax=7000.0)
    zap *= ping_env(len(zap), 0.002, 0.055) * (0.55 + 0.45 * np.sign(np.sin(TWO_PI * 66.0 * tt(0.3))))
    zap = sfx_bp(zap, 280.0, 6200.0)
    crack = nz_burst(rng, 0.1, 1500.0, 7500.0, 0.018, attack=0.0008)
    n = n_samp(0.34)
    rustle = sfx_bp(noise(rng, 0.34), 1700.0, 5200.0, 2, 2) * swell_env(n, 0.06, 0.8, 0.08) * (0.6 + 0.4 * np.sin(TWO_PI * 39.0 * tt(0.34)))
    th = thump(120.0, 50.0, 0.25, 0.07, drive=1.5)
    y = mix_parts([(0.0, zap, 0.62), (0.0, crack, 0.7), (0.0, rustle, 0.3), (0.04, th, 0.5)])
    y = add_reverb(y, rng, dur=0.7, decay=0.2, wet=0.2, lp=5200.0)
    return limit(y, 0.38, fout=0.04, drive=1.35)


@sfx("atk_blood_sigil", "Blood sigil: wet squelch and a dissonant low throb.")
def _atk_blood_sigil(rng):
    n = n_samp(0.46)
    t = np.arange(n) / SR
    env = swell_env(n, 0.12, 0.8, 0.14)
    f = 96.0 + 14.0 * np.sin(TWO_PI * 2.2 * t)
    ph = TWO_PI * np.cumsum(f) / SR
    throb = (np.sin(ph) + 0.55 * np.sin(1.5 * ph + 0.4) + 0.35 * np.sin(1.06 * ph)) * env
    throb *= 0.75 + 0.25 * np.sin(TWO_PI * 11.0 * t)
    wet = sfx_bp(noise(rng, 0.46), 240.0, 1300.0, 2, 2, peaks=[(520.0, 8.0, 0.5)])
    wet *= np.maximum(0.0, np.sin(TWO_PI * 8.5 * t)) ** 0.5 * np.exp(-t / 0.22) * 2.2
    hiss = nz_band(rng, 0.3, 1500.0, 4200.0) * swell_env(n_samp(0.3), 0.05, 0.8, 0.07)
    y = mix_parts([(0.0, throb, 0.6), (0.0, wet, 0.55), (0.04, hiss, 0.16)])
    y = add_reverb(y, rng, dur=0.8, decay=0.24, wet=0.2, lp=3000.0, hp=80.0)
    return limit(y, 0.48, fout=0.05, drive=1.35)


@sfx("atk_duskrend", "Duskrend greatsword: dark sweeping slash with a resonant ring.")
def _atk_duskrend(rng):
    n = n_samp(0.4)
    whoosh = sfx_bp(noise(rng, 0.4), 200.0, 3600.0, 2, 2, peaks=[(700.0, 7.0, 0.55), (1900.0, 5.0, 0.4)])
    whoosh *= swell_env(n, 0.09, 0.85, 0.12)
    dark, _ = chirp(540.0, 128.0, 0.38, "saw", 0.85, fmax=3500.0)
    dark *= swell_env(len(dark), 0.08, 0.9, 0.1)
    dark = sfx_bp(np.tanh(dark * 1.5) / np.tanh(1.5), 90.0, 2200.0)
    ring = metal_hit(rng, 880.0, [1.0, 1.52, 2.27, 3.04], [0.16, 0.12, 0.09, 0.07], dur=0.36, noise_amt=0.1)
    th = thump(105.0, 46.0, 0.3, 0.085, drive=1.6)
    y = mix_parts([(0.0, whoosh, 0.8), (0.0, dark, 0.42), (0.06, ring, 0.34), (0.08, th, 0.55)])
    y = add_reverb(y, rng, dur=0.8, decay=0.22, wet=0.18, lp=4500.0)
    return limit(y, 0.42, fout=0.05, drive=1.35)


@sfx("atk_cinder_javelin", "Cinder javelin: fast fiery whoosh with a throwing zip.")
def _atk_cinder_javelin(rng):
    n = n_samp(0.36)
    t = np.arange(n) / SR
    whoosh = sfx_bp(noise(rng, 0.36), 300.0, 3800.0, 2, 2, peaks=[(1200.0, 7.0, 0.5)]) * swell_env(n, 0.045, 0.75, 0.085)
    whoosh *= 0.7 + 0.3 * np.sin(TWO_PI * 26.0 * t + 0.6 * np.sin(TWO_PI * 7.0 * t))
    zip_, _ = chirp(480.0, 1650.0, 0.2, "tri", 0.8)
    zip_ *= ping_env(len(zip_), 0.01, 0.07)
    th = thump(130.0, 56.0, 0.24, 0.065, drive=1.6)
    parts = [(0.0, whoosh, 0.9), (0.0, zip_, 0.3), (0.05, th, 0.55)]
    for _ in range(5):
        parts.append((rng.uniform(0.02, 0.26), nz_burst(rng, 0.03, 2000.0, 6000.0, 0.006), rng.uniform(0.22, 0.42)))
    return limit(mix_parts(parts), 0.38, fout=0.045, drive=1.3)


@sfx("atk_wraith_bell", "Wraith bell strike: resonant gong-bell with spectral whoosh.")
def _atk_wraith_bell(rng):
    gong = bell_note(n2m("A4"), 0.4, rng, decay=1.1, bright=0.9, part_set="gong", tail=0.7, strike=0.12)
    n = n_samp(0.52)
    wh = sfx_bp(noise(rng, 0.52), 500.0, 4200.0, 2, 2, peaks=[(1500.0, 6.0, 0.5)]) * swell_env(n, 0.08, 0.9, 0.14)
    th = thump(110.0, 48.0, 0.3, 0.085, drop_tau=0.04, drive=1.5)
    hi = bell_note(n2m("A6"), 0.05, rng, decay=0.5, bright=0.9, part_set="crystal", tail=0.5, strike=0.04)
    y = mix_parts([(0.0, gong, 0.95), (0.0, wh, 0.36), (0.0, th, 0.5), (0.02, hi, 0.2)])
    y = add_reverb(y, rng, dur=1.2, decay=0.34, wet=0.26, lp=6000.0)
    return limit(y, 0.64, fout=0.07)
# =============================================================================
#  World / UI SFX
# =============================================================================
def _chime(rng, midis, spacing=0.05, decay=0.3, tail=0.35, part_set="celesta", bright=0.9):
    return sparkle(rng, midis, spacing=spacing, decay=decay, tail=tail, part_set=part_set, bright=bright)


@sfx("pickup", "Item pickup: light two-note rise with a soft pop.")
def _pickup(rng):
    ch = _chime(rng, [n2m("E5"), n2m("A5")], spacing=0.055, decay=0.24, tail=0.26, part_set="celesta")
    pop = thump(240.0, 120.0, 0.08, 0.022, drive=1.2)
    y = mix_parts([(0.0, ch, 0.85), (0.0, pop, 0.32)])
    return limit(y, 0.24, fout=0.03)


@sfx("soul", "Soul collected: breathy rising whisper with a faint ethereal bell.")
def _soul(rng):
    n = n_samp(0.4)
    air = sfx_bp(noise(rng, 0.4), 600.0, 3200.0, 2, 2, peaks=[(1500.0, 8.0, 0.5)]) * swell_env(n, 0.16, 1.2, 0.09)
    tone, _ = chirp(330.0, 760.0, 0.34, "sine", 1.2)
    tone *= swell_env(len(tone), 0.14, 1.1, 0.07) * (1.0 + 0.2 * np.sin(TWO_PI * 13.0 * tt(0.34)))
    b = bell_note(n2m("D6"), 0.1, rng, decay=0.3, bright=0.85, part_set="crystal", tail=0.34, strike=0.05)
    y = mix_parts([(0.0, air, 0.42), (0.0, tone, 0.42), (0.08, b, 0.4)])
    y = add_reverb(y, rng, dur=0.8, decay=0.24, wet=0.3, lp=5500.0)
    return limit(y, 0.44, fout=0.05)


@sfx("chest_open", "Chest opening: creaking hinge, latch clunk and reward shimmer.")
def _chest_open(rng):
    n = n_samp(0.26)
    t = np.arange(n) / SR
    freq = 240.0 + 190.0 * (t / 0.26) ** 0.7 + 18.0 * np.sin(TWO_PI * 24.0 * t)
    ph = TWO_PI * np.cumsum(freq) / SR
    creak = (np.sign(np.sin(ph)) * 0.4 + np.sin(4.7 * ph) * 0.3)
    creak = sfx_bp(creak, 380.0, 2600.0, 2, 2, peaks=[(900.0, 9.0, 0.4), (1700.0, 6.0, 0.35)])
    creak *= (0.4 + 0.6 * np.abs(np.sin(TWO_PI * 19.0 * t))) * np.sin(np.pi * np.clip(t / 0.26, 0.0, 1.0)) ** 0.5
    latch = thump(175.0, 75.0, 0.14, 0.035, drive=1.5)
    clack = metal_hit(rng, 720.0, [1.0, 1.6, 2.3], [0.04, 0.03, 0.022], dur=0.14, noise_amt=0.6, noise_hi=5000.0)
    ch = sparkle(rng, [n2m("A5"), n2m("C#6"), n2m("E6"), n2m("A6")], spacing=0.055, decay=0.4, tail=0.5, part_set="celesta")
    y = mix_parts([(0.0, creak, 0.5), (0.2, latch, 0.75), (0.21, clack, 0.42), (0.28, ch, 0.72)])
    y = add_reverb(y, rng, dur=1.0, decay=0.28, wet=0.24, lp=6000.0)
    return limit(y, 0.78, fout=0.07)


@sfx("lore", "Lore discovered: parchment rustle and a soft mysterious bell.")
def _lore(rng):
    n = n_samp(0.3)
    t = np.arange(n) / SR
    rustle = nz_band(rng, 0.3, 1600.0, 5600.0) * swell_env(n, 0.08, 0.7, 0.09) * (0.5 + 0.5 * np.sin(TWO_PI * 31.0 * t) ** 2)
    b = bell_note(n2m("E4"), 0.4, rng, decay=0.9, bright=0.75, part_set="celesta", tail=0.6, strike=0.07)
    b2 = bell_note(n2m("B4"), 0.3, rng, decay=0.7, bright=0.7, part_set="celesta", tail=0.5, strike=0.05)
    y = mix_parts([(0.0, rustle, 0.4), (0.12, b, 0.72), (0.2, b2, 0.42)])
    y = add_reverb(y, rng, dur=1.0, decay=0.3, wet=0.26, lp=5200.0)
    return limit(y, 0.65, fout=0.07)


@sfx("checkpoint", "Checkpoint lit: warm deep bell with a soft rising pad shimmer.")
def _checkpoint(rng):
    b = bell_note(n2m("D4"), 0.9, rng, decay=1.8, bright=0.85, part_set="bell", tail=0.7, strike=0.12)
    b2 = bell_note(n2m("A4"), 0.6, rng, decay=1.2, bright=0.8, part_set="bell", tail=0.6, strike=0.08)
    n = n_samp(1.0)
    pad = (np.sin(TWO_PI * 146.8 * tt(1.0)) + 0.6 * np.sin(TWO_PI * 220.0 * tt(1.0)) + 0.35 * np.sin(TWO_PI * 293.7 * tt(1.0)))
    pad *= swell_env(n, 0.4, 1.1, 0.25)
    sp = sparkle(rng, [n2m("D6"), n2m("A6"), n2m("D7")], spacing=0.09, decay=0.45, tail=0.5, part_set="crystal")
    y = mix_parts([(0.0, b, 0.85), (0.08, b2, 0.42), (0.0, pad, 0.22), (0.3, sp, 0.3)])
    y = add_reverb(y, rng, dur=1.5, decay=0.45, wet=0.28, lp=5500.0)
    return limit(y, 1.1, fout=0.1)


@sfx("portal", "Portal opens: swirling whoosh rising into an airy choral shimmer.")
def _portal(rng):
    n = n_samp(1.15)
    t = np.arange(n) / SR
    sw = np.zeros(n)
    for lo, hi, g in [(180.0, 700.0, 0.8), (600.0, 1900.0, 0.55), (1500.0, 4800.0, 0.4)]:
        sw += nz_band(rng, 1.15, lo, hi) * g * swell_env(n, 0.55, 1.3, 0.22) * (0.7 + 0.3 * np.sin(TWO_PI * 3.7 * t))
    tone = np.zeros(n)
    for i, (f0, f1) in enumerate([(146.8, 293.7), (220.0, 440.0), (293.7, 587.3)]):
        f = f0 * (f1 / f0) ** np.clip(t / 0.9, 0.0, 1.0)
        ph = TWO_PI * np.cumsum(f) / SR + i * 0.9
        tone += np.sin(ph + 0.4 * np.sin(2 * ph + i)) * (0.8 if i < 2 else 0.45)
    tone *= swell_env(n, 0.6, 1.2, 0.2)
    sp = sparkle(rng, [n2m("D6"), n2m("A6"), n2m("F7")], spacing=0.07, decay=0.4, tail=0.45, part_set="crystal")
    y = mix_parts([(0.0, sw, 0.7), (0.0, tone, 0.28), (0.5, sp, 0.34)])
    y = add_reverb(y, rng, dur=1.4, decay=0.42, wet=0.3, lp=5500.0)
    return limit(y, 1.2, fout=0.1)


@sfx("gate", "Heavy gate: stone grinding rumble ending in a metal lock clunk.")
def _gate(rng):
    n = n_samp(0.8)
    t = np.arange(n) / SR
    grind = sfx_bp(noise(rng, 0.8), 50.0, 560.0, 2, 2, peaks=[(130.0, 8.0, 0.5), (300.0, 5.0, 0.4)])
    grind *= (0.55 + 0.45 * np.sin(TWO_PI * 9.0 * t + 0.6 * np.sin(TWO_PI * 2.2 * t))) * swell_env(n, 0.46, 0.9, 0.12)
    sub = np.sin(TWO_PI * np.cumsum(52.0 - 8.0 * t / 0.8) / SR) * swell_env(n, 0.5, 1.0, 0.12)
    clunk = thump(120.0, 48.0, 0.36, 0.09, drop_tau=0.035, drive=2.0)
    cl = metal_hit(rng, 310.0, [1.0, 1.51, 2.27, 3.06], [0.13, 0.1, 0.075, 0.055], dur=0.34, noise_amt=0.5, noise_hi=3800.0, drive=1.4)
    nz = nz_burst(rng, 0.12, 500.0, 2600.0, 0.028)
    y = mix_parts([(0.0, grind, 0.9), (0.0, sub, 0.45), (0.6, clunk, 0.95), (0.6, cl, 0.36), (0.6, nz, 0.34)])
    y = add_reverb(y, rng, dur=1.0, decay=0.26, wet=0.18, lp=3600.0, hp=80.0)
    return limit(y, 1.0, fout=0.08, drive=1.4)


@sfx("reward", "Reward granted: bright rising arpeggio with shimmer.")
def _reward(rng):
    ch = sparkle(rng, [n2m("D5"), n2m("F#5"), n2m("A5"), n2m("D6"), n2m("F#6")], spacing=0.06, decay=0.42, tail=0.5, part_set="celesta")
    n = n_samp(0.5)
    pad = (np.sin(TWO_PI * 293.7 * tt(0.5)) + 0.6 * np.sin(TWO_PI * 440.0 * tt(0.5))) * swell_env(n, 0.2, 1.2, 0.16)
    hp_air = nz_band(rng, 0.5, 3000.0, 8000.0) * swell_env(n_samp(0.5), 0.18, 1.3, 0.14)
    y = mix_parts([(0.0, ch, 0.85), (0.0, pad, 0.2), (0.0, hp_air, 0.14)])
    y = add_reverb(y, rng, dur=1.1, decay=0.3, wet=0.26, lp=6500.0)
    return limit(y, 0.9, fout=0.08)


@sfx("skin", "Skin equipped: cloth swish with a soft chime.")
def _skin(rng):
    n = n_samp(0.3)
    cloth = sfx_bp(noise(rng, 0.3), 380.0, 2600.0, 2, 2, peaks=[(900.0, 6.0, 0.5)]) * swell_env(n, 0.09, 0.8, 0.09)
    snap = nz_burst(rng, 0.05, 700.0, 2200.0, 0.012)
    ch = _chime(rng, [n2m("A5"), n2m("E6")], spacing=0.06, decay=0.28, tail=0.3, part_set="celesta")
    y = mix_parts([(0.0, cloth, 0.8), (0.11, snap, 0.3), (0.13, ch, 0.55)])
    return limit(y, 0.45, fout=0.05)


@sfx("ui_move", "Menu cursor move: tiny soft tick.")
def _ui_move(rng):
    n = n_samp(0.08)
    tick = np.sin(TWO_PI * 1250.0 * tt(0.08)) * ping_env(n, 0.002, 0.011)
    y = mix_parts([(0.0, tick, 1.0), (0.0, nz_burst(rng, 0.03, 1500.0, 4200.0, 0.006), 0.5)])
    return limit(y, 0.08, fout=0.012)


@sfx("ui_confirm", "Menu confirm: soft two-tone rising chime.")
def _ui_confirm(rng):
    a = np.sin(TWO_PI * 880.0 * tt(0.16)) * ping_env(n_samp(0.16), 0.004, 0.06)
    b = np.sin(TWO_PI * 1318.5 * tt(0.14)) * ping_env(n_samp(0.14), 0.004, 0.055)
    a = a + 0.3 * np.sin(TWO_PI * 1760.0 * tt(0.16)) * ping_env(n_samp(0.16), 0.003, 0.035)
    y = mix_parts([(0.0, a, 0.75), (0.055, b, 0.75)])
    return limit(y, 0.2, fout=0.025)


@sfx("ui_back", "Menu back: soft lower blip.")
def _ui_back(rng):
    a = np.sin(TWO_PI * 740.0 * tt(0.12)) * ping_env(n_samp(0.12), 0.004, 0.04)
    b = np.sin(TWO_PI * 494.0 * tt(0.12)) * ping_env(n_samp(0.12), 0.004, 0.045)
    y = mix_parts([(0.0, a, 0.7), (0.04, b, 0.75)])
    return limit(y, 0.15, fout=0.02)


@sfx("purchase", "Purchase: coin clink, second clink and a cheerful chime.")
def _purchase(rng):
    c1 = metal_hit(rng, 3100.0, [1.0, 1.47, 2.13], [0.06, 0.04, 0.03], dur=0.16, noise_amt=0.2)
    c2 = metal_hit(rng, 3550.0, [1.0, 1.52, 2.23], [0.055, 0.038, 0.028], dur=0.15, noise_amt=0.2)
    ch = _chime(rng, [n2m("E5"), n2m("B5")], spacing=0.055, decay=0.26, tail=0.3, part_set="celesta")
    y = mix_parts([(0.0, c1, 0.6), (0.075, c2, 0.52), (0.14, ch, 0.68)])
    return limit(y, 0.38, fout=0.04)


@sfx("denied", "Action denied: low double buzz.")
def _denied(rng):
    n = n_samp(0.1)
    def bz(f0, f1):
        w, _ = chirp(f0, f1, 0.1, "square", 0.9, fmax=2200.0)
        w *= ping_env(n, 0.004, 0.045)
        return sfx_bp(w, 180.0, 1200.0)
    a = bz(118.0, 104.0)
    b = bz(112.0, 96.0)
    y = mix_parts([(0.0, a, 0.8), (0.105, b, 0.8)])
    return limit(y, 0.24, fout=0.03, drive=1.3)


@sfx("equip", "Equip weapon: leather creak, metal click and short steel ring.")
def _equip(rng):
    n = n_samp(0.18)
    creak = nz_band(rng, 0.18, 300.0, 1600.0) * swell_env(n, 0.07, 0.7, 0.06)
    click = metal_hit(rng, 880.0, [1.0, 1.64, 2.4], [0.025, 0.02, 0.014], dur=0.1, noise_amt=0.8, noise_hi=5500.0)
    ring = metal_hit(rng, 1980.0, [1.0, 1.51, 2.29, 3.05], [0.13, 0.1, 0.075, 0.05], dur=0.32, noise_amt=0.15)
    th = thump(160.0, 80.0, 0.1, 0.03, drive=1.4)
    y = mix_parts([(0.0, creak, 0.42), (0.08, click, 0.6), (0.085, ring, 0.4), (0.085, th, 0.5)])
    y = add_reverb(y, rng, dur=0.6, decay=0.16, wet=0.16, lp=6500.0)
    return limit(y, 0.38, fout=0.04)


@sfx("quest", "Quest updated: scroll unfurl and a short bright bell motif.")
def _quest(rng):
    n = n_samp(0.36)
    t = np.arange(n) / SR
    unfurl = nz_band(rng, 0.36, 1500.0, 5200.0) * swell_env(n, 0.1, 0.7, 0.1) * (0.55 + 0.45 * np.sin(TWO_PI * 27.0 * t) ** 2)
    ch = sparkle(rng, [n2m("A5"), n2m("C#6"), n2m("E6")], spacing=0.07, decay=0.4, tail=0.5, part_set="celesta")
    b = bell_note(n2m("A4"), 0.3, rng, decay=0.8, bright=0.8, part_set="bell", tail=0.55, strike=0.07)
    y = mix_parts([(0.0, unfurl, 0.35), (0.1, b, 0.55), (0.12, ch, 0.7)])
    y = add_reverb(y, rng, dur=1.1, decay=0.3, wet=0.26, lp=6000.0)
    return limit(y, 0.82, fout=0.07)


@sfx("ending", "Ending fanfare: warm swelling D major chord, bells and shimmering choir.")
def _ending(rng):
    dur = 1.6
    # warm chord swell
    chord = np.zeros(n_samp(dur))
    for i, (m, g) in enumerate([(50, 0.9), (57, 0.8), (62, 0.8), (66, 0.7), (69, 0.65), (74, 0.5), (78, 0.36)]):
        f = mtof(m)
        n = n_samp(dur)
        t = np.arange(n) / SR
        for det in (-4.0, 0.0, 4.0):
            fd = f * 2.0 ** (det / 1200.0)
            w = np.zeros(n)
            for k in range(1, min(9, int(4200 / max(f, 1.0))) + 1):
                w += (1.0 / k ** 1.25) * np.sin(TWO_PI * k * fd * t + i * 0.7 + det * 0.1)
            chord += g * w / 3.0
    chord = sfx_bp(chord, 100.0, 3400.0, 2, 2, peaks=[(650.0, 7.0, 0.5), (1080.0, 5.0, 0.4)])
    chord *= swell_env(len(chord), 0.7, 1.0, 0.38)
    chord = np.tanh(chord * 0.9) / np.tanh(0.9)
    bells = sparkle(rng, [n2m("D5"), n2m("A5"), n2m("D6"), n2m("F#6"), n2m("A6")], spacing=0.11, decay=0.7, tail=0.9, part_set="celesta")
    big = bell_note(n2m("D4"), 0.9, rng, decay=1.8, bright=0.9, part_set="bell", tail=1.0, strike=0.14)
    sub = np.sin(TWO_PI * 73.4 * tt(dur)) * swell_env(n_samp(dur), 0.6, 1.2, 0.4)
    y = mix_parts([(0.0, chord, 0.6), (0.12, big, 0.55), (0.25, bells, 0.62), (0.0, sub, 0.3)])
    y = add_reverb(y, rng, dur=1.6, decay=0.5, wet=0.3, lp=5500.0)
    return limit(y, 1.6, fout=0.12, drive=1.15)


@sfx("open_map", "Open map: parchment unfolding rustle.")
def _open_map(rng):
    n = n_samp(0.35)
    t = np.arange(n) / SR
    y = np.zeros(n)
    for k in range(3):
        e = swell_env(n, 0.07 + k * 0.05, 0.7, 0.06)
        y += nz_band(rng, 0.35, 1200.0 + k * 450.0, 4200.0 + k * 800.0) * e * (0.8 - 0.18 * k)
    y *= 0.65 + 0.35 * np.sin(TWO_PI * 23.0 * t + 0.5 * np.sin(TWO_PI * 6.0 * t))
    return limit(y, 0.35, fout=0.05)


# =============================================================================
#  NPC voice blips (short, each with its own timbre)
# =============================================================================
def _voice_blip(rng, f0, f1, dur, kind="tri", lo=300.0, hi=2400.0, am=0.0, noise_amt=0.0, curve=0.8,
                fmax=5000.0, drive=0.0):
    n = n_samp(dur)
    t = np.arange(n) / SR
    w, _ = chirp(f0, f1, dur, kind, curve, fmax=fmax)
    w *= ping_env(n, 0.006, dur * 0.5)
    if am:
        w *= 0.62 + 0.38 * np.sin(TWO_PI * am * t)
    w = sfx_bp(w, lo, hi, 2, 2)
    if noise_amt:
        nb = nz_burst(rng, dur, lo * 1.3, hi, dur * 0.35, attack=0.004)
        w[:len(nb)] += noise_amt * nb[:len(w)]
    if drive:
        w = np.tanh(w * drive) / np.tanh(drive)
    return limit(w, dur, fout=0.014)


@sfx("voice_blacksmith", "Blacksmith voice blip: gruff low blip.")
def _voice_blacksmith(rng):
    return _voice_blip(rng, 128.0, 102.0, 0.11, "saw", lo=180.0, hi=1700.0, noise_amt=0.1, drive=1.5)


@sfx("voice_archivist", "Archivist voice blip: soft breathy mid-high blip.")
def _voice_archivist(rng):
    return _voice_blip(rng, 345.0, 320.0, 0.09, "tri", lo=450.0, hi=2800.0, noise_amt=0.28)


@sfx("voice_merchant", "Merchant voice blip: nasal quick blip.")
def _voice_merchant(rng):
    return _voice_blip(rng, 215.0, 265.0, 0.1, "square", lo=420.0, hi=2300.0, curve=0.6, drive=1.2)


@sfx("voice_bonekeeper", "Bonekeeper voice blip: dry rattling triple-click.")
def _voice_bonekeeper(rng):
    parts = []
    for i, f in enumerate((196.0, 178.0, 205.0)):
        w, _ = chirp(f, f * 0.9, 0.045, "saw", 0.9, fmax=2600.0)
        w *= ping_env(len(w), 0.003, 0.012)
        w = sfx_bp(w, 300.0, 2200.0, 2, 2)
        parts.append((i * 0.028, w, 1.0 - 0.1 * i))
    y = mix_parts(parts)
    y = add_reverb(y, rng, dur=0.3, decay=0.07, wet=0.12, lp=4500.0)
    return limit(y, 0.12, fout=0.012)


@sfx("voice_knight", "Knight voice blip: firm low-mid blip.")
def _voice_knight(rng):
    return _voice_blip(rng, 176.0, 156.0, 0.1, "tri", lo=250.0, hi=2000.0, drive=1.2)


@sfx("voice_child", "Child voice blip: bright high blip.")
def _voice_child(rng):
    return _voice_blip(rng, 520.0, 570.0, 0.085, "sine", lo=600.0, hi=3600.0, curve=0.6, noise_amt=0.08)


@sfx("voice_flame", "Flame voice blip: crackly wobbling blip.")
def _voice_flame(rng):
    return _voice_blip(rng, 268.0, 214.0, 0.1, "saw", lo=300.0, hi=2400.0, am=47.0, noise_amt=0.25, drive=1.3)


# =============================================================================
#  Boss intro / death stingers
# =============================================================================
def _low_chord(rng, midis, dur, kind="horn", attack=0.12, release=0.35, bright=0.6, detune=5.0, gain=0.6):
    n = n_samp(dur + release)
    y = np.zeros(n)
    for m in midis:
        if kind == "horn":
            s = horn_note(m, dur, rng, attack=attack, release=release, bright=bright, vib_cents=9.0, detune=detune)
        elif kind == "brass":
            s = brass_note(m, dur, rng, attack=attack, release=release, bright=bright, detune=detune)
        else:
            s = choir_note(m, dur, rng, vowel=kind, attack=attack, release=release, voices=3, detune=detune + 4.0, breath=0.1)
        y[:len(s)] += s[:n]
    return y * gain / max(1, len(midis)) * 2.0


def _sfx_choir(rng, midis, dur, vowel="ah", attack=0.3, release=0.5, voices=3, detune=11.0, breath=0.1):
    n = n_samp(dur + release)
    y = np.zeros(n)
    for m in midis:
        s = choir_note(m, dur, rng, vowel=vowel, attack=attack, release=release, voices=voices, detune=detune, breath=breath)
        y[:len(s)] += s[:n]
    peaks = {"ah": [(700.0, 9.0, 0.5), (1150.0, 6.0, 0.45), (2600.0, 4.0, 0.4)],
             "oh": [(480.0, 9.0, 0.5), (850.0, 6.0, 0.45)],
             "oo": [(350.0, 9.0, 0.5), (700.0, 6.0, 0.45)],
             "ee": [(450.0, 8.0, 0.5), (1900.0, 7.0, 0.45), (2800.0, 5.0, 0.4)]}[vowel]
    return sfx_bp(y, 110.0, 3600.0, 2, 2, peaks=peaks) / max(1, len(midis)) * 2.2


def _growl(rng, dur, f_hi=120.0, f_lo=40.0, decay=None, formant=380.0, gain=1.0, flutter=17.0):
    n = n_samp(dur)
    t = np.arange(n) / SR
    f = f_lo + (f_hi - f_lo) * np.exp(-t / (dur * 0.45)) + 4.0 * np.sin(TWO_PI * 2.4 * t)
    ph = TWO_PI * np.cumsum(f) / SR
    src = np.zeros(n)
    for k in range(1, 24):
        src += (1.0 / k ** 0.8) * np.sin(k * ph + 0.3 * k)
    src *= 0.65 + 0.35 * np.sin(TWO_PI * flutter * t + 0.6 * np.sin(TWO_PI * 1.8 * t))
    y = sfx_bp(src, 55.0, 2800.0, 2, 2, peaks=[(formant, 9.0, 0.45), (formant * 2.2, 6.0, 0.4)])
    y = np.tanh(y * 2.4) / np.tanh(2.4)
    env = swell_env(n, dur * 0.18, 0.7, dur * 0.32)
    if decay is not None:
        env = ping_env(n, 0.02, decay)
    return y * env * gain


def _boom(dur, f0=90.0, f1=32.0, decay=0.4, drive=2.0):
    return thump(f0, f1, dur, decay, drop_tau=0.06, drive=drive)


@sfx("boss_intro_iron_regent", "Iron Regent intro: hammered anvil clangs, low horn swell and drum boom.")
def _boss_intro_iron_regent(rng):
    parts = []
    for i, dt in enumerate((0.0, 0.24, 0.48, 0.86)):
        anv = metal_hit(rng, 410.0 - i * 18.0, [1.0, 1.52, 2.31, 3.12, 4.4, 5.9], [0.3, 0.24, 0.18, 0.13, 0.09, 0.06],
                        dur=0.7, noise_amt=0.5, noise_hi=5200.0, drive=1.5)
        parts.append((dt, anv, 0.72 - 0.06 * i))
    horn = _low_chord(rng, [38, 45, 50], 1.5, "horn", attack=0.2, release=0.4, bright=0.66)
    parts += [(0.12, horn, 0.72), (0.0, _boom(0.6, 88.0, 34.0, 0.18), 0.8), (0.86, _boom(0.6, 78.0, 32.0, 0.2), 0.7)]
    y = mix_parts(parts)
    y = add_reverb(y, rng, dur=1.4, decay=0.42, wet=0.26, lp=4500.0)
    return limit(y, 2.0, fout=0.12, drive=1.4)


@sfx("boss_intro_buried_titan", "Buried Titan intro: deep subterranean rumble, quaking thuds and a huge low horn.")
def _boss_intro_buried_titan(rng):
    n = n_samp(2.2)
    t = np.arange(n) / SR
    rumb = sfx_bp(noise(rng, 2.2), 28.0, 240.0, 2, 2, peaks=[(70.0, 9.0, 0.5)]) * swell_env(n, 0.9, 1.0, 0.55)
    rumb *= 0.65 + 0.35 * np.sin(TWO_PI * 7.5 * t + 0.4 * np.sin(TWO_PI * 2.1 * t))
    sub = np.sin(TWO_PI * np.cumsum(44.0 + 5.0 * np.sin(TWO_PI * 0.8 * t)) / SR) * swell_env(n, 0.9, 1.2, 0.5)
    parts = [(0.0, rumb, 0.95), (0.0, sub, 0.5)]
    for dt, g in ((0.15, 0.8), (0.75, 0.9), (1.38, 1.0)):
        parts.append((dt, _boom(0.6, 84.0, 28.0, 0.22, 2.2), g))
    for _ in range(6):
        parts.append((rng.uniform(0.2, 1.6), nz_burst(rng, 0.12, 450.0, 2400.0, 0.03), rng.uniform(0.2, 0.4)))
    horn = _low_chord(rng, [28, 35, 40, 47], 1.3, "brass", attack=0.35, release=0.5, bright=0.48)
    parts.append((0.7, horn, 0.6))
    y = mix_parts(parts)
    y = add_reverb(y, rng, dur=1.6, decay=0.5, wet=0.22, lp=3200.0, hp=60.0)
    return limit(y, 2.3, fout=0.15, drive=1.5)


@sfx("boss_intro_hollow_stag", "Hollow Stag intro: mournful bell toll, echoing horn call and creaking wind.")
def _boss_intro_hollow_stag(rng):
    parts = []
    toll = bell_note(n2m("A3"), 1.2, rng, decay=2.2, bright=0.8, part_set="toll", tail=1.2, strike=0.14)
    parts.append((0.0, toll, 0.85))
    for i, (m, dt) in enumerate(((57, 0.35), (64, 0.68), (62, 1.05))):
        h = horn_note(m, 0.34 if i < 2 else 0.8, rng, attack=0.06, release=0.25, bright=0.55, vib_cents=16.0, detune=4.0)
        parts.append((dt, h, 0.62))
    n = n_samp(1.9)
    t = np.arange(n) / SR
    wind = sfx_bp(noise(rng, 1.9), 350.0, 2400.0, 2, 2, peaks=[(800.0, 7.0, 0.5)]) * swell_env(n, 0.8, 1.0, 0.5)
    wind *= 0.6 + 0.4 * np.sin(TWO_PI * 0.9 * t + 0.8 * np.sin(TWO_PI * 2.6 * t))
    creak = sfx_bp(noise(rng, 0.5), 250.0, 900.0, 2, 2) * swell_env(n_samp(0.5), 0.2, 0.8, 0.15) * (0.5 + 0.5 * np.sin(TWO_PI * 14.0 * tt(0.5)))
    parts += [(0.0, wind, 0.36), (0.85, creak, 0.28)]
    y = mix_parts(parts)
    y = add_reverb(y, rng, dur=1.8, decay=0.55, wet=0.34, lp=4800.0)
    return limit(y, 2.1, fout=0.14, drive=1.2)


@sfx("boss_intro_silent_saint", "Silent Saint intro: solemn choir swell, deep bell toll and soft boom.")
def _boss_intro_silent_saint(rng):
    ch = _sfx_choir(rng, [48, 55, 60, 63], 1.7, vowel="oo", attack=0.5, release=0.5, detune=9.0)
    bell = bell_note(n2m("C3"), 1.4, rng, decay=2.4, bright=0.8, part_set="toll", tail=1.4, strike=0.1)
    hi = bell_note(n2m("G5"), 0.5, rng, decay=1.2, bright=0.75, part_set="bell", tail=0.9, strike=0.05)
    y = mix_parts([(0.0, ch, 0.7), (0.15, bell, 0.8), (0.5, hi, 0.3), (0.15, _boom(0.5, 72.0, 30.0, 0.24), 0.55)])
    y = add_reverb(y, rng, dur=1.8, decay=0.6, wet=0.32, lp=4800.0, hp=100.0)
    return limit(y, 2.3, fout=0.15, drive=1.15)


@sfx("boss_intro_eternal_warden", "Eternal Warden intro: rattling chains, shield slam and grim low horn.")
def _boss_intro_eternal_warden(rng):
    parts = []
    for i in range(7):
        f = rng.uniform(850.0, 2400.0)
        m = metal_hit(rng, f, [1.0, 1.5, 2.24, 3.1], [0.07, 0.055, 0.04, 0.03], dur=0.22, noise_amt=0.55, noise_hi=6500.0)
        parts.append((i * 0.11 + rng.uniform(0.0, 0.03), m, rng.uniform(0.35, 0.6)))
    slam = metal_hit(rng, 290.0, [1.0, 1.51, 2.3, 3.1, 4.2], [0.22, 0.17, 0.12, 0.09, 0.06], dur=0.7, noise_amt=0.7, noise_hi=4200.0, drive=1.6)
    parts += [(0.78, slam, 0.85), (0.78, _boom(0.6, 92.0, 36.0, 0.2), 0.85)]
    horn = _low_chord(rng, [37, 44, 49], 1.1, "horn", attack=0.18, release=0.4, bright=0.6)
    parts.append((0.85, horn, 0.66))
    parts.append((0.1, _growl(rng, 1.5, 95.0, 42.0, formant=330.0, gain=0.4), 0.45))
    y = mix_parts(parts)
    y = add_reverb(y, rng, dur=1.4, decay=0.42, wet=0.24, lp=4500.0)
    return limit(y, 2.1, fout=0.14, drive=1.4)


@sfx("boss_intro_flame_devourer", "Flame Devourer intro: erupting fire roar, furnace growl and dark horn.")
def _boss_intro_flame_devourer(rng):
    n = n_samp(2.0)
    t = np.arange(n) / SR
    fire = sfx_bp(noise(rng, 2.0), 110.0, 2600.0, 2, 2, peaks=[(320.0, 9.0, 0.55), (900.0, 5.0, 0.45)])
    env = np.where(t < 0.35, (t / 0.35) ** 1.5, np.exp(-(t - 0.35) / 0.7))
    fire *= env * (0.68 + 0.32 * np.sin(TWO_PI * 19.0 * t + 0.7 * np.sin(TWO_PI * 5.5 * t)))
    parts = [(0.0, fire, 0.9)]
    for _ in range(14):
        parts.append((rng.uniform(0.05, 1.5), nz_burst(rng, 0.05, 1600.0, 6500.0, rng.uniform(0.005, 0.014)), rng.uniform(0.25, 0.5)))
    parts += [(0.2, _growl(rng, 1.4, 105.0, 40.0, formant=360.0, gain=0.85, flutter=19.0), 0.8),
              (0.0, _boom(0.8, 86.0, 30.0, 0.28, 2.2), 0.85)]
    horn = _low_chord(rng, [40, 47, 52], 1.2, "brass", attack=0.25, release=0.45, bright=0.55)
    parts.append((0.55, horn, 0.62))
    y = mix_parts(parts)
    y = add_reverb(y, rng, dur=1.5, decay=0.46, wet=0.22, lp=4200.0, hp=80.0)
    return limit(y, 2.2, fout=0.15, drive=1.45)


@sfx("boss_intro_forgotten_king", "Forgotten King intro: regal brass chord, timpani-like booms and crown bell.")
def _boss_intro_forgotten_king(rng):
    parts = []
    fan = _low_chord(rng, [41, 48, 53, 57, 60, 65], 1.15, "brass", attack=0.08, release=0.4, bright=0.78, detune=6.0)
    parts.append((0.05, fan, 0.82))
    fan2 = _low_chord(rng, [41, 48, 53, 57, 60, 65], 0.5, "brass", attack=0.06, release=0.35, bright=0.86, detune=6.0)
    parts.append((1.05, fan2, 0.68))
    for dt, g in ((0.0, 0.8), (0.52, 0.65), (1.02, 0.9)):
        parts.append((dt, _boom(0.55, 86.0, 32.0, 0.2, 2.0), g))
    crown = bell_note(n2m("F5"), 0.8, rng, decay=1.6, bright=0.9, part_set="bell", tail=1.0, strike=0.1)
    crown2 = bell_note(n2m("C6"), 0.6, rng, decay=1.3, bright=0.85, part_set="bell", tail=0.9, strike=0.08)
    parts += [(1.05, crown, 0.42), (1.12, crown2, 0.3)]
    y = mix_parts(parts)
    y = add_reverb(y, rng, dur=1.6, decay=0.5, wet=0.28, lp=5000.0)
    return limit(y, 2.3, fout=0.15, drive=1.3)


@sfx("boss_intro_shattered_soul", "Shattered Soul intro: dissonant choir cluster, reversed swell and glass crack.")
def _boss_intro_shattered_soul(rng):
    ch = _sfx_choir(rng, [62, 63, 69, 70, 76], 1.5, vowel="ee", attack=0.45, release=0.45, detune=14.0)
    n = n_samp(1.6)
    rev = nz_band(rng, 1.6, 300.0, 4200.0) * swell_env(n, 1.0, 2.2, 0.08)
    crack = nz_burst(rng, 0.14, 1200.0, 7500.0, 0.025, attack=0.0008)
    shards = sparkle(rng, [n2m("D7"), n2m("Eb7"), n2m("A7"), n2m("Bb7")], spacing=0.03, decay=0.32, tail=0.5, part_set="crystal")
    boom = _boom(0.9, 94.0, 30.0, 0.3, 2.2)
    y = mix_parts([(0.15, ch, 0.72), (0.0, rev, 0.42), (0.92, crack, 0.75), (0.95, boom, 0.85), (0.98, shards, 0.42)])
    y = add_reverb(y, rng, dur=1.6, decay=0.5, wet=0.3, lp=5000.0)
    return limit(y, 2.2, fout=0.15, drive=1.35)


@sfx("boss_die_iron_regent", "Iron Regent death: collapsing anvil clangs, dying growl and final boom.")
def _boss_die_iron_regent(rng):
    parts = []
    for i, dt in enumerate((0.0, 0.16, 0.34, 0.58, 0.9)):
        anv = metal_hit(rng, 400.0 - i * 42.0, [1.0, 1.52, 2.31, 3.12, 4.4], [0.34, 0.26, 0.19, 0.14, 0.09],
                        dur=0.65, noise_amt=0.45, noise_hi=4600.0, drive=1.5)
        parts.append((dt, anv, 0.72 - 0.07 * i))
    parts += [(0.05, _growl(rng, 1.3, 130.0, 44.0, formant=360.0, gain=0.75), 0.75),
              (0.9, _boom(0.8, 90.0, 32.0, 0.28, 2.2), 0.95),
              (0.92, nz_burst(rng, 0.3, 400.0, 2600.0, 0.06), 0.4)]
    y = mix_parts(parts)
    y = add_reverb(y, rng, dur=1.5, decay=0.46, wet=0.26, lp=4500.0)
    return limit(y, 1.9, fout=0.14, drive=1.4)


@sfx("boss_die_buried_titan", "Buried Titan death: collapsing rumble, cracking rock and fading sub boom.")
def _boss_die_buried_titan(rng):
    n = n_samp(2.2)
    t = np.arange(n) / SR
    rumb = sfx_bp(noise(rng, 2.2), 28.0, 260.0, 2, 2, peaks=[(72.0, 9.0, 0.5)]) * np.exp(-t / 0.7) * (0.6 + 0.4 * np.sin(TWO_PI * 8.0 * t + 0.5 * np.sin(TWO_PI * 2.3 * t)))
    rumb[:n_samp(0.06)] *= np.linspace(0.0, 1.0, n_samp(0.06))
    sub = np.sin(TWO_PI * np.cumsum(52.0 - 16.0 * t / 2.2) / SR) * np.exp(-t / 0.8)
    sub[:n_samp(0.05)] *= np.linspace(0.0, 1.0, n_samp(0.05))
    parts = [(0.0, rumb, 1.0), (0.0, sub, 0.55), (0.0, _boom(0.9, 86.0, 26.0, 0.3, 2.3), 0.95)]
    for dt, g in ((0.35, 0.7), (0.78, 0.6), (1.25, 0.45)):
        parts.append((dt, _boom(0.6, 74.0, 26.0, 0.22, 2.2), g))
    for _ in range(9):
        parts.append((rng.uniform(0.1, 1.7), nz_burst(rng, 0.12, 400.0, 2400.0, 0.03), rng.uniform(0.18, 0.38)))
    growl = _growl(rng, 1.5, 85.0, 34.0, formant=280.0, gain=0.6, flutter=11.0)
    parts.append((0.05, growl, 0.62))
    y = mix_parts(parts)
    y = add_reverb(y, rng, dur=1.8, decay=0.55, wet=0.24, lp=3200.0, hp=55.0)
    return limit(y, 2.3, fout=0.18, drive=1.5)


@sfx("boss_die_hollow_stag", "Hollow Stag death: falling bell tones, last airy exhale and soft thud.")
def _boss_die_hollow_stag(rng):
    parts = []
    for i, (m, dt) in enumerate(((57, 0.0), (52, 0.22), (45, 0.46))):
        b = bell_note(m, 0.7, rng, decay=1.5, bright=0.85, part_set="bell", tail=1.0, strike=0.12)
        parts.append((dt, b, 0.72 - 0.08 * i))
    exh, _ = chirp(430.0, 190.0, 0.9, "sine", 0.9)
    n = len(exh)
    ex_env = swell_env(n, 0.18, 0.8, 0.3)
    exh = sfx_bp(exh * ex_env, 250.0, 2400.0, 2, 2, peaks=[(700.0, 7.0, 0.5)])
    air = nz_band(rng, 0.9, 500.0, 3000.0) * ex_env * 0.6
    parts += [(0.15, exh, 0.42), (0.15, air, 0.28), (0.5, _boom(0.5, 76.0, 36.0, 0.16, 1.6), 0.6)]
    y = mix_parts(parts)
    y = add_reverb(y, rng, dur=1.6, decay=0.52, wet=0.32, lp=4800.0)
    return limit(y, 2.0, fout=0.14, drive=1.2)


@sfx("boss_die_silent_saint", "Silent Saint death: choir chord descending into a low toll and soft boom.")
def _boss_die_silent_saint(rng):
    ch1 = _sfx_choir(rng, [48, 55, 60, 64], 0.9, vowel="ah", attack=0.2, release=0.6, detune=9.0)
    ch2 = _sfx_choir(rng, [41, 48, 53, 57], 0.8, vowel="oo", attack=0.3, release=0.7, detune=10.0)
    bell = bell_note(n2m("C3"), 1.0, rng, decay=2.0, bright=0.8, part_set="toll", tail=1.3, strike=0.1)
    y = mix_parts([(0.0, ch1, 0.68), (0.55, ch2, 0.6), (0.5, bell, 0.72), (0.85, _boom(0.7, 72.0, 30.0, 0.28), 0.6)])
    y = add_reverb(y, rng, dur=1.8, decay=0.6, wet=0.34, lp=4600.0, hp=95.0)
    return limit(y, 2.2, fout=0.15, drive=1.15)


@sfx("boss_die_eternal_warden", "Eternal Warden death: chains scattering, shield clatter, low groan and boom.")
def _boss_die_eternal_warden(rng):
    parts = []
    for i in range(9):
        f = rng.uniform(800.0, 2600.0)
        m = metal_hit(rng, f, [1.0, 1.5, 2.24, 3.1], [0.08, 0.06, 0.045, 0.03], dur=0.24, noise_amt=0.5, noise_hi=6500.0)
        parts.append((0.05 + i * 0.1 + rng.uniform(0.0, 0.04), m, rng.uniform(0.3, 0.55) * (1.0 - i * 0.05)))
    clat = metal_hit(rng, 280.0, [1.0, 1.52, 2.3, 3.14, 4.2], [0.2, 0.16, 0.11, 0.08, 0.055], dur=0.6, noise_amt=0.65, noise_hi=4000.0, drive=1.5)
    gro = _growl(rng, 1.4, 105.0, 36.0, formant=310.0, gain=0.7, flutter=13.0)
    parts += [(0.0, gro, 0.7), (0.55, clat, 0.7), (0.9, _boom(0.8, 88.0, 32.0, 0.26, 2.1), 0.9)]
    y = mix_parts(parts)
    y = add_reverb(y, rng, dur=1.5, decay=0.46, wet=0.26, lp=4500.0)
    return limit(y, 2.0, fout=0.14, drive=1.4)


@sfx("boss_die_flame_devourer", "Flame Devourer death: fireburst, hissing extinguisher and dying growl.")
def _boss_die_flame_devourer(rng):
    n = n_samp(1.8)
    t = np.arange(n) / SR
    burst = sfx_bp(noise(rng, 1.8), 100.0, 2800.0, 2, 2, peaks=[(300.0, 8.0, 0.55)]) * np.where(t < 0.08, t / 0.08, np.exp(-(t - 0.08) / 0.3))
    hiss = nz_band(rng, 1.5, 2400.0, 7500.0) * swell_env(n_samp(1.5), 0.3, 0.8, 0.4)
    parts = [(0.0, burst, 0.9), (0.15, hiss, 0.5), (0.0, _boom(0.9, 90.0, 30.0, 0.28, 2.2), 0.95),
             (0.05, _growl(rng, 1.5, 115.0, 32.0, formant=330.0, gain=0.85, flutter=16.0), 0.8)]
    for _ in range(8):
        parts.append((rng.uniform(0.1, 1.1), nz_burst(rng, 0.05, 1800.0, 6500.0, 0.01), rng.uniform(0.2, 0.4)))
    y = mix_parts(parts)
    y = add_reverb(y, rng, dur=1.5, decay=0.44, wet=0.24, lp=4200.0, hp=80.0)
    return limit(y, 2.1, fout=0.15, drive=1.45)


@sfx("boss_die_forgotten_king", "Forgotten King death: collapsing brass chord, gong, falling thuds and ashes.")
def _boss_die_forgotten_king(rng):
    crumble = _low_chord(rng, [41, 48, 53, 57, 60], 0.8, "brass", attack=0.03, release=0.5, bright=0.7, detune=14.0)
    n = len(crumble)
    t = np.arange(n) / SR
    bend = 2.0 ** (-1.6 * np.clip(t / 1.2, 0.0, 1.0) ** 1.5 / 12.0)
    # cheap tape-style pitch drop by resampling index
    idx = np.cumsum(bend)
    idx = idx / idx[-1] * (n - 1)
    crumble = np.interp(idx, np.arange(n), crumble) * np.exp(-t / 0.55)
    gong = bell_note(n2m("F3"), 1.2, rng, decay=2.2, bright=0.85, part_set="gong", tail=1.2, strike=0.16)
    parts = [(0.0, crumble, 0.8), (0.25, gong, 0.75)]
    for dt, g in ((0.35, 0.7), (0.72, 0.6), (1.15, 0.5)):
        parts.append((dt, _boom(0.55, 80.0, 30.0, 0.2, 2.0), g))
    ash = nz_band(rng, 1.4, 700.0, 4200.0) * swell_env(n_samp(1.4), 0.8, 1.0, 0.3)
    parts.append((0.55, ash, 0.3))
    y = mix_parts(parts)
    y = add_reverb(y, rng, dur=1.7, decay=0.52, wet=0.28, lp=4200.0)
    return limit(y, 2.3, fout=0.15, drive=1.35)


@sfx("boss_die_shattered_soul", "Shattered Soul death: glass shatter cascade, falling dissonant tones and boom.")
def _boss_die_shattered_soul(rng):
    parts = [(0.0, _boom(0.9, 96.0, 30.0, 0.3, 2.2), 0.9),
             (0.0, nz_burst(rng, 0.16, 1200.0, 7500.0, 0.03, attack=0.0008), 0.8)]
    for i in range(14):
        f = rng.choice([2100.0, 2480.0, 2870.0, 3320.0, 3840.0, 4460.0, 5150.0]) * rng.uniform(0.96, 1.04)
        sh = metal_hit(rng, f, [1.0, 1.62, 2.41], [0.11, 0.085, 0.06], dur=0.32, noise_amt=0.25)
        parts.append((0.01 + i * 0.055 + rng.uniform(0.0, 0.03), sh, rng.uniform(0.28, 0.5) * (1.0 - i * 0.045)))
    n = n_samp(1.4)
    t = np.arange(n) / SR
    fall = np.zeros(n)
    for i, (f0, f1) in enumerate([(233.1, 110.0), (246.9, 98.0), (349.2, 146.8)]):
        f = f0 * (f1 / f0) ** np.clip(t / 1.3, 0.0, 1.0)
        ph = TWO_PI * np.cumsum(f) / SR + i * 0.8
        fall += np.sin(ph + 1.2 * np.sin(2.02 * ph + 0.4 * np.sin(TWO_PI * 6.0 * t)))
    fall = sfx_bp(fall, 80.0, 2600.0, 2, 2, peaks=[(600.0, 7.0, 0.5)]) * swell_env(n, 0.25, 0.8, 0.35)
    parts.append((0.08, fall, 0.34))
    y = mix_parts(parts)
    y = add_reverb(y, rng, dur=1.5, decay=0.48, wet=0.28, lp=6000.0)
    return limit(y, 2.1, fout=0.14, drive=1.35)


# Sanity: every registered sound is exposed through SFX_REGISTRY
SFX_REGISTRY = SFX_FUNCS


# =============================================================================
#  Main
# =============================================================================

MUSIC_DESC = {
    "menu": ("Ashen Vigil - brooding dark-fantasy title theme. D minor, 66 BPM, 16 bars. Low D drone, distant "
             "choir pad, sparse mournful bells and horn lead, slow low drums."),
    "sanctuary": ("Hearth of the Unburned - warm, melancholic safe haven. F major, 70 BPM, 16 bars. Rolling harp "
                  "arpeggios, warm pad, soft low percussion, hopeful horn melody with celesta sparkles."),
    "region1": ("The Fallen Kingdom - ruined castle/abandoned city battle theme. D minor, 108 BPM, 24 bars. "
                "Marching low drums, harpsichord-like plucked arps, brass stabs, horn melody."),
    "region2": ("The Hollow Mines - deep claustrophobic caverns. E phrygian, 100 BPM, 20 bars. Heavy slow taiko, "
                "sub-bass pulses, echoing metallic clanks, crystal bell pings, low pad."),
    "region3": ("The Cursed Forest - eerie modal woodland. A dorian, 104 BPM, 24 bars. Hand percussion (djembe, "
                "shaker, rim), breathy flute lead, plucked arps, dissonant choir pad."),
    "region4": ("The Sunken Cathedral - sacred and drowned. C minor, 88 BPM, 16 bars. Organ chords, slow choir, "
                "deep bell tolls, sparse low drums, sub drone."),
    "region5": ("The Ashen Citadel - final fortress assault. F minor, 126 BPM, 28 bars. Driving distorted bass, "
                "war drums, brass-synth stabs, urgent arps, choir swells."),
    "boss": ("Crown of Rust - region boss 1-4 battle theme. E minor, 150 BPM, 32 bars. Fast drums, chugging "
             "distorted bass, menacing synth lead, choir stabs."),
    "boss_warden": ("The Eternal Warden - final main boss theme. C minor, 154 BPM, 36 bars. Grander 12/8 "
                    "triple-time variation of the boss theme: rolling war toms, full choir, brass, heroic lead."),
    "boss_heart": ("Cinderheart - Flame Devourer / Forgotten King. F# minor, 144 BPM, 32 bars. Fiery relentless "
                   "heavy drums, distorted bass, dramatic lead, furnace choir, ember arps."),
    "boss_shattered": ("The Shattered Soul - hidden true final boss. D minor, 162 BPM, 36 bars. Chaotic quick "
                       "arps, dissonant choir, heavy double-kick drums, cathartic lead."),
    "victory": ("Ash and Morning - solemn, luminous ending theme. D major, 76 BPM, 12 bars. Warm pad, bells, slow "
                "horn melody, resolves to D major; loops back to its own opening."),
}


def _ffprobe_duration(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
         "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True)
    try:
        return round(float(out.stdout.strip()), 3)
    except ValueError:
        return None


def _ffprobe_stream(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
         "stream=codec_name,sample_rate,channels", "-of", "default=noprint_wrappers=1", str(path)],
        capture_output=True, text=True)
    info = {}
    for line in out.stdout.strip().splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            info[k] = v
    return info


def encode_ogg(wav_path, ogg_path, quality=4):
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav_path), "-c:a", "libvorbis",
           "-q:a", str(quality), "-ar", str(SR), "-ac", "1", "-map_metadata", "-1", str(ogg_path)]
    subprocess.run(cmd, check=True)
    if wav_path.exists():
        wav_path.unlink()


def build_music(name):
    t0 = time.time()
    y = MUSIC_TRACKS[name]()
    y = np.asarray(y, dtype=np.float64)
    assert np.all(np.isfinite(y)), f"{name}: non-finite samples"
    peak = float(np.max(np.abs(y)))
    assert peak <= 0.999, f"{name}: clipping risk peak={peak}"
    ogg = MUSIC_DIR / f"{name}.ogg"
    with tempfile.TemporaryDirectory(prefix="ashen_audio_") as td:
        wav = Path(td) / f"{name}.wav"
        pcm = np.round(np.clip(y, -1.0, 1.0) * 32767.0).astype("<i2")
        with wave.open(str(wav), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(pcm.tobytes())
        encode_ogg(wav, ogg)
    return name, {"file": f"music/{name}.ogg", "duration": _ffprobe_duration(ogg),
                  "bpm": MUSIC_META[name][0], "bars": MUSIC_META[name][1],
                  "loop": True, "description": MUSIC_DESC[name],
                  "size_bytes": ogg.stat().st_size}, time.time() - t0


def build_sfx(name):
    t0 = time.time()
    fn = SFX_REGISTRY[name]
    y = fn(rng_for("sfx", name))
    y = np.asarray(y, dtype=np.float64)
    assert np.all(np.isfinite(y)), f"{name}: non-finite samples"
    y = fade_edges(y, 0.0005, 0.004)
    peak = float(np.max(np.abs(y)))
    assert peak > 0.05, f"{name}: silent"
    # normalize to -1.0 dBFS (some loudness intent is baked into each design)
    y = y * (db_to_lin(-1.0) / peak)
    dur = len(y) / SR
    pcm = np.round(np.clip(y, -1.0, 1.0) * 32767.0).astype("<i2")
    path = SFX_DIR / f"{name}.wav"
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    desc = SFX_DESC.get(name, "")
    return name, {"file": f"sfx/{name}.wav", "duration": round(dur, 3), "description": desc,
                  "size_bytes": path.stat().st_size}, time.time() - t0


def main(argv=None):
    ap = argparse.ArgumentParser(description="ASHENBOUND procedural audio generator")
    ap.add_argument("--only", choices=["music", "sfx"], default=None)
    ap.add_argument("--tracks", default=None, help="comma separated music track names")
    ap.add_argument("--sfx", default=None, help="comma separated sfx names")
    ap.add_argument("--jobs", type=int, default=min(2, os.cpu_count() or 1))
    ap.add_argument("--manifest-only", action="store_true", help="rebuild manifest from files on disk")
    args = ap.parse_args(argv)

    MUSIC_DIR.mkdir(parents=True, exist_ok=True)
    SFX_DIR.mkdir(parents=True, exist_ok=True)
    t_start = time.time()

    music_names = list(MUSIC_TRACKS.keys())
    sfx_names = list(SFX_REGISTRY.keys())
    if args.tracks:
        music_names = [n for n in args.tracks.split(",") if n in MUSIC_TRACKS]
        if args.only is None:
            args.only = "music"
    if args.sfx:
        sfx_names = [n for n in args.sfx.split(",") if n in SFX_REGISTRY]
        if args.only is None:
            args.only = "sfx"

    results_m, results_s = {}, {}
    if not args.manifest_only:
        jobs = []
        if args.only in (None, "music"):
            jobs += [("m", n) for n in music_names]
        if args.only in (None, "sfx"):
            jobs += [("s", n) for n in sfx_names]
        workers = max(1, min(args.jobs, len(jobs)))
        if workers == 1:
            for kind, n in jobs:
                if kind == "m":
                    k, info, dt = build_music(n)
                    results_m[k] = info
                    print(f"  music {k:15s} {info['duration']:6.2f}s  {info['size_bytes']/1024:7.1f} KB  ({dt:.1f}s)", flush=True)
                else:
                    k, info, dt = build_sfx(n)
                    results_s[k] = info
            print(f"  sfx: {len(results_s)} files generated")
        else:
            with ProcessPoolExecutor(max_workers=workers) as ex:
                futs = {}
                for kind, n in jobs:
                    fn = build_music if kind == "m" else build_sfx
                    futs[ex.submit(fn, n)] = (kind, n)
                for fut in as_completed(futs):
                    kind, n = futs[fut]
                    k, info, dt = fut.result()
                    if kind == "m":
                        results_m[k] = info
                        print(f"  music {k:15s} {info['duration']:6.2f}s  {info['size_bytes']/1024:7.1f} KB  ({dt:.1f}s)", flush=True)
                    else:
                        results_s[k] = info
                        print(f"  sfx   {k:22s} {info['duration']:.3f}s  {dt*1000:.0f}ms", flush=True)
        print(f"render wall time: {time.time() - t_start:.1f}s")

    # ---- manifest (merge with existing entries so partial runs do not lose data) ----
    old = {}
    if MANIFEST.exists():
        try:
            old = json.loads(MANIFEST.read_text())
        except Exception:
            old = {}
    man = {"generated_by": "tools/gen_audio.py", "sample_rate": SR, "seed": SEED,
           "music": dict(old.get("music", {})), "sfx": dict(old.get("sfx", {}))}
    for n, info in results_m.items():
        man["music"][n] = info
    for n, info in results_s.items():
        man["sfx"][n] = info
    # refresh durations/sizes from disk for anything that exists
    for section, folder in (("music", MUSIC_DIR), ("sfx", SFX_DIR)):
        for n, info in list(man[section].items()):
            ext = ".ogg" if section == "music" else ".wav"
            p = folder / f"{n}{ext}"
            if p.exists():
                info["size_bytes"] = p.stat().st_size
                if section == "music":
                    d = _ffprobe_duration(p)
                    if d is not None:
                        info["duration"] = d
    man["music"] = {k: man["music"][k] for k in MUSIC_TRACKS if k in man["music"]}
    man["sfx"] = {k: man["sfx"][k] for k in SFX_REGISTRY if k in man["sfx"]}
    total = sum(i["size_bytes"] for i in man["music"].values()) + sum(i["size_bytes"] for i in man["sfx"].values())
    man["total_size_bytes"] = total
    MANIFEST.write_text(json.dumps(man, indent=2) + "\n")

    # ---- verification ----
    missing = []
    bad_format = []
    for n in MUSIC_TRACKS:
        p = MUSIC_DIR / f"{n}.ogg"
        if not p.exists() or p.stat().st_size < 1000:
            missing.append(str(p))
            continue
        st = _ffprobe_stream(p)
        if st.get("codec_name") != "vorbis" or st.get("sample_rate") != str(SR) or st.get("channels") != "1":
            bad_format.append(f"{p.name}: {st}")
        dur = _ffprobe_duration(p)
        if dur is None or dur < 30.0:
            bad_format.append(f"{p.name}: bad duration {dur}")
    for n in SFX_REGISTRY:
        p = SFX_DIR / f"{n}.wav"
        if not p.exists() or p.stat().st_size < 100:
            missing.append(str(p))
            continue
        with wave.open(str(p), "rb") as w:
            d = w.getnframes() / float(w.getframerate())
            if w.getnchannels() != 1 or w.getsampwidth() != 2 or w.getframerate() != SR or d < 0.05 or d > 2.5:
                bad_format.append(f"{p.name}: ch={w.getnchannels()} bits={w.getsampwidth()*8} sr={w.getframerate()} dur={d:.3f}")
    # stray temp files
    strays = [str(p) for p in MUSIC_DIR.glob("*.wav")] + [str(p) for p in MUSIC_DIR.glob("*.tmp")]
    n_m, n_s = len(man["music"]), len(man["sfx"])
    print(f"music: {n_m}/{len(MUSIC_TRACKS)}  sfx: {n_s}/{len(SFX_REGISTRY)}  "
          f"total: {total/1024/1024:.2f} MB  manifest: {MANIFEST.relative_to(ROOT)}")
    if missing:
        print("MISSING/EMPTY:", *missing, sep="\n  ")
    if strays:
        print("STRAY FILES:", *strays, sep="\n  ")
    if bad_format:
        print("BAD FORMAT:", *bad_format, sep="\n  ")
    if (not missing and not strays and not bad_format and len(man["music"]) == len(MUSIC_TRACKS)
            and len(man["sfx"]) == len(SFX_REGISTRY)):
        print("ALL OK")
    return 0 if (not missing and not bad_format) else 1


if __name__ == "__main__":
    sys.exit(main())

