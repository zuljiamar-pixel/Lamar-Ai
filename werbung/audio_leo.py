"""Ton für das Leo-Video: Sprecher (Piper, offline), selbst komponierte Musik und Effekte.
Aufruf: python audio_leo.py <piper-modell.onnx> <ausgabe.wav>
Braucht: piper-tts, numpy, scipy. Die Musik wird hier synthetisch erzeugt (keine fremden Rechte)."""
import sys, wave, io
import numpy as np
from scipy.signal import lfilter, butter
from piper import PiperVoice
from piper.config import SynthesisConfig
from voice_fx import SPEAKER_ID, LENGTH_SCALE, polish

SR = 44100
DUR = 26.5
N = int(SR * DUR)
rng = np.random.default_rng(7)

def t_arr(sec): return np.arange(int(SR * sec)) / SR
def place(buf, sig, at, gain=1.0):
    i = int(at * SR); j = min(len(buf), i + len(sig))
    if j > i: buf[i:j] += sig[:j - i] * gain
def env(n, a=0.005, r=0.2, total=None):
    t = np.arange(n) / SR
    e = np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / r)
    return e
def lp(x, fc):
    b, a = butter(2, fc / (SR / 2), 'low'); return lfilter(b, a, x)
def hp(x, fc):
    b, a = butter(2, fc / (SR / 2), 'high'); return lfilter(b, a, x)
def note(m): return 440 * 2 ** ((m - 69) / 12)

# ---------- Instrumente ----------
def piano(f, dur, vel=1.0):
    t = t_arr(dur); s = np.zeros_like(t)
    for k, a in [(1, 1), (2, .45), (3, .22), (4, .12), (5, .06)]:
        s += a * np.sin(2 * np.pi * f * k * t) * np.exp(-t * (1.6 + k * .9))
    return s * np.minimum(1, t / .004) * vel * .25
def pad(freqs, dur, vol=.08):
    t = t_arr(dur); s = np.zeros_like(t)
    for f in freqs:
        for d in (-.12, .12):
            ph = 2 * np.pi * f * (1 + d / 100) * t
            s += 2 * (ph / (2 * np.pi) % 1) - 1          # Sägezahn
    s = lp(s, 1200)
    e = np.minimum(1, t / .6) * np.minimum(1, (dur - t) / .6)
    return s * e * vol / len(freqs)
def pluck(f, dur=.35, vol=.18):
    t = t_arr(dur); s = np.sign(np.sin(2 * np.pi * f * t)) * .5 + np.sin(2 * np.pi * f * t)
    return lp(s, 2600) * np.exp(-t / .12) * vol
def kick():
    t = t_arr(.4); f = 45 + 95 * np.exp(-t / .045)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / .16) * .9
def clap():
    t = t_arr(.25); n = rng.standard_normal(len(t))
    n = hp(lp(n, 6000), 900)
    e = np.exp(-t / .07) * (1 + .6 * (np.sin(2 * np.pi * 90 * t) > 0) * (t < .03))
    return n * e * .35
def hat(open_=False):
    t = t_arr(.3 if open_ else .06); n = hp(rng.standard_normal(len(t)), 7000)
    return n * np.exp(-t / (.09 if open_ else .018)) * .16
def bass(f, dur, vol=.32):
    t = t_arr(dur); s = np.tanh(1.8 * np.sin(2 * np.pi * f * t)) + .3 * np.sin(4 * np.pi * f * t)
    return lp(s, 900) * np.minimum(1, t / .01) * np.minimum(1, (dur - t) / .03) * vol
def riser(dur):
    t = t_arr(dur); n = rng.standard_normal(len(t))
    out = np.zeros_like(n); seg = len(n) // 8
    for k in range(8):
        part = n[k * seg:(k + 1) * seg]
        out[k * seg:(k + 1) * seg] = hp(part, 300 + k * 900)
    sweep = np.sin(2 * np.pi * np.cumsum(200 + 900 * (t / dur) ** 2) / SR) * .25
    return (out * .12 + sweep * .5) * (t / dur) ** 2

# ---------- Effekte ----------
def pop():
    t = t_arr(.09); f = 900 * np.exp(-t / .03) + 300
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / .03) * .35
def tap():
    t = t_arr(.05); return np.sin(2 * np.pi * 1800 * t) * np.exp(-t / .008) * .25
def ding():
    t = t_arr(1.0)
    return (np.sin(2 * np.pi * 1318.5 * t) + .6 * np.sin(2 * np.pi * 1975.5 * t)) * np.exp(-t / .35) * .18
def thud():
    t = t_arr(.5); f = 40 + 60 * np.exp(-t / .05)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / .15)
    n = lp(rng.standard_normal(len(t)), 600) * np.exp(-t / .05) * .4
    return (s + n) * .8
def whoosh(dur=.45):
    t = t_arr(dur); n = rng.standard_normal(len(t))
    e = np.sin(np.pi * t / dur) ** 2
    return hp(lp(n, 3500), 400) * e * .14
def sparkle():
    out = np.zeros(int(SR * .8))
    for k, m in enumerate([88, 91, 95, 100]):
        place(out, np.sin(2 * np.pi * note(m) * t_arr(.4)) * np.exp(-t_arr(.4) / .1) * .08, k * .07)
    return out

music = np.zeros(N); fx = np.zeros(N)

# Teil A (0–5 s): traurig, Klavier in a-Moll
for at, ch in [(0.0, [57, 60, 64]), (1.25, [53, 57, 60]), (2.5, [55, 59, 62]), (3.75, [52, 56, 59])]:
    for k, m in enumerate(ch): place(music, piano(note(m), 2.2, .9), at + k * .03)
    place(music, piano(note(ch[0] - 12), 2.4, .7), at)
place(music, pad([note(57), note(60), note(64)], 5.0, .05), 0)
for at, m in [(0.6, 76), (1.85, 72), (3.1, 74), (4.2, 71)]:
    place(music, piano(note(m), 1.2, .5), at)

# Teil B (5–11 s): Hoffnung, Plucks in C-Dur, leise Hi-Hats
bpm = 100; beat = 60 / bpm
prog_b = [[60, 64, 67], [55, 59, 62], [57, 60, 64], [53, 57, 60]]
t0 = 5.0
for bar in range(4):
    ch = prog_b[bar]
    place(music, pad([note(m) for m in ch], beat * 4 + .3, .06), t0 + bar * beat * 4)
    for s16 in range(8):
        m = ch[s16 % 3] + (12 if s16 % 4 == 3 else 0)
        place(music, pluck(note(m + 12)), t0 + bar * beat * 4 + s16 * beat / 2)
    for h in range(8):
        place(music, hat(), t0 + bar * beat * 4 + h * beat / 2, .7 if bar >= 2 else .35)
    place(music, bass(note(ch[0] - 24), beat * 4 - .05, .2), t0 + bar * beat * 4)

# Teil C (11–14.2 s): Paket, Aufbau zum Drop
place(music, riser(3.2), 11.0)
for k in range(16):
    place(music, clap(), 12.6 + k * (1.6 / 16) * (1 - k / 40), .25 + k * .03)
place(music, pad([note(55), note(59), note(62)], 3.2, .05), 11.0)

# Teil D (14.2–20.2 s): Drop, cooler Beat
t0 = 14.2
prog_d = [45, 41, 48, 43]          # A, F, C, G (Bass)
chords_d = [[57, 60, 64], [53, 57, 60], [55, 60, 64], [55, 59, 62]]
bars_d = int((20.2 - t0) / (beat * 4)) + 1
for bar in range(bars_d):
    b0 = t0 + bar * beat * 4
    ch = chords_d[bar % 4]; bn = prog_d[bar % 4]
    for q in range(4):
        place(music, kick(), b0 + q * beat, 1.0)
        if q in (1, 3): place(music, clap(), b0 + q * beat)
    for h in range(8):
        place(music, hat(open_=(h % 4 == 3)), b0 + h * beat / 2)
    for k, (st, ln) in enumerate([(0, .75), (.75, .25), (1.5, .5), (2.5, .5), (3.0, 1.0)]):
        place(music, bass(note(bn - 12 + (12 if k == 3 else 0)), ln * beat), b0 + st * beat)
    for st in (0, 1.5, 2.5):
        for m in ch: place(music, pluck(note(m + 12), .25, .11), b0 + st * beat)
place(music, kick(), 14.2, 1.2)

# Teil E (20.2–26.5 s): Ausklang
for at, ch in [(20.2, [57, 60, 64, 69]), (22.6, [53, 57, 60, 65]), (24.4, [55, 59, 62, 67])]:
    for k, m in enumerate(ch): place(music, piano(note(m), 3.0, .8), at + k * .04)
place(music, pad([note(57), note(60), note(64)], 6.3, .05), 20.2)
fade = np.ones(N); fs = int(SR * 24.8); fade[fs:] = np.linspace(1, 0, N - fs); music *= fade

# Effekte
for at in [1.9, 2.45, 3.0, 3.5, 15.8, 16.3, 16.8, 17.3]: place(fx, pop(), at + .02)
for at in [6.6, 8.35, 9.6]: place(fx, tap(), at)
place(fx, ding(), 9.85)
place(fx, thud(), 11.68, 1.0)
place(fx, whoosh(.35), 12.05, .8)
for at in [4.55, 10.55, 13.75, 19.75]: place(fx, whoosh(), at)
place(fx, sparkle(), 15.35)

# ---------- Sprecher ----------
model = sys.argv[1]
voice = PiperVoice.load(model)
cfg = SynthesisConfig(speaker_id=SPEAKER_ID, length_scale=LENGTH_SCALE, noise_scale=0.667, noise_w_scale=0.8)
LINES = [
    (0.3,  "Das ist Leo."),
    (1.55, "Jeden Tag lachen alle über seine Kleider."),
    (5.3,  "Eines Abends findet er Rieteel Schopp, L G L L."),
    (8.6,  "Ein paar Klicks. Bezahlt mit Twint."),
    (11.25, "Ein paar Tage später."),
    (14.45, "Montag. Neuer Look."),
    (16.4, "Und plötzlich wollen alle wissen, wo er das her hat."),
    (20.45, "Neuer Look. Neues Selbstvertrauen."),
    (23.2, "Rieteel Schopp, L G L L. Punkt C H."),
]
vo = np.zeros(N)
end_prev = 0
for at, text in LINES:
    bio = io.BytesIO()
    with wave.open(bio, "wb") as wf:
        voice.synthesize_wav(text, wf, syn_config=cfg)
    bio.seek(0)
    with wave.open(bio, "rb") as wf:
        sr = wf.getframerate(); x = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    # auf 44.1 kHz bringen
    idx = np.arange(0, len(x), sr / SR); x = np.interp(idx, np.arange(len(x)), x)
    nz = np.nonzero(np.abs(x) > 0.01)[0]; x = x[max(0, nz[0] - 200):nz[-1] + 2000] if len(nz) else x
    start = max(at, end_prev + 0.12)
    place(vo, x, start)
    end_prev = start + len(x) / SR
    print(f"{start:6.2f}–{end_prev:6.2f}  {text}")

# Sprecher etwas wärmer/präsenter
vo = polish(vo)

# Ducking: Musik leiser, wenn gesprochen wird
envv = np.abs(vo); win = int(SR * .25); k = np.ones(win) / win
envv = np.convolve(envv, k, mode="same"); duck = 1 - 0.55 * np.clip(envv / (envv.max() + 1e-9) * 3, 0, 1)
music = music / (np.max(np.abs(music)) + 1e-9)
mix = music * 0.62 * duck + fx * 0.8 + vo * 1.0
mix = np.tanh(mix * 1.1) * 0.92
stereo = np.stack([mix, mix], axis=1)
out = (np.clip(stereo, -1, 1) * 32767).astype(np.int16)
with wave.open(sys.argv[2], "wb") as wf:
    wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(SR); wf.writeframes(out.tobytes())
print("ok", sys.argv[2], f"{DUR}s")
