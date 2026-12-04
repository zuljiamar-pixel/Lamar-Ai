"""Ton für „Schätz den Preis!“ (video6.html): Sprecher (Piper, offline), eigene Musik, Effekte.
Aufruf: python audio_preis.py <piper-modell.onnx> <ausgabe.wav>"""
import sys, wave, io
import numpy as np
from scipy.signal import lfilter, butter
from piper import PiperVoice
from piper.config import SynthesisConfig
from voice_fx import SPEAKER_ID, LENGTH_SCALE, polish

SR = 44100; DUR = 26.0; N = int(SR * DUR)
rng = np.random.default_rng(11)
R0, RD = 2.6, 4.6
T_OUT = R0 + 4 * RD

def ta(sec): return np.arange(int(SR * sec)) / SR
def place(buf, sig, at, gain=1.0):
    i = int(at * SR); j = min(len(buf), i + len(sig))
    if j > i and i >= 0: buf[i:j] += sig[:j - i] * gain
def lp(x, fc): b, a = butter(2, fc / (SR / 2), 'low'); return lfilter(b, a, x)
def hp(x, fc): b, a = butter(2, fc / (SR / 2), 'high'); return lfilter(b, a, x)
def note(m): return 440 * 2 ** ((m - 69) / 12)

def kick():
    t = ta(.35); f = 48 + 100 * np.exp(-t / .04)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / .14)
def clap():
    t = ta(.22); n = hp(lp(rng.standard_normal(len(t)), 6500), 1000)
    return n * np.exp(-t / .06) * .4
def hat(o=False):
    t = ta(.25 if o else .05); return hp(rng.standard_normal(len(t)), 7500) * np.exp(-t / (.08 if o else .015)) * .15
def bass(f, d, v=.3):
    t = ta(d); s = np.tanh(2 * np.sin(2 * np.pi * f * t))
    return lp(s, 800) * np.minimum(1, t / .01) * np.minimum(1, (d - t) / .03) * v
def pluck(f, d=.3, v=.16):
    t = ta(d); s = np.sin(2 * np.pi * f * t) + .4 * np.sign(np.sin(2 * np.pi * f * t))
    return lp(s, 3000) * np.exp(-t / .1) * v
def marimba(f, d=.5, v=.25):
    t = ta(d); return (np.sin(2 * np.pi * f * t) + .25 * np.sin(2 * np.pi * f * 4 * t) * np.exp(-t / .02)) * np.exp(-t / .16) * v
def tick(hi=False):
    t = ta(.06); f = 2400 if hi else 1700
    return np.sin(2 * np.pi * f * t) * np.exp(-t / .01) * .45
def chaching():
    out = np.zeros(int(SR * 1.2)); t = ta(1.0)
    for k, (f, d) in enumerate([(2093, 0), (2637, .06), (3136, .12)]):
        place(out, np.sin(2 * np.pi * f * t) * np.exp(-t / .25) * .16, d)
    n = hp(rng.standard_normal(int(SR * .15)), 3000) * np.exp(-ta(.15) / .03) * .25
    place(out, n, 0); return out
def impact():
    t = ta(.9); f = 40 + 80 * np.exp(-t / .06)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / .3)
    n = hp(rng.standard_normal(len(t)), 2500) * np.exp(-t / .25) * .25
    return (s + n) * .9
def whoosh(d=.35):
    t = ta(d); return hp(lp(rng.standard_normal(len(t)), 4000), 500) * np.sin(np.pi * t / d) ** 2 * .16
def pop():
    t = ta(.08); f = 1000 * np.exp(-t / .025) + 350
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / .03) * .3

music = np.zeros(N); fx = np.zeros(N)
bpm = 112; beat = 60 / bpm
bass_prog = [43, 45, 41, 48]                       # G A F C
chords = [[67, 71, 74], [69, 72, 76], [65, 69, 72], [67, 72, 76]]

# Groove über die ganze Länge, während der Countdowns leiser (Spannung)
bars = int(DUR / (beat * 4)) + 1
for bar in range(bars):
    b0 = bar * beat * 4
    bn = bass_prog[bar % 4]; ch = chords[bar % 4]
    for q in range(4):
        place(music, kick(), b0 + q * beat, .9)
        if q in (1, 3): place(music, clap(), b0 + q * beat)
    for h in range(8): place(music, hat(o=(h % 4 == 3)), b0 + h * beat / 2)
    for st, ln in [(0, .5), (.5, .5), (1.5, .5), (2, 1), (3, .5), (3.5, .5)]:
        place(music, bass(note(bn - 12 + (12 if st in (.5, 3.5) else 0)), ln * beat - .02), b0 + st * beat)
    for k, st in enumerate([0, .75, 1.5, 2.5, 3.25]):
        place(music, marimba(note(ch[k % 3] + (12 if k == 4 else 0))), b0 + st * beat)

# Lautstärke-Kurve der Musik: Countdown gedämpft, Reveal laut
gain = np.ones(N) * .9
t_all = np.arange(N) / SR
gain[t_all < 2.4] = .55
for r in range(4):
    a = R0 + r * RD
    m = (t_all >= a + 1.5) & (t_all < a + 3.0); gain[m] = .3
gain = np.convolve(gain, np.ones(2000) / 2000, mode="same")
gain[t_all > DUR - 1.2] *= np.linspace(1, 0, np.sum(t_all > DUR - 1.2))
music *= gain

# Effekte
place(fx, whoosh(.5), .05, 1.0)
for r in range(4):
    a = R0 + r * RD
    place(fx, whoosh(), a - .35)
    for k in range(3): place(fx, pop(), a + .45 + k * .3)
    for k in range(3): place(fx, tick(hi=(k == 2)), a + 1.55 + k * .48)
    place(fx, impact(), a + 3.0)
    place(fx, chaching(), a + 3.08)
place(fx, whoosh(.5), T_OUT - .35)
place(fx, impact(), T_OUT + .5, .7)
place(fx, chaching(), T_OUT + .8, .9)

# Sprecher
voice = PiperVoice.load(sys.argv[1])
cfg = SynthesisConfig(speaker_id=SPEAKER_ID, length_scale=LENGTH_SCALE, noise_scale=0.667, noise_w_scale=0.8)
LINES = [(0.25, "Schätz mal, was das kostet!")]
for r, (q, a) in enumerate([("Das Camo-Shirt?", "Nur achtzehn Franken!"), ("Und die Schuhe?", "Nur dreissig Franken!"),
                            ("Das Polo?", "Nur fünfzehn Franken!"), ("Und die Mütze?", "Nur fünf Franken!")]):
    LINES += [(R0 + r * RD + .25, q), (R0 + r * RD + 3.2, a)]
LINES += [(T_OUT + .35, "Alles ab fünf Franken."), (T_OUT + 1.7, "Rieteel Schopp, L G L L, Punkt C H.")]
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
mix = np.tanh((music * .6 * duck + fx * .75 + vo) * 1.1) * .92
out = (np.clip(np.stack([mix, mix], 1), -1, 1) * 32767).astype(np.int16)
with wave.open(sys.argv[2], "wb") as wf:
    wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(SR); wf.writeframes(out.tobytes())
print("ok", sys.argv[2])
