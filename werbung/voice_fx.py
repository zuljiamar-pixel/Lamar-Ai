"""Gemeinsame Sprecher-Einstellungen für die Werbevideos.
Stimme: Piper „thorsten_emotional“ (fröhlich, speaker 0) – vom Kunden ausgewählt.
polish(): Klang wie Radio-Werbung (Bassfilter, Präsenz-Anhebung, Kompressor)."""
import numpy as np
from scipy.signal import lfilter, butter

SPEAKER_ID = 0          # 0 = fröhlich (amused) im Modell de_DE-thorsten_emotional-medium
LENGTH_SCALE = 0.92     # etwas zügiger als normal

def _peak(fc, gain_db, q, sr):
    a = 10 ** (gain_db / 40); w = 2 * np.pi * fc / sr; al = np.sin(w) / (2 * q)
    b = [1 + al * a, -2 * np.cos(w), 1 - al * a]; den = [1 + al / a, -2 * np.cos(w), 1 - al / a]
    return np.array(b) / den[0], np.array(den) / den[0]

def polish(x, sr=44100):
    b, a = butter(2, 80 / (sr / 2), 'high'); x = lfilter(b, a, x)
    b, a = _peak(220, -2.0, 1.0, sr); x = lfilter(b, a, x)
    b, a = _peak(3200, 3.0, 1.2, sr); x = lfilter(b, a, x)
    # einfacher Kompressor (Schwelle -20 dB, Ratio 3:1)
    env = np.abs(x); k = int(sr * .01)
    env = np.convolve(env, np.ones(k) / k, mode="same") + 1e-9
    thr = 10 ** (-20 / 20) * np.max(env)
    gain = np.where(env > thr, (thr / env) ** (1 - 1 / 3), 1.0)
    gain = np.convolve(gain, np.ones(k * 4) / (k * 4), mode="same")
    x = x * gain
    return x / (np.max(np.abs(x)) + 1e-9) * 0.9
