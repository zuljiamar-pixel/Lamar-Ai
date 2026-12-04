"""Ton für „Was kostet der Look?“ (video7.html): Sprecher (Piper, offline), Lofi-Beat, Kassenzettel-Drucker.
Aufruf: python audio_outfit.py <piper-modell.onnx> <ausgabe.wav>"""
import sys, wave, io
import numpy as np
from scipy.signal import lfilter, butter
from piper import PiperVoice
from piper.config import SynthesisConfig
from voice_fx import SPEAKER_ID, LENGTH_SCALE, polish

SR = 44100; DUR = 25.2; N = int(SR * DUR)
rng = np.random.default_rng(21)
O0, OD = 2.6, 5.4
T_OUT = O0 + 3 * OD

def ta(sec): return np.arange(int(SR * sec)) / SR
def place(buf, sig, at, gain=1.0):
    i = int(at * SR); j = min(len(buf), i + len(sig))
    if j > i and i >= 0: buf[i:j] += sig[:j - i] * gain
def lp(x, fc): b, a = butter(2, fc / (SR / 2), 'low'); return lfilter(b, a, x)
def hp(x, fc): b, a = butter(2, fc / (SR / 2), 'high'); return lfilter(b, a, x)
def note(m): return 440 * 2 ** ((m - 69) / 12)

# Lofi-Instrumente
def kick():
    t = ta(.35); f = 45 + 70 * np.exp(-t / .05)
    return lp(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / .18), 400) * 1.1
def snare():
    t = ta(.3); n = lp(hp(rng.standard_normal(len(t)), 900), 4500) * np.exp(-t / .09)
    return (n * .5 + np.sin(2 * np.pi * 190 * t) * np.exp(-t / .05) * .3) * .7
def hat():
    t = ta(.07); return lp(hp(rng.standard_normal(len(t)), 6000), 9000) * np.exp(-t / .02) * .12
def keys(freqs, d, v=.12):
    t = ta(d); s = np.zeros_like(t)
    for f in freqs:
        s += np.sin(2 * np.pi * f * t) + .3 * np.sin(4 * np.pi * f * t) * np.exp(-t / .3)
    s *= (1 + .15 * np.sin(2 * np.pi * 4.5 * t))            # Tremolo wie ein E-Piano
    e = np.minimum(1, t / .02) * np.exp(-t / 1.6) * np.minimum(1, (d - t) / .2)
    return lp(s, 2200) * e * v / len(freqs)
def bass(f, d, v=.35):
    t = ta(d); return lp(np.sin(2 * np.pi * f * t) + .2 * np.sin(4 * np.pi * f * t), 500) * np.minimum(1, t / .01) * np.minimum(1, (d - t) / .05) * v
def crackle():
    out = rng.standard_normal(N) * .004
    idx = rng.integers(0, N, 1400); out[idx] += rng.uniform(-.25, .25, 1400)
    return lp(out, 6000)

# Effekte
def printer(d):
    t = ta(d); n = hp(rng.standard_normal(len(t)), 1500)
    am = (np.sin(2 * np.pi * 38 * t) > 0).astype(float) * .7 + .3
    return lp(n, 7000) * am * np.minimum(1, t / .01) * np.minimum(1, (d - t) / .02) * .1
def drop():
    t = ta(.4); f = 90 + 120 * np.exp(-t / .03)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / .07) * .5
    w = hp(lp(rng.standard_normal(len(t)), 3000), 600) * np.exp(-t / .05) * .15
    return s + w
def whoosh(d=.4):
    t = ta(d); return hp(lp(rng.standard_normal(len(t)), 3500), 500) * np.sin(np.pi * t / d) ** 2 * .15
def chaching():
    out = np.zeros(int(SR * 1.1)); t = ta(.9)
    for f, d in [(2093, 0), (2637, .06), (3136, .12)]:
        place(out, np.sin(2 * np.pi * f * t) * np.exp(-t / .25) * .15, d)
    place(out, hp(rng.standard_normal(int(SR * .12)), 3000) * np.exp(-ta(.12) / .03) * .25, 0)
    return out
def sticker():
    t = ta(.06); return np.sin(2 * np.pi * np.cumsum(1400 - 9000 * t) / SR) * np.exp(-t / .015) * .2

music = np.zeros(N); fx = np.zeros(N)
bpm = 84; beat = 60 / bpm
prog = [([62, 65, 69, 72], 38), ([60, 64, 67, 71], 36), ([57, 60, 64, 67], 33), ([59, 62, 65, 69], 35)]   # Dm9 Cmaj7 Am7 Bm7b5-ish
swing = beat * .1
bars = int(DUR / (beat * 4)) + 1
for bar in range(bars):
    b0 = bar * beat * 4; ch, bn = prog[bar % 4]
    place(music, keys([note(m) for m in ch], beat * 4 + .2), b0)
    place(music, bass(note(bn), beat * 1.5), b0); place(music, bass(note(bn + 7), beat * .5), b0 + beat * 2.5); place(music, bass(note(bn), beat), b0 + beat * 3)
    if bar >= 1 or True:
        place(music, kick(), b0); place(music, kick(), b0 + beat * 2.5, .7)
        place(music, snare(), b0 + beat); place(music, snare(), b0 + beat * 3)
        for h in range(8): place(music, hat(), b0 + h * beat / 2 + (swing if h % 2 else 0), .9 if h % 2 == 0 else .6)
music = lp(music, 5000) + crackle()
fade = np.ones(N); t_all = np.arange(N) / SR
fade[t_all < .8] = np.linspace(.3, 1, np.sum(t_all < .8))
fade[t_all > DUR - 1.5] = np.linspace(1, 0, np.sum(t_all > DUR - 1.5)); music *= fade

# Effekte im Takt der Szenen
place(fx, printer(.5), 1.0, .8)
for i in range(3):
    a = O0 + i * OD
    place(fx, whoosh(), a - .4)
    for k in range(3):
        d = a + .45 + k * .55
        place(fx, drop(), d + .38); place(fx, sticker(), d + .35)
    for tt, dd in [(a + .3, .3), (a + 1.0, .3), (a + 1.55, .3), (a + 2.1, .3), (a + 3.3, .35), (a + 3.9, .3), (a + 4.4, .45)]:
        place(fx, printer(dd), tt)
    place(fx, chaching(), a + 3.35)
place(fx, whoosh(.5), T_OUT - .4)
place(fx, chaching(), T_OUT + .85, .8)

# Sprecher
voice = PiperVoice.load(sys.argv[1])
cfg = SynthesisConfig(speaker_id=SPEAKER_ID, length_scale=LENGTH_SCALE, noise_scale=0.667, noise_w_scale=0.8)
LINES = [(0.3, "Drei Autfits. Was kostet der Look?")]
for i, (q, a) in enumerate([("Autfit eins: Street.", "Zusammen nur dreiundfünfzig Franken."),
                            ("Autfit zwei: Kolledsch.", "Nur fünfundfünfzig Franken."),
                            ("Autfit drei: für Kids.", "Nur fünfundzwanzig Franken!")]):
    LINES += [(O0 + i * OD + .25, q), (O0 + i * OD + 3.45, a)]
LINES += [(T_OUT + .3, "Dein kompletter Look ab fünfundzwanzig Franken."), (T_OUT + 3.0, "Rieteel Schopp, L G L L, Punkt C H.")]
vo = np.zeros(N); prev = 0
for at, text in LINES:
    bio = io.BytesIO()
    with wave.open(bio, "wb") as wf: voice.synthesize_wav(text, wf, syn_config=cfg)
    bio.seek(0)
    with wave.open(bio, "rb") as wf:
        sr = wf.getframerate(); x = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    x = np.interp(np.arange(0, len(x), sr / SR), np.arange(len(x)), x)
    nz = np.nonzero(np.abs(x) > .01)[0]; x = x[max(0, nz[0] - 200):nz[-1] + 2000]
    start = max(at, prev + .1); place(vo, x, start); prev = start + len(x) / SR
    print(f"{start:6.2f}–{prev:6.2f}  {text}")
vo = polish(vo)

ev = np.convolve(np.abs(vo), np.ones(int(SR * .25)) / int(SR * .25), mode="same")
duck = 1 - .5 * np.clip(ev / (ev.max() + 1e-9) * 3, 0, 1)
music = music / (np.abs(music).max() + 1e-9)
mix = np.tanh((music * .62 * duck + fx * .8 + vo) * 1.1) * .92
out = (np.clip(np.stack([mix, mix], 1), -1, 1) * 32767).astype(np.int16)
with wave.open(sys.argv[2], "wb") as wf:
    wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(SR); wf.writeframes(out.tobytes())
print("ok", sys.argv[2])
