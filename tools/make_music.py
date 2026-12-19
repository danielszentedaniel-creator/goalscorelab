"""A videók halk háttérzenéjének előállítása (saját szintetizált zene, így nincs szerzői jogi kérdés).

Egyszer kell lefuttatni (numpy és ffmpeg kell hozzá):  python tools/make_music.py
Eredmény: media/hatter.m4a (kb. 38 mp, a videókészítő ismétli, ha rövidebb a videónál).
"""
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

SR = 48000
BPM = 100
BEAT = 60 / BPM
ROOT = Path(__file__).resolve().parent.parent
rng = np.random.default_rng(7)


def note(n):          # MIDI-szám → Hz
    return 440.0 * 2 ** ((n - 69) / 12)


def env(n, a, r):
    e = np.ones(n)
    a, r = int(a * SR), int(r * SR)
    if a:
        e[:a] = np.linspace(0, 1, a)
    if r:
        e[-r:] *= np.linspace(1, 0, r)
    return e


def tone(f, dur, harm=(1.0, 0.35, 0.15), det=0.0):
    t = np.arange(int(dur * SR)) / SR
    out = np.zeros_like(t)
    for k, a in enumerate(harm, 1):
        out += a * np.sin(2 * np.pi * f * k * t)
        if det:
            out += a * np.sin(2 * np.pi * f * k * (1 + det) * t)
    return out


# Am – F – C – G (két kör), ütemenként egy akkord
CHORDS = [(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62)]
BARS = 16
bar = 4 * BEAT
total = int(BARS * bar * SR) + SR
L = np.zeros(total)
R = np.zeros(total)


def add(sig, start, pan=0.0, gain=1.0):
    i = int(start * SR)
    j = min(total, i + len(sig))
    L[i:j] += sig[: j - i] * gain * (1 - pan) / 2 * 2 ** 0.5
    R[i:j] += sig[: j - i] * gain * (1 + pan) / 2 * 2 ** 0.5


for b in range(BARS):
    ch = CHORDS[b % 4]
    t0 = b * bar
    # pad
    for k, n in enumerate(ch):
        s = tone(note(n), bar + 0.4, (1.0, 0.25, 0.08), det=0.003) * env(int((bar + 0.4) * SR), 0.35, 0.6)
        add(s, t0, pan=(-0.4, 0.0, 0.4)[k], gain=0.06)
    # basszus nyolcadokban
    for e in range(8):
        f = note(ch[0] - 12)
        d = BEAT / 2
        s = tone(f, d, (1.0, 0.5, 0.2)) * env(int(d * SR), 0.005, d * 0.6) * np.exp(-np.arange(int(d * SR)) / SR * 4)
        add(s, t0 + e * d, gain=0.16 if e % 2 == 0 else 0.10)
    # pengetett arpeggio (a második körtől)
    if b >= 4:
        seq = [ch[0] + 12, ch[1] + 12, ch[2] + 12, ch[1] + 12]
        for e in range(8):
            d = BEAT / 2
            s = tone(note(seq[e % 4]), 0.6, (1.0, 0.4, 0.2, 0.1)) * np.exp(-np.arange(int(0.6 * SR)) / SR * 7)
            add(s, t0 + e * d, pan=0.3 if e % 2 else -0.3, gain=0.045)
    # dob: lágy lábdob negyedenként, lábcin a nyolcad-ütésekre
    if b >= 2:
        for q in range(4):
            n = int(0.25 * SR)
            tt = np.arange(n) / SR
            kick = np.sin(2 * np.pi * (45 + 70 * np.exp(-tt * 30)) * tt) * np.exp(-tt * 14)
            add(kick, t0 + q * BEAT, gain=0.22)
            hn = int(0.06 * SR)
            hat = rng.standard_normal(hn)
            hat = np.diff(np.concatenate([[0], hat])) * np.exp(-np.arange(hn) / SR * 60)
            add(hat, t0 + q * BEAT + BEAT / 2, pan=0.2, gain=0.035)

st = np.stack([L, R], axis=1)[: int(BARS * bar * SR)]
fade = int(1.5 * SR)
st[-fade:] *= np.linspace(1, 0, fade)[:, None]
st[: int(0.3 * SR)] *= np.linspace(0, 1, int(0.3 * SR))[:, None]
st /= np.max(np.abs(st)) * 1.12
pcm = (st * 32767).astype("<i2")

tmp = ROOT / "hatter_tmp.wav"
with wave.open(str(tmp), "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes(pcm.tobytes())
out = ROOT / "media" / "hatter.m4a"
out.parent.mkdir(parents=True, exist_ok=True)
ff = sys.argv[1] if len(sys.argv) > 1 else "ffmpeg"
subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(tmp), "-c:a", "aac", "-b:a", "128k", str(out)], check=True)
tmp.unlink()
print("Kész:", out, out.stat().st_size // 1024, "KB")
