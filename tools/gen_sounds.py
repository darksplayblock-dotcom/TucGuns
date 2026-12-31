#!/usr/bin/env python3
"""Синтез звуков (свои, без чужих записей). Нужны: numpy, soundfile."""
import json, os
import numpy as np
import soundfile as sf

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
ASSETS = os.path.join(ROOT, "src/main/resources/assets/tacguns")
SR = 44100
rng = np.random.default_rng(3)


def t(d):
    return np.arange(int(SR * d)) / SR


def lowpass(x, hz):
    n = len(x)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    return np.fft.irfft(X / (1 + (f / hz) ** 4), n)


def highpass(x, hz):
    return x - lowpass(x, hz)


def shot(body_hz, body_decay, crack_decay, tail, thump, length):
    x = t(length)
    n = lambda: rng.uniform(-1, 1, len(x))
    crack = highpass(n(), 1500) * np.exp(-x / crack_decay)
    body = lowpass(n(), body_hz) * np.exp(-x / body_decay) * 2.8
    low = np.sin(2 * np.pi * (thump * x + 90 * 0.03 * (1 - np.exp(-x / 0.03)))) * np.exp(-x / (body_decay * 1.3))
    echo = lowpass(n(), 900) * np.exp(-x / tail) * np.clip(x / 0.04, 0, 1) * 0.55
    s = np.tanh((crack * 1.1 + body + low * 1.3 + echo) * 1.6)
    s *= np.clip((length - x) / 0.08, 0, 1)
    return s * 0.92


def click(length, events):
    x = t(length)
    out = np.zeros(len(x))
    for at, freq, amp, dec in events:
        m = x >= at
        e = x[m] - at
        out[m] += amp * np.exp(-e / dec) * (highpass(rng.uniform(-1, 1, m.sum()), 2000) * 0.8
                                            + np.sin(2 * np.pi * freq * e) * 0.5
                                            + np.sin(2 * np.pi * freq * 1.63 * e) * 0.3)
    return np.clip(out, -0.95, 0.95)


# body_hz, body_decay, crack_decay, tail, thump, length
SHOTS = {
    "glock17": (2600, .045, .012, .12, 95, .55), "usp45": (1900, .055, .012, .13, 80, .6),
    "m9": (2400, .050, .011, .12, 90, .55), "deagle": (1500, .095, .016, .28, 55, 1.1),
    "revolver": (1700, .085, .018, .25, 62, 1.0), "mp5": (2500, .040, .010, .11, 100, .45),
    "ump45": (1700, .052, .010, .12, 78, .5), "p90": (3300, .032, .010, .10, 120, .4),
    "uzi": (2800, .038, .012, .10, 105, .4), "ak47": (1500, .075, .014, .24, 62, .95),
    "m4a1": (2300, .060, .012, .22, 80, .85), "m16a4": (2100, .062, .013, .24, 75, .9),
    "scar_h": (1500, .085, .015, .28, 58, 1.0), "aug": (2000, .060, .012, .22, 82, .85),
    "famas": (2400, .055, .014, .20, 88, .8), "awp": (1100, .160, .022, .55, 42, 2.0),
    "svd": (1350, .120, .018, .42, 50, 1.6), "kar98k": (1300, .125, .020, .46, 50, 1.7),
    "m870": (1000, .120, .020, .32, 46, 1.2), "saiga12": (1100, .100, .018, .28, 50, 1.0),
    "m249": (1600, .070, .013, .22, 66, .75),
}

MECH = {
    "mag_out": (0.3, [(0.0, 900, .6, .012), (0.09, 500, .45, .03)]),
    "mag_in": (0.3, [(0.0, 420, .5, .025), (0.11, 1100, .85, .014)]),
    "bolt": (0.45, [(0.0, 1300, .55, .015), (0.07, 700, .35, .04), (0.22, 1600, .8, .014)]),
    "pump": (0.5, [(0.0, 600, .7, .025), (0.06, 350, .4, .05), (0.24, 800, .85, .02)]),
    "shell_in": (0.2, [(0.0, 750, .55, .012), (0.06, 1500, .4, .008)]),
    "empty": (0.12, [(0.0, 2100, .55, .007)]),
    "casing": (0.3, [(0.0, 3900, .25, .03), (0.09, 4400, .15, .025), (0.16, 4100, .08, .02)]),
    "hit": (0.08, [(0.0, 1800, .5, .012)]),
}


def main():
    out = os.path.join(ASSETS, "sounds")
    os.makedirs(out, exist_ok=True)
    index = {}
    for name, p in SHOTS.items():
        sf.write(os.path.join(out, f"shot_{name}.ogg"), shot(*p), SR, format="OGG", subtype="VORBIS")
        index[f"shot_{name}"] = {"subtitle": "subtitles.tacguns.shot", "sounds": [f"tacguns:shot_{name}"]}
    for name, (length, ev) in MECH.items():
        sf.write(os.path.join(out, f"{name}.ogg"), click(length, ev), SR, format="OGG", subtype="VORBIS")
        index[name] = {"subtitle": "subtitles.tacguns.mech", "sounds": [f"tacguns:{name}"]}
    with open(os.path.join(ASSETS, "sounds.json"), "w") as fh:
        json.dump(index, fh, indent=1)


if __name__ == "__main__":
    main()
