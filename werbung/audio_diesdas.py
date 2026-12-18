"""Ton für „Dies oder Das?“ (video8.html): Sprecher (Piper, offline), fröhlicher House-Beat, Pop- und Kassen-Effekte.
Aufruf: python audio_diesdas.py <piper-modell.onnx> <ausgabe.wav> [video8_subs.js]"""
import sys, wave, io, json
import numpy as np
from scipy.signal import lfilter, butter
from piper import PiperVoice
from piper.config import SynthesisConfig
from voice_fx import SPEAKER_ID, LENGTH_SCALE, polish

SR = 44100; DUR = 27.0; N = int(SR * DUR)
rng = np.random.default_rng(8)
R0, RD = 2.8, 4.6
T_OUT = R0 + 4 * RD

def ta(sec): return np.arange(int(SR * sec)) / SR
def place(buf, sig, at, gain=1.0):
    i = int(at * SR); j = min(len(buf), i + len(sig))
    if j > i and i >= 0: buf[i:j] += sig[:j - i] * gain
def lp(x, fc): b, a = butter(2, fc / (SR / 2), 'low'); return lfilter(b, a, x)
def hp(x, fc): b, a = butter(2, fc / (SR / 2), 'high'); return lfilter(b, a, x)
def note(m): return 440 * 2 ** ((m - 69) / 12)

# House-Instrumente
def kick():
    t = ta(.3); f = 50 + 110 * np.exp(-t / .035)
    return np.tanh(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / .14) * 1.6) * .9
def clap():
    out = np.zeros(int(SR * .25))
    for k, d in enumerate([0, .011, .022]):
        t = ta(.25 - d); n = hp(lp(rng.standard_normal(len(t)), 5000), 1100)
        place(out, n * np.exp(-t / (.012 if k < 2 else .07)), d)
    return out * .35
def ohat():
    t = ta(.16); return hp(rng.standard_normal(len(t)), 7000) * np.exp(-t / .05) * .13
def chat():
    t = ta(.04); return hp(rng.standard_normal(len(t)), 8000) * np.exp(-t / .012) * .08
def stab(freqs, d=.22, v=.16):
    t = ta(d); s = np.zeros_like(t)
    for f in freqs:
        for det in (-.006, .006):                    # zwei leicht verstimmte Sägezähne = breiter Synth
            ph = (f * (1 + det) * t) % 1; s += 2 * ph - 1
    e = np.minimum(1, t / .004) * np.exp(-t / .09)
    return lp(s, 3200) * e * v / len(freqs)
def bass(f, d, v=.32):
    t = ta(d); s = np.sin(2 * np.pi * f * t) + .35 * np.sin(4 * np.pi * f * t)
    return lp(s, 600) * np.minimum(1, t / .006) * np.minimum(1, (d - t) / .03) * np.exp(-t / .25) * v

# Effekte
def whoosh(d=.4):
    t = ta(d); n = rng.standard_normal(len(t))
    lo = lp(n, 1500); hi = lp(n, 4500)
    mix = lo + (hi - lo) * (t / d)                   # wird nach oben hin heller
    return hp(mix, 400) * np.sin(np.pi * t / d) ** 2 * .2
def pop(f0=600):
    t = ta(.09); f = f0 + 1400 * np.exp(-t / .012)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / .025) * .3
def impact():
    t = ta(.7); f = 40 + 90 * np.exp(-t / .05)
    s = np.tanh(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / .25) * 2) * .55
    n = lp(rng.standard_normal(len(t)), 2500) * np.exp(-t / .12) * .2
    return s + n
def riser(d=.45):
    t = ta(d); f = 300 + 1500 * (t / d) ** 2
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * (t / d) ** 2 * .07
def chaching():
    out = np.zeros(int(SR * 1.1)); t = ta(.9)
    for f, d in [(2093, 0), (2637, .06), (3136, .12)]:
        place(out, np.sin(2 * np.pi * f * t) * np.exp(-t / .25) * .15, d)
    place(out, hp(rng.standard_normal(int(SR * .12)), 3000) * np.exp(-ta(.12) / .03) * .25, 0)
    return out
def tick():
    t = ta(.03); return np.sin(2 * np.pi * 2400 * t) * np.exp(-t / .006) * .12

music = np.zeros(N); fx = np.zeros(N)
bpm = 120; beat = 60 / bpm
# Am – F – C – G, fröhlich-treibend
prog = [([69, 72, 76], 45), ([65, 69, 72], 41), ([60, 64, 67], 48), ([67, 71, 74], 43)]
bars = int(DUR / (beat * 4)) + 1
for bar in range(bars):
    b0 = bar * beat * 4; ch, bn = prog[bar % 4]
    full = bar >= 1                                   # erster Takt nur Synth + Bass, dann alles
    for q in range(4):
        tq = b0 + q * beat
        if full: place(music, kick(), tq)
        place(music, bass(note(bn), beat * .45), tq + beat / 2)   # Bass auf dem Offbeat
        place(music, ohat(), tq + beat / 2, .9 if full else .5)
        for s in (0, 1, 3): place(music, chat(), tq + s * beat / 4, .7)
    if full:
        place(music, clap(), b0 + beat); place(music, clap(), b0 + beat * 3)
    for s in (0, 3, 6, 10, 12, 14):                  # Synth-Stabs im 16tel-Raster
        place(music, stab([note(m) for m in ch]), b0 + s * beat / 4, 1 if s in (0, 6, 12) else .7)

music = lp(music, 9000)
fade = np.ones(N); t_all = np.arange(N) / SR
fade[t_all < .5] = np.linspace(.4, 1, np.sum(t_all < .5))
fade[t_all > DUR - 1.5] = np.linspace(1, 0, np.sum(t_all > DUR - 1.5)); music *= fade

# Effekte im Takt der Szenen
for k in range(3): place(fx, pop(500 + k * 150), .2 + k * .28)          # DIES / oder / DAS?
place(fx, pop(900), 1.15, .8)                                            # Kommentar-Hinweis
for i in range(4):
    a = R0 + i * RD
    place(fx, whoosh(), a - .4)
    place(fx, pop(700), a + .62, 1.1)                                    # ODER?-Knopf
    place(fx, riser(), a + 2.05)
    place(fx, impact(), a + 2.5); place(fx, chaching(), a + 2.6, .8)     # „Oder einfach beide“
place(fx, whoosh(.5), T_OUT - .45)
place(fx, pop(800), T_OUT + .85)
for k in range(3): place(fx, tick(), T_OUT + 1.1 + k * .12)
place(fx, pop(1000), T_OUT + 1.65, .8)

# Sprecher – jede Zeile wird Satz für Satz erzeugt, damit die Untertitel genau mitlaufen.
# (Zeitpunkt, gesprochener Text, Untertitel pro Satz; *Wort* = rot hervorgehoben)
voice = PiperVoice.load(sys.argv[1])
cfg = SynthesisConfig(speaker_id=SPEAKER_ID, length_scale=LENGTH_SCALE, noise_scale=0.667, noise_w_scale=0.8)
LINES = [(0.3, "Dies oder das? Schreib's in die Kommentare!", ["Dies oder das?", "Schreib's in die *Kommentare*!"])]
for i, (q, qs, ans, ans_s) in enumerate([
        ("Camo-Shirt oder Polo?", "Camo-Shirt *oder* Polo?", "Oder beide: dreiunddreissig Franken.", "Oder beide: *33 Franken*."),
        ("Bunte Sniker oder Skeit-Schuhe?", "Bunte Sneaker *oder* Skate-Schuhe?", "Beide: fünfundsechzig Franken.", "Beide: *65 Franken*."),
        ("Cap oder Mütze?", "Cap *oder* Mütze?", "Beide: nur dreizehn Franken!", "Beide: nur *13 Franken*!"),
        ("Und für Kids: welche Hose?", "Und für Kids: *welche* Hose?", "Beide: fünfundzwanzig Franken.", "Beide: *25 Franken*.")]):
    LINES += [(R0 + i * RD + .3, q, [qs]), (R0 + i * RD + 2.55, ans, [ans_s])]
LINES += [(T_OUT + .3, "Warum wählen? Nimm einfach beide.", ["Warum wählen?", "Nimm einfach *beide*."]),
          (T_OUT + 2.4, "Rieteel Schopp, L G L L, Punkt C H.", ["*retailshoplgll.ch*"])]
vo = np.zeros(N); prev = 0; SUBS = []
for at, text, shows in LINES:
    chunks = list(voice.synthesize(text, cfg))
    assert len(chunks) == len(shows), (text, len(chunks))
    parts, marks, pos = [], [], 0
    for c in chunks:
        a = c.audio_float_array.astype(np.float32)
        a = np.interp(np.arange(0, len(a), c.sample_rate / SR), np.arange(len(a)), a)
        nz = np.nonzero(np.abs(a) > .01)[0]
        marks.append((pos + nz[0], pos + nz[-1])); parts.append(a); pos += len(a)
    x = np.concatenate(parts); t0 = max(0, marks[0][0] - 200)
    x = x[t0:marks[-1][1] + 2000]
    start = max(at, prev + .1); place(vo, x, start); prev = start + len(x) / SR
    for (m0, m1), show in zip(marks, shows):
        SUBS.append([round(start + (m0 - t0) / SR, 3), round(start + (m1 - t0) / SR, 3), show])
    print(f"{start:6.2f}–{prev:6.2f}  {text}")
if len(sys.argv) > 3:   # Untertitel-Zeiten für video8.html
    with open(sys.argv[3], "w", encoding="utf-8") as f:
        f.write("// Automatisch erzeugt von audio_diesdas.py: [Start, Ende, Text]\nwindow.SUBS = [\n  "
                + ",\n  ".join(json.dumps(r, ensure_ascii=False) for r in SUBS) + "\n];\n")
vo = polish(vo)

ev = np.convolve(np.abs(vo), np.ones(int(SR * .25)) / int(SR * .25), mode="same")
duck = 1 - .55 * np.clip(ev / (ev.max() + 1e-9) * 3, 0, 1)
music = music / (np.abs(music).max() + 1e-9)
mix = np.tanh((music * .55 * duck + fx * .75 + vo) * 1.1) * .92
out = (np.clip(np.stack([mix, mix], 1), -1, 1) * 32767).astype(np.int16)
with wave.open(sys.argv[2], "wb") as wf:
    wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(SR); wf.writeframes(out.tobytes())
print("ok", sys.argv[2])
