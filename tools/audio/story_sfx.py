#!/usr/bin/env python3
"""Sound for the chapter films of "Tourist Season": a cue list in, a stereo 44.1 kHz 16-bit WAV out.

    python3 tools/audio/story_sfx.py <cues.json> <out.wav> [--measure]
    python3 tools/audio/story_sfx.py --list

The cue list format is the last section of docs/story/screenplay.md:

    {"duration": 15.0, "cues": [{"t": 0.0, "cue": "amb_night_street", "dur": 15.0, "gain": 0.8},
                                {"t": 5.2, "cue": "window_open"},
                                {"t": 5.8, "cue": "babble", "who": "greet", "dur": 2.4, "mood": "grumpy"}]}

Everything is synthesised here from noise, sines and pulse trains (numpy only): no samples, no speech synthesis.
The building blocks, the bells, the gull, the footsteps, the suitcase wheels and the loudness meter come from
centraal_arrival_sfx.py, the track of the first film.

Every cue takes   t      seconds from the start of the film
                  gain   linear, default 1.0 (for `crowd` it is also the size of the crowd)
                  pan    -1 (left) .. 1 (right), default 0; [a, b] moves the sound from a to b
                  far    0 .. 1, default 0: push the sound into the distance (duller and quieter)
                  fade_in, fade_out   seconds
                  seed   any integer, to get a different take of the same cue
Beds (amb_*, crowd, organ) need `dur`; without it they run to the end of the film. Other options:
    organ          level 5 .. 0 (see ORGAN below), offset = seconds into the 9 s tune at which to start
    babble         who = greet | henk | koos | girl | preacher, mood = grumpy | cheerful | soft | shout, dur
    crowd          gain = size: more voices and feet as well as louder
    wheelie_cases  dur, count (cases, default 2)
    footsteps      dur, rate (steps per second, default 1.8)
    flag_rope      count (ticks, default 1)
    gull           calls (default 4)
    broom_sweep    strokes (default 2), or dur
    explosion_far  duck 0 .. 1 (default 0.75): how far every other sound drops for the seconds after the blast
Top level:  duration (seconds, required), target_lufs (default -16; about -30 for the Saturday film),
            fade_in / fade_out of the whole track (default 0.02 / 0.05 s). Other keys ("note") are ignored.

The mix is brought to target_lufs with the true peak under -1.5 dBFS, but never boosted by more than 12 dB:
a film of wind and a ticking rope stays quiet. Unknown cue names print a warning and are skipped.
The report prints loudness, peaks and the RMS of every second; --measure also asks ffmpeg's ebur128.
"""
import json
import os
import shutil
import subprocess
import sys
import warnings
import wave
import zlib

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import centraal_arrival_sfx as base  # noqa: E402
from centraal_arrival_sfx import SR, VOWELS, ad, place  # noqa: E402

TARGET_LUFS, MAX_BOOST_DB, TRUE_PEAK_DB, SAMPLE_CEILING_DB = -16.0, 12.0, -1.5, -2.5
TWO_PI = 2 * np.pi

# Level trims in dB, one per cue: the place to rebalance by ear. Set by meter, not by ear: before mastering a plain
# voice measures about -18 LUFS, the full organ -22, a crowd of gain 1 -25, the day beds -30 to -34, the night
# street -36 and the empty Saturday square -39; one-shots peak between -4 dBFS (door slam, bridge) and -19 (a rope
# tick).
TRIM = {
    "amb_square": -7.0, "amb_station_hall": 0.0, "amb_night_street": -3.0, "amb_street_morning": 0.0,
    "amb_canal": -5.0, "amb_dusk": -6.0, "amb_quiet": -3.0, "crowd": -3.0, "organ": -13.5,
    "wheelie_cases": -5.0, "bike_bell": -10.0, "tram_bell": -10.0, "gull": -5.0, "heron_croak": -7.0,
    "singing_lads": 2.0, "giggle": 2.0, "window_open": -3.0, "door_open": 0.0, "door_slam": -5.0,
    "broom_sweep": 2.0, "bikes_domino": -5.0, "keys_jingle": 4.0, "bridge_creak": 5.0, "megaphone_squeal": -8.0,
    "cash_box": -6.0, "coin": -6.0, "plunger_click": -9.0, "explosion_far": -2.0, "dust_settle": 0.0,
    "flag_rope": 0.0, "footsteps": 0.0, "paper_rustle": -14.0, "oranges_roll": 4.0, "whoosh": 0.0,
    "babble": 4.0,
}


# ---------------------------------------------------------------- building blocks

class CueError(Exception):
    """A cue that cannot be made as written; it is reported and left out."""


def fast_len(n):
    """The next length with only small prime factors: an FFT of an awkward length can be twenty times slower."""
    while True:
        m = n
        for p in (2, 3, 5):
            while m % p == 0:
                m //= p
        if m == 1:
            return n
        n += 1


def _padded(fn, x, *args):
    n = len(x)
    m = fast_len(n)
    return fn(x, *args) if m == n else fn(np.pad(x, (0, m - n)), *args)[:n]


def band(x, lo=None, hi=None, order=2.0, tilt=0.0):
    """The first film's zero-phase band filter (tilt in dB per octave round 1 kHz)."""
    return _padded(base.band, x, lo, hi, order, tilt)


def peak_filter(x, fc, q):
    """The first film's resonance at fc."""
    return _padded(base.peak_filter, x, fc, q)


def nsamp(d):
    return max(1, int(round(d * SR)))


def tsec(d):
    return np.arange(nsamp(d)) / SR


def noise(r, d):
    return r.standard_normal(nsamp(d))


def stereo_noise(r, d, lo, hi, tilt=0.0, order=2.0):
    return np.stack([band(noise(r, d), lo, hi, order, tilt) for _ in range(2)], axis=1)


def osc(freq, d=None, phase=0.0):
    """Sine. freq is a per-sample array, or a number with a length d in seconds."""
    f = np.full(nsamp(d), float(freq)) if d is not None else np.asarray(freq, float)
    return np.sin(TWO_PI * np.cumsum(f) / SR + phase)


def put(bus, sig, t, gain=1.0, p=0.0):
    """Add sig to bus at t seconds; a mono sig is panned into a stereo bus."""
    if bus.ndim == 2 and sig.ndim == 1:
        sig = base.pan(sig, p)
    place(bus, sig, t, gain)


def wander(r, d, rate, lo=0.0, hi=1.0):
    """A smooth random curve with about `rate` turns per second."""
    k = int(d * rate) + 3
    pts = r.uniform(lo, hi, k)
    x = np.linspace(0, k - 1.001, nsamp(d))
    i = x.astype(int)
    frac = (1 - np.cos(np.pi * (x - i))) / 2
    return pts[i] * (1 - frac) + pts[i + 1] * frac


def swell(n, a=1.0, b=1.0):
    """Envelope x^a (1-x)^b, peak 1."""
    x = np.linspace(0, 1, n)
    e = x ** a * (1 - x) ** b
    return e / max(e.max(), 1e-9)


def shape(x, peaks, lo=None, hi=None, order=2.0):
    """x through parallel resonances (fc, q, gain) and an optional band: one FFT each way, zero phase."""
    n = len(x)
    m = fast_len(n)
    f = np.fft.rfftfreq(m, 1 / SR)
    f[0] = 1e-3
    g = np.zeros_like(f)
    for fc, q, a in peaks:
        g += a / np.sqrt(1 + (q * (f / fc - fc / f)) ** 2)
    if lo:
        g *= 1 / np.sqrt(1 + (lo / f) ** (2 * order))
    if hi:
        g *= 1 / np.sqrt(1 + (f / hi) ** (2 * order))
    return np.fft.irfft(np.fft.rfft(x, m) * g, m)[:n]


def unit(x):
    """Scaled to an RMS of 1."""
    return x / (np.sqrt((x ** 2).mean()) + 1e-12)


def modal(r, d, modes, click=0.0):
    """A struck thing: decaying partials (freq, gain, decay seconds) and the knock itself."""
    t = tsec(d)
    out = np.zeros(len(t))
    for f, g, dec in modes:
        out += g * np.sin(TWO_PI * f * t + r.uniform(0, TWO_PI)) * np.exp(-t / dec)
    out *= np.minimum(1.0, t / 0.0008)
    if click:
        out += click * band(noise(r, d), 800, 7000) * ad(d, 0.0004, 0.003)[:len(t)]
    return out


def pulse_train(r, rate, jitter=0.15):
    """Impulses at a rate (Hz, per-sample array) with uneven spacing and size: the raw stuff of creaks and croaks."""
    ph = np.cumsum(rate) / SR
    idx = np.flatnonzero(np.diff(np.floor(ph)) > 0) + 1
    idx = np.clip(idx + (r.normal(0, jitter, len(idx)) * SR / rate[idx]).astype(int), 0, len(rate) - 1)
    out = np.zeros(len(rate))
    out[idx] = r.uniform(0.5, 1.0, len(idx))
    return out


def upsample2(x):
    """Twice the sample rate (the length should be a fast one)."""
    n = len(x)
    return np.fft.irfft(np.fft.rfft(x, axis=0), 2 * n, axis=0) * 2


def distant(x, far):
    """Air between us and the sound: duller, quieter."""
    if far <= 0:
        return x
    hi = 500 + 9000 * (1 - far) ** 2
    y = np.stack([band(x[:, ch], 90, hi) for ch in range(2)], axis=1) if x.ndim == 2 else band(x, 90, hi)
    return y * (1 - 0.6 * far)


def sprinkle(r, d, lo, hi, first=None):
    """Times of sparse events: gaps between lo and hi seconds."""
    t = r.uniform(0, hi) if first is None else first
    while t < d:
        yield t
        t += r.uniform(lo, hi)


# ---------------------------------------------------------------- air, water, people far off

def wind(r, d, whistle=0.3):
    """Wind in the open: a low rush that comes and goes, a thin whistle round a corner."""
    n = nsamp(d)
    gust = 0.3 + 0.7 * wander(r, d, 0.22) ** 1.5
    out = np.zeros((n, 2))
    for ch in range(2):
        rush = band(noise(r, d), 70, 600, tilt=-3) * 0.06 + band(noise(r, d), 600, 4500, tilt=-3) * 0.22
        out[:, ch] = rush * gust * (0.85 + 0.15 * wander(r, d, 0.6))
    if whistle:
        src = noise(r, d)
        for fc in (540.0, 810.0):
            w = peak_filter(src, fc * r.uniform(0.95, 1.05), 22.0) * wander(r, d, 0.35) ** 3 * gust
            out += base.pan(w, r.uniform(-0.6, 0.6)) * 0.5 * whistle
    return out


def water(r, d, rate=0.7, size=1.0, hull=0.0):
    """Small waves against stone: each lap a short wash and sometimes a glug. hull adds the hollow knock of a boat."""
    n = nsamp(d)
    env = np.zeros((n, 2))
    out = np.zeros((n, 2))
    t = r.uniform(0, 1.0 / rate)
    while t < d:
        length = r.uniform(0.22, 0.65) * size
        a, p = r.uniform(0.3, 1.0), r.uniform(-0.8, 0.8)
        put(env, swell(nsamp(length), 0.6, 1.8), t, a, p)
        if r.random() < 0.45:
            m = nsamp(0.07)
            glug = osc(r.uniform(260, 420) * (1 + 0.9 * np.linspace(0, 1, m) ** 2)) * swell(m, 0.3, 1.5)
            put(out, glug, t + 0.4 * length, 0.25 * a, p)
        if hull and r.random() < hull:
            knock = osc(r.uniform(120, 200), 0.25) * ad(0.25, 0.004, 0.05)
            put(out, knock, t + 0.2 * length, 0.25 * a, p)
        t += r.exponential(1.0 / rate) + 0.15
    for ch in range(2):
        wash = band(noise(r, d), 280, 2200, tilt=-2) + 0.3 * band(noise(r, d), 2500, 7500)
        out[:, ch] += wash * env[:, ch] * 0.5
    return out


def murmur(r, d, voices, live, spread=0.9):
    """Many people talking, too far to follow: the crowd voice of the first film, made at half rate to be quick."""
    sr = SR // 2
    n = fast_len(int(round(d * sr)) + 2)
    t = np.arange(n) / sr
    f = np.fft.rfftfreq(n, 1 / sr)
    f[0] = 1e-3
    gains = [sum(a / np.sqrt(1 + (9.0 * (f / fc - fc / f)) ** 2) for fc, a in zip(v, (1.0, 0.6, 0.25))) for v in VOWELS]
    out = np.zeros((n, 2))
    for _ in range(voices):
        f0 = r.choice([r.uniform(95, 150), r.uniform(170, 280), r.uniform(250, 380)],
                      p=[0.4, 0.4, 0.2] if live < 0.5 else [0.25, 0.45, 0.3])
        knots = np.arange(0, d + 0.5, r.uniform(0.16, 0.3))
        melody = f0 * 2 ** r.normal(0, 0.12 + 0.1 * live, len(knots))
        pitch = np.interp(t, knots, melody) * (1 + 0.012 * np.sin(TWO_PI * r.uniform(4, 6) * t))
        ph = np.cumsum(pitch) / sr
        spec = np.fft.rfft((2 * (ph % 1.0) - 1) + 0.25 * r.standard_normal(n))
        a, b = r.choice(len(VOWELS), 2, replace=False)
        blend = 0.5 + 0.5 * np.sin(TWO_PI * r.uniform(1.2, 2.6) * t + r.uniform(0, 6))
        v = np.fft.irfft(spec * gains[a], n) * blend + np.fft.irfft(spec * gains[b], n) * (1 - blend)
        syl = np.interp(t, knots, (r.random(len(knots)) < 0.72).astype(float))
        breath = np.arange(0, d + 2, 1.7)
        v *= syl * np.interp(t, breath, (r.random(len(breath)) < 0.75).astype(float))
        out += base.pan(v * r.uniform(0.5, 1.0), r.uniform(-spread, spread))
    return upsample2(out / np.sqrt(voices))[:nsamp(d)]


def tram_pass(r, d=5.0):
    """A tram somewhere across the square: its hum drawing up, left to right."""
    n = nsamp(d)
    t = np.arange(n) / SR
    v = np.clip(1 - t / (d * 0.9), 0, 1)
    hum = sum(g * osc(np.maximum(20, f0 * (0.35 + 0.65 * v))) for f0, g in ((98, 0.6), (196, 0.35), (588, 0.1)))
    hum += band(noise(r, d), 60, 500) * 1.2 * v
    a, b = sorted(r.uniform(-0.8, 0.8, 2))
    return base.pan(hum * np.minimum(1, t / 0.5) * v ** 0.4, np.linspace(a, b, n))


# ---------------------------------------------------------------- toy speech

# Who they are. f0 Hz; rate syllables per second; fscale the size of the head (formants); oq, cl the shape of the
# glottal pulse (cl small = pressed and bright, large = soft and round); hi the top of the voice; duty how much of
# each syllable sounds; range the size of the random pitch steps and decl the fall over a phrase, in semitones.
CHAR = {
    "greet": dict(f0=198, rate=6.6, fscale=1.08, oq=0.42, cl=0.02, hi=5500, nasal=0.7, gravel=0.08, breath=0.01,
                  vib=0.0, range=0.9, decl=4.0, duty=0.62, att=0.006, rel=0.018, cons=1.2, gain=1.0,
                  vw=(2, 1, 0.5, 0.3, 3, 3, 2, 1), cw=dict(t=3, k=3, p=1, s=1, m=1, none=1)),
    "henk": dict(f0=120, rate=5.0, fscale=0.95, oq=0.62, cl=0.07, hi=3600, nasal=0.1, gravel=0.0, breath=0.02,
                 vib=0.012, range=1.3, decl=5.0, duty=0.93, att=0.025, rel=0.05, cons=0.6, gain=1.0,
                 vw=(2, 3, 3, 2, 0.5, 1, 0.5, 0.3), cw=dict(m=4, p=1, t=0.5, none=2.5)),
    "koos": dict(f0=80, rate=5.4, fscale=0.88, oq=0.5, cl=0.03, hi=4200, nasal=0.15, gravel=1.0, breath=0.06,
                 vib=0.0, range=1.0, decl=4.0, duty=0.82, att=0.012, rel=0.03, cons=1.0, gain=1.0,
                 vw=(3, 3, 2, 1, 1, 1, 0.5, 0.2), cw=dict(r=3, k=2, m=1, t=1, none=1)),
    "girl": dict(f0=340, rate=7.0, fscale=1.25, oq=0.6, cl=0.05, hi=7500, nasal=0.05, gravel=0.0, breath=0.03,
                 vib=0.006, range=1.6, decl=5.0, duty=0.8, att=0.008, rel=0.025, cons=0.9, gain=1.0,
                 vw=(1.5, 0.5, 0.5, 0.5, 2, 2.5, 3, 3), cw=dict(t=2, s=2, p=1, m=1, k=1, none=1.5)),
    "preacher": dict(f0=148, rate=5.2, fscale=0.97, oq=0.4, cl=0.02, hi=5000, nasal=0.1, gravel=0.1, breath=0.01,
                     vib=0.015, range=1.8, decl=6.0, duty=0.9, att=0.012, rel=0.04, cons=0.8, gain=1.0, mega=True,
                     vw=(4, 3, 1, 1, 2, 2, 1, 1), cw=dict(m=2, p=1, t=1, k=0.5, s=0.5, none=2)),
}
LAD = dict(fscale=0.95, oq=0.5, cl=0.035, hi=4500, nasal=0.1, gravel=0.3, breath=0.04, vib=0.012, att=0.03, rel=0.06,
           cons=1.0)

# How they say it. bounce = alternate syllables up and down; glide = the bend inside a syllable; end, end_glide =
# the last syllable (a rising end is cheerful); all in semitones.
MOOD = {
    None: dict(rate=1.0, duty=1.0, range=1.0, decl=1.0, bounce=0.0, glide=-0.7, end=-1.5, end_glide=-2.5,
               pitch=1.0, gain=1.0, bright=1.0, drive=0.0),
    "grumpy": dict(rate=1.0, duty=0.72, range=0.35, decl=0.5, bounce=0.0, glide=-1.2, end=-2.0, end_glide=-3.0,
                   pitch=0.94, gain=1.2, bright=1.15, drive=0.0),
    "cheerful": dict(rate=1.06, duty=1.0, range=1.3, decl=0.6, bounce=1.6, glide=0.8, end=3.0, end_glide=3.5,
                     pitch=1.08, gain=1.05, bright=1.1, drive=0.0),
    "soft": dict(rate=0.82, duty=1.08, range=0.6, decl=0.8, bounce=0.0, glide=-0.6, end=-1.5, end_glide=-2.0,
                 pitch=0.97, gain=0.45, bright=0.55, drive=0.0),
    "shout": dict(rate=0.92, duty=1.05, range=1.2, decl=1.2, bounce=0.0, glide=-0.5, end=-1.0, end_glide=-3.0,
                  pitch=1.22, gain=2.0, bright=1.6, drive=2.2),
}


def glottal(r, f, oq, cl, gravel=0.0, breath=0.0):
    """The buzz of a voice for a per-sample pitch: the flow opens slowly and shuts fast. gravel roughens it."""
    n = len(f)
    if gravel:
        knots = np.arange(0, n + 400, 400)
        f = f * (1 + 0.04 * gravel * np.interp(np.arange(n), knots, r.standard_normal(len(knots))))
    ph = np.cumsum(f) / SR
    p = ph % 1.0
    g = np.where(p < oq, (p / oq) ** 2, np.where(p < oq + cl, 0.5 + 0.5 * np.cos(np.pi * (p - oq) / cl), 0.0))
    if gravel:
        cyc = ph.astype(int)
        amps = np.clip(1 + 0.3 * gravel * r.standard_normal(cyc[-1] + 2), 0.3, 1.7)
        amps[::2] *= 1 - 0.4 * gravel          # every other pulse weaker: the octave-down rattle of a rough voice
        g = g * amps[cyc]
    src = g - g.mean()
    if breath:
        src = src + breath * r.standard_normal(n) * (0.3 + g)
    return src


def syllable(r, ch, d, f_a, f_b, vowel, cons="", bright=1.0, scoop=0.0):
    """One syllable: an optional consonant, then a vowel at pitch f_a bending to f_b."""
    out = np.zeros(nsamp(d))
    lead = 0.0
    if cons in ("p", "t", "k"):
        lo, hi = {"p": (400, 1800), "t": (3000, 8000), "k": (1400, 3600)}[cons]
        put(out, band(noise(r, 0.02), lo, hi) * ad(0.02, 0.0005, 0.004)[:nsamp(0.02)], 0.0, 0.13 * ch["cons"])
        lead = 0.018
    elif cons == "s":
        put(out, band(noise(r, 0.06), 3200, 9000) * np.hanning(nsamp(0.06)), 0.0, 0.07 * ch["cons"])
        lead = 0.045
    vd = max(0.03, d - lead)
    m = nsamp(vd)
    x = np.linspace(0, 1, m)
    t = x * vd
    f = f_a * (f_b / f_a) ** x
    if scoop:
        f = f * 2 ** (-scoop / 12 * np.exp(-t / 0.06))
    if ch["vib"]:
        f = f * (1 + ch["vib"] * np.sin(TWO_PI * 5.6 * t + r.uniform(0, 6)) * np.minimum(1, t / 0.1))
    src = glottal(r, f, ch["oq"], ch["cl"] / bright, ch["gravel"], ch["breath"])
    v, s, nas = VOWELS[vowel], ch["fscale"], ch["nasal"]
    peaks = [(v[0] * s, 7.0, 1.0 - 0.45 * nas), (v[1] * s, 9.0, 0.8), (v[2] * s, 10.0, 0.5 * bright),
             (3500 * s, 8.0, 0.2 * bright)]
    if nas:
        peaks += [(270.0, 4.0, 0.5 * nas), (2900.0 * s, 6.0, 0.35 * nas)]
    y = shape(src, peaks, lo=70, hi=ch["hi"] * bright ** 0.5)
    y *= 0.1 / (np.sqrt((y ** 2).mean()) + 1e-9)          # every vowel equally loud, whatever its pitch and colour
    env = np.clip(np.minimum(t / ch["att"], (vd - t) / ch["rel"]), 0, 1)
    if cons == "m":
        env = env * (0.3 + 0.7 * np.clip((t - 0.045) / 0.015, 0, 1))                  # lips closed, then open
    elif cons == "r":
        env = env * (1 - 0.75 * (t < 0.075) * (0.5 + 0.5 * np.sin(TWO_PI * 27 * t)))  # a rolled r
    put(out, y * env, lead)
    return out


def megaphone(x, drive=1.6):
    """A hand megaphone: only the middle of the voice, the horn's own ring, the little amplifier overdriven."""
    y = band(x, 500, 3400, order=3)
    y = y + 1.5 * peak_filter(y, 1300, 3.0) + 1.2 * peak_filter(y, 2500, 4.0)
    ref = 3.0 * np.sqrt((y ** 2).mean()) + 1e-9
    y = band(np.tanh(y / ref * drive) * ref / max(1.0, drive * 0.7), 400, 4200)
    i = nsamp(0.095)
    y[i:] += 0.2 * y[:-i]                                                             # back off the station front
    return y * 0.9


def speak(r, who, d, mood):
    """A phrase of toy speech d seconds long."""
    ch, m = CHAR[who], MOOD[mood]
    count = max(1, int(round(d * ch["rate"] * m["rate"])))
    first, left = [], count
    while left > 0:                              # words of one to three syllables
        w = min(left, int(r.choice([1, 2, 2, 3, 3])))
        first += [True] + [False] * (w - 1)
        left -= w
    weight = r.uniform(0.85, 1.2, count)
    weight[-1] *= 1.35
    gaps = np.array([0.5 if (f and i > 0) else 0.0 for i, f in enumerate(first)])
    unit = d / (weight.sum() + gaps.sum())
    duty = float(np.clip(ch["duty"] * m["duty"], 0.3, 0.97))
    vw = np.array(ch["vw"], float)
    cons, cw = list(ch["cw"]), np.array(list(ch["cw"].values()), float)
    breath_ch = dict(ch, breath=ch["breath"] * 4 + 0.04) if mood == "soft" else ch
    out = np.zeros(nsamp(d) + nsamp(0.2))
    t, walk = 0.0, 0.0
    for i in range(count):
        t += gaps[i] * unit
        slot = weight[i] * unit
        x = i / max(1, count - 1)
        walk = 0.5 * walk + r.normal(0, ch["range"] * m["range"])
        st = ch["decl"] * m["decl"] * (0.5 - x) + walk + (1.0 if first[i] else 0.0)
        st += m["bounce"] * (1 if i % 2 == 0 else -1)
        glide = m["glide"]
        if i == count - 1:
            st, glide = st + m["end"], m["end_glide"]
        f_a = ch["f0"] * m["pitch"] * 2 ** (st / 12)
        c = cons[r.choice(len(cons), p=cw / cw.sum())]
        syl = syllable(r, breath_ch, slot * duty, f_a, f_a * 2 ** (glide / 12), r.choice(8, p=vw / vw.sum()),
                       "" if c == "none" else c, m["bright"])
        put(out, syl, t, (1.0 - 0.2 * x) * (1.15 if first[i] else 1.0) * r.uniform(0.9, 1.1))
        t += slot
    out = out[:nsamp(d)]
    if ch.get("mega"):
        out = megaphone(out, 1.6 + m["drive"])
    elif m["drive"]:
        ref = 3.0 * np.sqrt((out ** 2).mean()) + 1e-9
        out = np.tanh(out / ref * m["drive"]) * ref / (m["drive"] * 0.7)
    out = np.tanh(out / 0.35) * 0.35                   # the odd rough pulse must not stick out of the phrase
    return out * ch["gain"] * m["gain"]


# ---------------------------------------------------------------- the street organ

# "Herring Polka": our own tune, G major, 2/4, eight bars in 9.0 s, | G | G | D7 | G | C | G | D7 | G |.
# Lengths are in eighth notes (4 to the bar). Level 5 = pipe lead, counter-melody, oom-pah bass, bass drum, snare,
# glockenspiel; 4 = without the glockenspiel; 3 = without the drums; 2 = lead and counter-melody; 1 = the lead
# pipes alone; 0 = one held G. The lead is the same recording at every level.
ORGAN_LOOP, EIGHTH = 9.0, 9.0 / 32
ORGAN_LEAD = [("G4", 1), ("B4", 1), ("D5", 1), ("B4", .5), ("D5", .5),
              ("G5", 1), ("F#5", .5), ("E5", .5), ("D5", 2),
              ("A4", 1), ("C5", 1), ("F#5", 1), ("E5", .5), ("D5", .5),
              ("B4", 1), ("D5", 1), ("B4", 1.5), ("D5", .5),
              ("E5", 1), ("G5", 1), ("E5", 1), ("C5", .5), ("E5", .5),
              ("D5", 1), ("G5", 1), ("D5", 1), ("B4", 1),
              ("C5", .5), ("B4", .5), ("A4", 1), ("F#5", 1), ("A5", 1),
              ("G5", 1), ("D5", 1), ("G4", 1.5), ("D5", .5)]
ORGAN_COUNTER = [("B3", 2), ("D4", 2), ("E4", 2), ("D4", 2), ("F#4", 2), ("A4", 2), ("G4", 2), ("D4", 2),
                 ("G4", 2), ("E4", 2), ("D4", 2), ("B3", 2), ("C4", 2), ("D4", 2), ("B3", 4)]
ORGAN_BASS = {"G": ("G2", "D3", ("B3", "D4", "G4")), "D7": ("D3", "A2", ("C4", "D4", "F#4")),
              "C": ("C3", "G2", ("C4", "E4", "G4"))}
ORGAN_BARS = ["G", "G", "D7", "G", "C", "G", "D7", "G"]
_organ_cache = {}


def note_freq(name):
    semis = {"C": -9, "D": -7, "E": -5, "F": -4, "G": -2, "A": 0, "B": 2}[name[0]]
    semis += name.count("#") - name.count("b")
    return 440.0 * 2 ** ((semis + 12 * (int(name[-1]) - 4)) / 12)


def pipe(r, f, d, harm, chiff=0.3, celeste=0.0, attack=0.02):
    """An organ flue pipe: steady harmonics, a spit of air as it speaks. celeste = a second rank tuned a hair sharp."""
    dd = d + 0.06
    t = tsec(dd)
    out = np.zeros(len(t))
    for rank, cents in enumerate((0.0, celeste) if celeste else (0.0,)):
        fr = f * 2 ** (cents / 1200)
        for k, a in enumerate(harm, 1):
            if a and k * fr < 15000:
                out += a * (0.8 if rank else 1.0) * np.sin(TWO_PI * k * fr * t + r.uniform(0, TWO_PI))
    env = np.clip(np.minimum(t / attack, (dd - t) / 0.06), 0, 1)
    spit = band(noise(r, dd), f * 1.5, f * 7) * ad(dd, 0.004, 0.02)[:len(t)]
    return out * env + spit * chiff


def organ_stems():
    """The six instruments of one 9 s loop, each a stereo array that wraps round on itself."""
    if _organ_cache:
        return _organ_cache
    r = np.random.default_rng(1962)
    n = nsamp(ORGAN_LOOP)

    def wrap(bus, sig, t, gain, p):
        sig = base.pan(sig * gain, p)
        i = int(round(t * SR)) % n
        while len(sig):
            k = min(len(sig), n - i)
            bus[i:i + k] += sig[:k]
            sig, i = sig[k:], 0

    lead_h = [1, 0.7, 0.5, 0.38, 0.28, 0.2, 0.14, 0.1, 0.07, 0.05]      # bright "violin" pipes
    flute_h = [1, 0.15, 0.4, 0.05, 0.15, 0, 0.06]                        # a stopped rank: hollow, mostly odd
    bass_h = [1, 0.5, 0.5, 0.3, 0.25, 0.15, 0.1, 0.08]
    pah_h = [1, 0.3, 0.2, 0.08]
    stems = {k: np.zeros((n, 2)) for k in ("lead", "counter", "bass", "drum", "snare", "glock")}
    t = 0.0
    for name, length in ORGAN_LEAD:
        f = note_freq(name)
        wrap(stems["lead"], pipe(r, f, length * EIGHTH * 0.86, lead_h, 0.35, celeste=7.0), t, 0.2, -0.15)
        if length >= 1 and abs(t / EIGHTH - round(t / EIGHTH)) < 1e-6 and int(round(t / EIGHTH)) % 2 == 0:
            ding = modal(r, 0.7, [(f * 2, 1.0, 0.22), (f * 2 * 2.76, 0.4, 0.1), (f * 2 * 5.4, 0.2, 0.05)], click=0.15)
            wrap(stems["glock"], ding, t, 0.3, 0.3)
        t += length * EIGHTH
    t = 0.0
    for name, length in ORGAN_COUNTER:
        wrap(stems["counter"], pipe(r, note_freq(name), length * EIGHTH * 0.94, flute_h, 0.2, attack=0.035),
             t, 0.17, 0.2)
        t += length * EIGHTH
    for bar, chord in enumerate(ORGAN_BARS):
        root, fifth, pah = ORGAN_BASS[chord]
        for beat, low in enumerate((root, fifth)):
            t = (bar * 4 + beat * 2) * EIGHTH
            wrap(stems["bass"], pipe(r, note_freq(low), EIGHTH * 0.8, bass_h, 0.25, attack=0.012), t, 0.34, 0.0)
            for p_name in pah:
                wrap(stems["bass"], pipe(r, note_freq(p_name), EIGHTH * 0.5, pah_h, 0.15, attack=0.01),
                     t + EIGHTH, 0.11, 0.05)
            m = nsamp(0.3)
            thud = osc(52 + 48 * np.exp(-np.arange(m) / SR / 0.03)) * ad(0.3, 0.002, 0.07)[:m]
            thud += 0.25 * band(noise(r, 0.3), 300, 2500) * ad(0.3, 0.0005, 0.006)[:m]
            wrap(stems["drum"], thud, t, 0.8 if beat == 0 else 0.58, 0.0)
            taps = [(t + EIGHTH, 0.8)]
            if bar in (3, 7) and beat == 1:                               # a little roll into the next phrase
                taps = [(t + EIGHTH * k / 2, 0.45 + 0.12 * k) for k in range(1, 4)]
            for tt, a in taps:
                hit = band(noise(r, 0.14), 1200, 8500) * ad(0.14, 0.0008, 0.035)[:nsamp(0.14)]
                hit += 0.45 * osc(188, 0.14) * ad(0.14, 0.001, 0.03)[:nsamp(0.14)]
                wrap(stems["snare"], hit, tt, 0.42 * a, -0.05)
    _organ_cache.update(stems)
    return stems


ORGAN_LEVELS = {1: ("lead",), 2: ("lead", "counter"), 3: ("lead", "counter", "bass"),
                4: ("lead", "counter", "bass", "drum", "snare"),
                5: ("lead", "counter", "bass", "drum", "snare", "glock")}


def organ(d, level, offset=0.0):
    n = nsamp(d)
    if level <= 0:                               # all that is left of the tune: one pipe, the wind running out
        r = np.random.default_rng(1962)
        t = np.arange(n) / SR
        sag = 2 ** (-12 / 1200 * np.clip((t - 0.6 * d) / (0.4 * d + 1e-9), 0, 1) ** 2)
        out = np.zeros(n)
        for cents, g in ((0.0, 1.0), (7.0, 0.8)):
            f = note_freq("G4") * 2 ** (cents / 1200) * sag
            ph = np.cumsum(f) / SR
            for k, a in enumerate([1, 0.7, 0.5, 0.38, 0.28, 0.2, 0.14, 0.1, 0.07, 0.05], 1):
                out += g * a * np.sin(TWO_PI * k * ph + r.uniform(0, TWO_PI))
        env = np.clip(np.minimum(t / 0.03, (d - t) / min(0.5, 0.3 * d)), 0, 1) * (1 - 0.25 * t / max(d, 1e-9))
        out = out * env + band(noise(r, d), 500, 2800)[:n] * ad(d, 0.004, 0.02)[:n] * 0.35
        return box(base.pan(out * 0.2, -0.15))
    stems = organ_stems()
    loop = sum(stems[k] for k in ORGAN_LEVELS[min(5, int(level))])
    idx = (np.arange(n) + int(round(offset * SR))) % len(loop)
    return box(loop[idx])


def box(x):
    """The organ's wooden case and the open air round it."""
    y = np.stack([band(x[:, ch], 55, 9500) for ch in range(2)], axis=1)
    i = nsamp(0.17)
    if len(y) > i:
        y[i:] += 0.1 * y[:-i, ::-1]
    return y


# ---------------------------------------------------------------- beds

def far_events(r, out, d, gulls=(5.0, 9.0), bells=(7.0, 12.0), tram=True):
    """The loose sounds of a city heard across a square."""
    if gulls:
        for t in sprinkle(r, d, *gulls):
            g = band(base.gull(int(r.integers(3, 6)), r.uniform(0.9, 1.15)), 400, 4500)
            put(out, g, t, r.uniform(0.03, 0.07), r.uniform(-0.8, 0.8))
    if bells:
        for t in sprinkle(r, d, *bells):
            put(out, band(base.bike_bell(r.uniform(2900, 3500)), 800, 6000), t, r.uniform(0.02, 0.04),
                r.uniform(-0.8, 0.8))
    if tram and d >= 8:
        t = r.uniform(0.5, d - 6)
        put(out, band(base.tram_bell(), 400, 5000), t, 0.05, -0.3)
        put(out, tram_pass(r, 5.0), t + 0.6, 0.035)


def amb_square(r, c):
    """Monday noon on the station square: the city, the water, people everywhere but none of them close."""
    d = c["dur"]
    out = stereo_noise(r, d, 40, 420, tilt=-3) * 0.17 + stereo_noise(r, d, 900, 6000, tilt=-2) * 0.012
    out += water(r, d, 0.5) * 0.05
    out += murmur(r, d, 10, 0.6) * 0.35
    out += base.feet(d, lambda x: 3.0, 0.9)[:len(out)] * 0.1
    far_events(r, out, d)
    return out


def amb_station_hall(r, c):
    """Under the station roof: air, far voices and feet, a chime, all of it swimming in the big room."""
    d = c["dur"]
    dry = stereo_noise(r, d, 60, 900, tilt=-3) * 0.05
    dry += murmur(r, d, 12, 0.3) * 0.22
    dry += base.feet(d, lambda x: 2.0, 0.9)[:len(dry)] * 0.12
    for t in sprinkle(r, d, 3.0, 6.0):
        clunk = osc(r.uniform(70, 110), 0.25) * ad(0.25, 0.003, 0.05) + \
            0.4 * band(noise(r, 0.25), 300, 2000) * ad(0.25, 0.001, 0.015)
        put(dry, clunk, t, 0.12, r.uniform(-0.7, 0.7))
    if d >= 6:
        t0 = r.uniform(1.0, d - 3.5)
        for i, f0 in enumerate((659.26, 523.25)):
            note = base.bell(1.6, f0, ((1.0, 1.0, 1.0), (2.0, 0.22, 0.6), (4.0, 0.12, 0.3)), 0.5)
            put(dry, note * np.minimum(1, tsec(1.6) / 0.012), t0 + 0.45 * i, 0.06, 0.1)
    return base.reverb(dry, base.hall_ir(), 0.5)


def amb_night_street(r, c):
    """De Wallen at 02:40: the hum of a sleeping city, canal water, a neon tube, a bar's bass through a wall."""
    d = c["dur"]
    n = nsamp(d)
    t = np.arange(n) / SR
    out = stereo_noise(r, d, 40, 300, tilt=-4) * 0.04 + stereo_noise(r, d, 1500, 7000, tilt=-3) * 0.004
    out += water(r, d, 0.6, 0.9) * 0.4
    buzz = sum(a * np.sin(TWO_PI * 100 * k * t + r.uniform(0, 6)) for k, a in
               ((1, 1.0), (2, 0.5), (3, 0.6), (5, 0.3), (7, 0.25), (9, 0.2), (12, 0.15), (15, 0.12), (21, 0.1)))
    flick = 1 - 0.5 * (wander(r, d, 9.0) > 0.86)
    out += base.pan(buzz * flick, 0.45) * 0.009
    beat = 60.0 / 122
    thump = osc(56 + 20 * np.exp(-tsec(0.3) / 0.02)) * ad(0.3, 0.006, 0.09)[:nsamp(0.3)]
    k = 0
    while k * beat < d:
        put(out, thump, k * beat, 0.05 * (1.0 if k % 4 == 0 else 0.8), -0.6)
        if k % 2:
            put(out, osc(84, 0.2) * ad(0.2, 0.01, 0.06)[:nsamp(0.2)], k * beat + beat / 2, 0.022, -0.6)
        k += 1
    for td in sprinkle(r, d, 2.5, 6.0):
        m = nsamp(0.03)
        put(out, osc(900 + 700 * np.linspace(0, 1, m)) * swell(m, 0.3, 2.0), td, 0.012, r.uniform(-0.3, 0.8))
    return out


def chirp(r, f_a, f_b, d, harm=0.25):
    m = nsamp(d)
    x = np.linspace(0, 1, m)
    f = f_a + (f_b - f_a) * x ** r.uniform(0.6, 1.6)
    return (osc(f) + harm * osc(2 * f)) * np.sin(np.pi * x) ** 0.8


def amb_street_morning(r, c):
    """A small street early: sparrows on the gutter, a blackbird, a pigeon, the town a long way off."""
    d = c["dur"]
    out = stereo_noise(r, d, 50, 450, tilt=-3) * 0.05 + stereo_noise(r, d, 1200, 7000, tilt=-3) * 0.004
    for t in sprinkle(r, d, 0.9, 2.6):                 # sparrows: short bright cheeps in bunches
        p, a = r.uniform(-0.9, 0.9), r.uniform(0.3, 1.0)
        tt = t
        for _ in range(int(r.integers(2, 6))):
            f = r.uniform(3400, 5200)
            put(out, chirp(r, f, f * r.uniform(0.7, 1.25), r.uniform(0.05, 0.09)), tt, 0.028 * a, p)
            tt += r.uniform(0.11, 0.2)
    for t in sprinkle(r, d, 3.5, 6.0, first=r.uniform(0.3, 2.0)):   # a blackbird: slow fluting, a twitter to end
        tt = t
        for _ in range(int(r.integers(3, 6))):
            f, length = r.uniform(1700, 2900), r.uniform(0.14, 0.3)
            put(out, chirp(r, f, f * r.uniform(0.85, 1.2), length, 0.1), tt, 0.03, -0.6)
            tt += length + r.uniform(0.02, 0.08)
        for _ in range(3):
            put(out, chirp(r, r.uniform(4500, 6500), r.uniform(4500, 6500), 0.05), tt, 0.008, -0.6)
            tt += 0.06
    for t in sprinkle(r, d, 6.0, 10.0, first=r.uniform(1.0, 4.0)):  # a wood pigeon on a chimney
        tt = t
        for length, a in ((0.22, 0.7), (0.5, 1.0), (0.3, 0.8), (0.2, 0.6), (0.2, 0.6)):
            m = nsamp(length)
            coo = osc(470 * (1 + 0.06 * np.sin(np.pi * np.linspace(0, 1, m)))) * swell(m, 0.8, 0.8)
            put(out, coo, tt, 0.03 * a, 0.55)
            tt += length + 0.09
    return out


def amb_canal(r, c):
    """The canal ring under a flat sky: wind over open water, waves on the quay and a hull, a boat far off, ducks."""
    d = c["dur"]
    n = nsamp(d)
    out = wind(r, d, 0.2) * 0.5 + stereo_noise(r, d, 40, 350, tilt=-3) * 0.08
    out += water(r, d, 1.3, 1.2, hull=0.35) * 0.22
    rate = np.full(n, 8.5) * (1 + 0.04 * wander(r, d, 0.5, -1, 1))            # a diesel puttering along
    putt = shape(pulse_train(r, rate, 0.04), [(75, 3.0, 1.0), (160, 3.0, 0.5), (420, 2.0, 0.12)], hi=700)
    putt *= (0.3 + 0.7 * wander(r, d, 0.12)) / max(np.abs(putt).max(), 1e-9)
    out += base.pan(putt, np.linspace(*r.uniform(-0.8, 0.8, 2), n)) * 0.05
    for t in sprinkle(r, d, 5.0, 9.0):                                         # a duck with an opinion
        tt, p = t, r.uniform(-0.8, 0.8)
        for k in range(int(r.integers(3, 7))):
            m = nsamp(0.16)
            f = 250 * (1 - 0.25 * np.linspace(0, 1, m)) * r.uniform(0.95, 1.05)
            ph = np.cumsum(f) / SR
            q = shape(2 * (ph % 1.0) - 1, [(1150, 4.0, 1.0), (2500, 5.0, 0.7), (3600, 6.0, 0.3)], lo=500)
            put(out, q * swell(m, 0.3, 1.0), tt, 0.035 * 0.85 ** k, p)
            tt += 0.19 + 0.02 * k
    return out


def amb_dusk(r, c):
    """Friday evening, a quiet day: a thinner city, wind, water, one gull, a tower clock a long way off."""
    d = c["dur"]
    out = stereo_noise(r, d, 40, 350, tilt=-3) * 0.09 + wind(r, d, 0.25) * 0.3
    out += water(r, d, 0.45) * 0.15
    out += base.feet(d, lambda x: 0.7, 0.9)[:len(out)] * 0.08
    far_events(r, out, d, gulls=(8.0, 14.0), bells=None, tram=True)
    partials = ((0.5, 0.6, 1.6), (1.0, 1.0, 1.0), (1.19, 0.7, 0.8), (1.5, 0.35, 0.6), (2.0, 0.6, 0.45),
                (2.67, 0.2, 0.3), (3.0, 0.15, 0.25))
    for t in sprinkle(r, d, 4.6, 4.6, first=r.uniform(1.0, 3.0)):
        toll = band(base.bell(4.5, 233.08, partials, 1.5), 80, 1800)
        put(out, toll, t, 0.035, -0.5)
    return out


def flag_tick(r, strength=1.0):
    """A halyard slapping a hollow metal flagpole: a dull knock of rope and the short ring of the tube."""
    k = r.uniform(0.97, 1.03)
    modes = [(940 * k, 1.0, 0.085), (1730 * k, 0.75 * r.uniform(0.5, 1.2), 0.07),
             (2660 * k, 0.5 * r.uniform(0.4, 1.2), 0.05),
             (3890 * k, 0.28 * r.uniform(0.3, 1.2), 0.035), (5300 * k, 0.12, 0.02)]
    tick = modal(r, 0.45, modes)
    tick += 0.7 * band(noise(r, 0.45), 500, 3200) * ad(0.45, 0.0005, 0.004)[:len(tick)]
    return tick * strength


def amb_quiet(r, c):
    """Saturday. Nobody: soft wind, small water, a flag rope ticking against its pole when the wind moves it."""
    d = c["dur"]
    out = wind(r, d, 0.35) * 0.2 + water(r, d, 0.4, 0.8) * 0.2
    out += stereo_noise(r, d, 30, 140, tilt=-3) * 0.025
    t = r.uniform(0.3, 1.2)
    while t < d:
        a = r.uniform(0.45, 1.0)
        put(out, flag_tick(r, a), t, 0.035, 0.35)
        roll = r.random()
        if roll < 0.3:                               # the rope bounces: a second, lighter tick
            put(out, flag_tick(r, a * r.uniform(0.3, 0.6)), t + r.uniform(0.11, 0.22), 0.035, 0.35)
        t += r.uniform(0.45, 1.5) if roll < 0.8 else r.uniform(2.0, 3.6)
    return out


def crowd(r, c):
    """People around us. gain is the size of the crowd as well as its level."""
    d, size = c["dur"], float(np.clip(c.get("gain", 1.0), 0.1, 2.0))
    voices = int(np.clip(6 + 14 * size, 4, 34))
    out = murmur(r, d, voices, float(np.clip(0.35 + 0.4 * size, 0, 1)), 0.85) * 0.8
    out += base.feet(d, lambda x: 3 + 9 * size, 0.8)[:len(out)] * 0.3
    if size >= 0.8:
        for t in sprinkle(r, d, 1.2, 3.5):
            fa = r.uniform(320, 520)
            put(out, base.whoop(r.uniform(0.3, 0.5), fa, fa * r.uniform(1.5, 1.8)), t, 0.11, r.uniform(-0.7, 0.7))
    return out


def organ_cue(r, c):
    return organ(c["dur"], int(c.get("level", 5)), float(c.get("offset", 0.0)))


# ---------------------------------------------------------------- one-shots

def wheelie_cases(r, c):
    """Hard little wheels over cobbles."""
    d = c.get("dur", 2.5)
    out = np.zeros((nsamp(d), 2))
    for i in range(int(c.get("count", 2))):
        start = 0.0 if i == 0 else r.uniform(0, 0.3 * d)
        a, b = r.uniform(-0.8, 0.8), r.uniform(-0.8, 0.8)
        put(out, base.suitcase(d - start, a, b, r.uniform(22, 33)), start, 0.55)
    return out


def bike_bell(r, c):
    return base.bike_bell(r.uniform(3150, 3450)) * 0.3


def tram_bell(r, c):
    return base.tram_bell() * 0.45


def gull(r, c):
    return base.gull(int(c.get("calls", 4)), r.uniform(0.95, 1.08)) * 0.3


def heron_croak(r, c):
    """A grey heron's one word: a harsh, dry 'kraaank'."""
    d = 0.6
    n = nsamp(d)
    x = np.linspace(0, 1, n)
    grain = pulse_train(r, 88 - 36 * x, 0.2)
    grain = np.convolve(grain, band(noise(r, 0.012), 500, 6000) * ad(0.012, 0.0005, 0.003)[:nsamp(0.012)])[:n]
    y = shape(grain, [(480, 3.0, 0.4), (1000, 2.5, 1.0), (1900, 3.0, 0.8), (3100, 4.0, 0.45)], lo=300, hi=6000)
    env = np.minimum(1, x / 0.04) * (1 - x) ** 0.7 * (1 - 0.5 * np.exp(-((x - 0.3) / 0.06) ** 2))
    return y * env * 1.6


SONG = [(-5, 1), (0, 1), (0, .5), (2, .5), (4, 1), (2, 1), (0, 1.5), (-5, .5),
        (0, 1), (4, 1), (7, 1.5), (5, .5), (4, 1), (2, 1), (0, 2)]   # semitones from A3, beats: our own chant


def singing_lads(r, c):
    """A stag party in full voice: five men on roughly the same tune at roughly the same time."""
    d = c.get("dur", 5.0)
    out = np.zeros((nsamp(d) + nsamp(0.5), 2))
    beat = 0.42
    for lad in range(5):
        tonic = 220.0 * 2 ** (r.normal(0, 0.3) / 12) * (0.5 if lad == 4 else 1.0)
        late, p = r.uniform(0.0, 0.07), -0.7 + 0.35 * lad
        t, k = 0.0, 0
        while t < d:
            semi, beats = SONG[k % len(SONG)]
            length = beats * beat
            f = tonic * 2 ** ((semi + r.normal(0, 0.25)) / 12)
            syl = syllable(r, LAD, length * 0.93, f, f * 2 ** (r.normal(0, 0.2) / 12), int(r.choice([0, 1, 1, 5])),
                           "", 1.2, scoop=r.uniform(1.0, 2.5))
            put(out, syl, t + late + r.uniform(-0.03, 0.04), r.uniform(0.7, 1.0), p)
            t += length
            k += 1
    out = out[:nsamp(d)]
    fade = min(len(out), nsamp(0.25))
    out[-fade:] *= np.linspace(1, 0, fade)[:, None]
    return out * 0.5


def giggle(r, c):
    """Somebody who cannot stop: a run of quick breathy 'hi-hi-hi's, falling."""
    f0 = r.uniform(240, 460)
    ch = dict(CHAR["girl"], fscale=1.05 + 0.2 * (f0 - 240) / 220, breath=0.25, att=0.012, rel=0.03)
    count = int(r.integers(6, 10))
    out = np.zeros(nsamp(count * 0.16 + 0.3))
    t = 0.0
    for i in range(count):
        f = f0 * 2 ** ((2.5 - 1.0 * i + r.normal(0, 0.5)) / 12)
        puff = band(noise(r, 0.05), 900, 5000) * np.hanning(nsamp(0.05))
        put(out, puff, t, 0.12)
        put(out, syllable(r, ch, 0.075, f, f * 0.94, int(r.choice([6, 7, 5])), "", 1.0), t + 0.03, 1.0 - 0.07 * i)
        t += r.uniform(0.12, 0.155)
    return out * 0.9


def window_open(r, c):
    """A sash window pushed up: the catch, wood dragging on wood, the panes shivering, the stop."""
    d = 0.95
    out = np.zeros(nsamp(d))
    put(out, modal(r, 0.06, [(2300, 1.0, 0.008), (3500, 0.6, 0.006)], click=1.0), 0.0, 0.25)
    m = nsamp(0.5)
    x = np.linspace(0, 1, m)
    stick = 0.35 + 0.65 * (np.sin(TWO_PI * np.cumsum(17 + 20 * x) / SR) > -0.2)
    slide = (band(noise(r, 0.5), 250, 2600) + 0.8 * band(noise(r, 0.5), 80, 260)) * stick * swell(m, 0.5, 0.6)
    put(out, slide, 0.1, 0.3)
    for _ in range(6):
        put(out, modal(r, 0.08, [(3100, 1.0, 0.012), (4350, 0.7, 0.01), (5200, 0.5, 0.008)]),
            r.uniform(0.12, 0.6), r.uniform(0.02, 0.05))
    stop = osc(105, 0.2) * ad(0.2, 0.002, 0.035) + 0.6 * band(noise(r, 0.2), 200, 1600) * ad(0.2, 0.001, 0.012)
    put(out, stop, 0.62, 0.45)
    return out


def creak(r, d, f_a, f_b, peaks):
    """A dry hinge or a loaded timber: stick-slip pulses ringing in the wood."""
    n = nsamp(d)
    rate = np.linspace(f_a, f_b, n) * (1 + 0.25 * wander(r, d, 5.0, -1, 1))
    y = shape(pulse_train(r, np.maximum(rate, 4.0), 0.12), peaks, lo=120)
    return y / max(np.abs(y).max(), 1e-9)


def door_open(r, c):
    """A front door: the latch, then the hinge complaining."""
    out = np.zeros(nsamp(0.95))
    for t, a in ((0.0, 0.16), (0.045, 0.1)):
        put(out, modal(r, 0.06, [(1900, 1.0, 0.01), (3100, 0.5, 0.008)], click=1.2), t, a)
    hinge = creak(r, 0.6, 38, 95, [(620, 10.0, 0.6), (1420, 14.0, 1.0), (2350, 14.0, 0.6)])
    put(out, hinge * swell(len(hinge), 0.4, 0.7), 0.12, 0.4)
    put(out, band(noise(r, 0.5), 60, 350) * swell(nsamp(0.5), 0.5, 1.0), 0.1, 0.06)
    return out


def door_slam(r, c):
    """A heavy door shut hard: the boom of the frame, the crack of the latch, the letterbox rattling after."""
    out = np.zeros(nsamp(1.0))
    m = nsamp(0.5)
    boom = osc(62 + 60 * np.exp(-np.arange(m) / SR / 0.025)) * ad(0.5, 0.001, 0.075)[:m]
    put(out, np.tanh(boom * 1.5), 0.0, 0.7)
    put(out, band(noise(r, 0.3), 300, 4500) * ad(0.3, 0.0008, 0.02)[:nsamp(0.3)], 0.0, 0.6)
    put(out, band(noise(r, 0.6), 60, 220) * ad(0.6, 0.01, 0.13)[:nsamp(0.6)], 0.0, 0.35)
    for k in range(5):
        put(out, modal(r, 0.1, [(900, 1.0, 0.012), (1750, 0.7, 0.01), (2900, 0.4, 0.008)], click=0.5),
            0.05 + 0.037 * k + r.uniform(0, 0.008), 0.16 * 0.6 ** k)
    return out


def broom_sweep(r, c):
    """Stiff bristles on stone: 'shhk, shhk'."""
    strokes = int(c.get("strokes", max(1, round(c["dur"] / 0.42)) if "dur" in c else 2))
    out = np.zeros((nsamp(strokes * 0.42 + 0.1), 2))
    for i in range(strokes):
        length = r.uniform(0.28, 0.36)
        m = nsamp(length)
        grain = 0.6 + 0.4 * band(noise(r, length), 40, 180, order=1) * 6
        s = (band(noise(r, length), 1200, 7500) + 0.35 * band(noise(r, length), 400, 1300)) * np.abs(grain)
        s *= swell(m, 0.5, 1.3) * (1.0 if i % 2 == 0 else 0.8)
        put(out, s, i * 0.42, 0.22, np.linspace(-0.25, 0.25, m) * (1 if i % 2 == 0 else -1))
    return out


def bikes_domino(r, c):
    """A row of parked bikes going over one after another, left to right, faster and faster; one wheel spins on."""
    count = 7
    out = np.zeros((nsamp(4.0), 2))
    t, gap = 0.0, 0.3
    for i in range(count):
        p = -0.6 + 1.2 * i / (count - 1)
        clang = modal(r, 0.5, [(r.uniform(280, 430), 1.0, 0.09), (r.uniform(700, 1100), 0.7, 0.07),
                               (r.uniform(1500, 2400), 0.5, 0.05), (r.uniform(3000, 4600), 0.3, 0.03)], click=0.8)
        m = nsamp(0.28)
        rattle = band(noise(r, 0.28), 1500, 7500) * ad(0.28, 0.002, 0.06)[:m] * (wander(r, 0.28, 60.0) > 0.45)
        thud = osc(88, 0.14) * ad(0.14, 0.002, 0.03)[:nsamp(0.14)]
        a = r.uniform(0.7, 1.0)
        put(out, clang, t, 0.3 * a, p)
        put(out, rattle, t + 0.01, 0.25 * a, p)
        put(out, thud, t, 0.4 * a, p)
        if r.random() < 0.4:
            ding = base.bell(0.4, r.uniform(2900, 3500), ((1.0, 1.0, 1.0), (1.51, 0.55, 0.8), (2.44, 0.3, 0.5)), 0.12)
            put(out, ding, t + 0.03, 0.12, p)
        t += gap
        gap = max(0.11, gap * 0.84)
    tick_t, tick_gap = t + 0.05, 0.045
    while tick_gap < 0.3 and tick_t < 3.9:                       # a freewheel ticking round, running down
        put(out, modal(r, 0.03, [(4200, 1.0, 0.004), (6100, 0.6, 0.003)], click=0.6), tick_t,
            0.06 * (0.045 / tick_gap) ** 0.5, 0.6)
        tick_t += tick_gap
        tick_gap *= 1.09
    return out


def keys_jingle(r, c):
    """A big iron ring of keys held up and shaken."""
    keys = [[(r.uniform(2400, 9000), r.uniform(0.4, 1.0), r.uniform(0.015, 0.06)) for _ in range(3)] for _ in range(8)]
    out = np.zeros((nsamp(1.2), 2))
    for shake, t0 in enumerate((0.0, 0.3, 0.56)):
        ring = modal(r, 0.2, [(1120, 1.0, 0.045), (1870, 0.7, 0.035), (2750, 0.5, 0.03)], click=0.6)
        put(out, ring, t0, 0.14 * 0.85 ** shake, 0.0)
        for _ in range(int(r.integers(4, 7))):
            put(out, modal(r, 0.2, keys[r.integers(len(keys))], click=0.3), t0 + abs(r.normal(0.04, 0.05)),
                r.uniform(0.04, 0.1) * 0.85 ** shake, r.uniform(-0.2, 0.2))
    return out


def bridge_creak(r, c):
    """A wooden drawbridge going up: the timbers groaning, the winch, the pawl clanking over the ratchet, the stop."""
    d = c.get("dur", 5.0)
    n = nsamp(d)
    out = np.zeros((n, 2))
    groan = creak(r, d, 16, 30, [(180, 5.0, 1.0), (420, 5.0, 0.8), (760, 6.0, 0.45), (1300, 6.0, 0.15)])
    out += base.pan(groan * (0.35 + 0.65 * wander(r, d, 0.8)), 0.1) * 0.22
    winch = osc(55, d) * 0.6 + osc(110.4, d) * 0.3 + band(noise(r, d), 80, 320) * 0.5
    out += base.pan(winch * swell(n, 0.1, 0.1), -0.2) * 0.06
    t = 0.15
    while t < d - 0.4:
        put(out, modal(r, 0.2, [(610, 1.0, 0.04), (1310, 0.7, 0.03), (2120, 0.4, 0.02)], click=0.7), t,
            r.uniform(0.07, 0.11), -0.15)
        t += 0.36 * r.uniform(0.94, 1.06)
    for t in sprinkle(r, d - 0.8, 1.2, 2.4, first=r.uniform(0.4, 1.2)):
        length = r.uniform(0.3, 0.55)
        sq = creak(r, length, 60, 120, [(880, 9.0, 1.0), (1650, 9.0, 0.7), (2500, 8.0, 0.3)])
        put(out, sq * swell(len(sq), 0.6, 0.6), t, 0.1, 0.25)
    m = nsamp(0.4)
    stop = osc(60 + 40 * np.exp(-np.arange(m) / SR / 0.03)) * ad(0.4, 0.002, 0.08)[:m]
    stop += 0.5 * band(noise(r, 0.4), 200, 1800) * ad(0.4, 0.001, 0.02)[:m]
    put(out, stop, d - 0.35, 0.4, 0.0)
    return out


def megaphone_squeal(r, c):
    """A megaphone switched on too near itself: a pop, hiss, and feedback howling up until a thumb finds the switch."""
    d = 1.15
    n = nsamp(d)
    t = np.arange(n) / SR
    f = 2650 * (1 + 0.05 * t / d) * (1 + 0.004 * np.sin(TWO_PI * 7 * t))
    grow = np.clip(np.exp((t - 0.45) / 0.07), 0, 1) * (t > 0.1) * np.clip((0.98 - t) / 0.03, 0, 1)
    howl = np.tanh((osc(f) + 0.3 * osc(2 * f)) * grow * 2.0) * 0.5
    hiss = band(noise(r, d), 1200, 3600) * 0.03 * np.clip((1.05 - t) / 0.03, 0, 1)
    pop = np.zeros(n)
    put(pop, band(noise(r, 0.04), 300, 2500) * ad(0.04, 0.0005, 0.008)[:nsamp(0.04)], 0.0, 0.6)
    return band(howl + hiss + pop, 500, 4500) * 0.5


def cash_box(r, c):
    """A tin cash box: the catch, the lid swinging up, the lid touching its stop, something small sliding inside."""
    out = np.zeros(nsamp(0.85))
    put(out, modal(r, 0.06, [(2400, 1.0, 0.01), (3700, 0.6, 0.008)], click=1.0), 0.0, 0.3)
    m = nsamp(0.2)
    squeak = osc(1500 + 650 * np.linspace(0, 1, m)) * (0.5 + 0.5 * np.sin(TWO_PI * 60 * np.arange(m) / SR)) * swell(m)
    put(out, squeak, 0.1, 0.04)
    lid = modal(r, 0.5, [(760, 1.0, 0.12), (1280, 0.7, 0.09), (2050, 0.5, 0.06), (3300, 0.3, 0.04)], click=0.8)
    put(out, lid, 0.33, 0.28)
    for t in (0.47, 0.55, 0.6):
        put(out, modal(r, 0.1, [(4300, 1.0, 0.015), (6900, 0.6, 0.01)], click=0.2), t, r.uniform(0.03, 0.06))
    return out


def coin(r, c):
    """One coin on stone: it bounces, spins, and lies still."""
    out = np.zeros(nsamp(1.6))
    k = r.uniform(0.96, 1.04)
    modes = [(2150 * k, 0.3, 0.03), (4300 * k, 1.0, 0.11), (6900 * k, 0.6, 0.08), (9800 * k, 0.3, 0.05)]
    t, gap, a = 0.0, 0.2, 1.0
    while gap > 0.022:
        put(out, modal(r, 0.4, modes, click=0.4), t, 0.2 * a)
        t += gap
        gap *= 0.62
        a *= 0.74
    put(out, osc(170, 0.06) * ad(0.06, 0.002, 0.012)[:nsamp(0.06)], 0.0, 0.1)
    m = nsamp(0.55)
    x = np.linspace(0, 1, m)
    wobble = (0.5 + 0.5 * np.sin(TWO_PI * np.cumsum(12 + 40 * x ** 2) / SR)) ** 2      # round and round, faster
    spin = (osc(4300 * k, 0.55) + 0.6 * osc(6900 * k, 0.55)) * wobble
    put(out, spin * (1 - x) ** 1.5 * np.minimum(1, x / 0.05), t, 0.05)
    return out


def plunger_click(r, c):
    """The handle of a blasting machine pushed home: the rack running through, then the stop."""
    out = np.zeros(nsamp(0.6))
    t, gap = 0.0, 0.034
    for i in range(7):
        put(out, modal(r, 0.03, [(1500, 1.0, 0.005), (2600, 0.6, 0.004)], click=1.0), t, 0.12 + 0.02 * i)
        t += gap
        gap *= 0.86
    m = nsamp(0.3)
    clack = osc(82 + 70 * np.exp(-np.arange(m) / SR / 0.012)) * ad(0.3, 0.001, 0.035)[:m] * 1.2
    clack += modal(r, 0.3, [(520, 1.0, 0.05), (1150, 0.6, 0.03), (2300, 0.3, 0.015)], click=1.2)
    put(out, clack, t + 0.01, 0.5)
    put(out, modal(r, 0.25, [(3200, 1.0, 0.07), (4750, 0.4, 0.04)]), t + 0.03, 0.03)
    return out


def explosion_far(r, c):
    """Half a kilometre off and behind buildings: a thump in the chest, the rumble rolling round the square, and
    then the ears ringing in a silence that was not there before. Returns stereo; the mixer ducks everything else."""
    d = max(6.0, c.get("dur", 9.0))
    n = nsamp(d)
    t = np.arange(n) / SR
    out = np.zeros((n, 2))
    m = nsamp(1.6)
    tm = np.arange(m) / SR
    hit = np.minimum(1, tm / 0.018) * np.exp(-np.maximum(0, tm - 0.018) / 0.3)
    thump = np.tanh(osc(44 + 75 * np.exp(-tm / 0.1)) * hit * 2.5)           # the push of air, and its overtones
    body = unit(band(noise(r, 1.6), 110, 450, tilt=-2)) * hit ** 1.3        # what a small loudspeaker can still say
    thump = band(thump, 28, 300) * 0.7 + body * 0.42
    put(out, thump, 0.0, 0.8, 0.0)
    put(out, band(thump, 28, 200), 0.44, 0.45, -0.6)            # the same thump back off the station, then the quay
    put(out, band(thump, 28, 150), 0.97, 0.25, 0.6)
    roll = np.minimum(1, t / 0.15) * np.exp(-np.maximum(0, t - 0.15) / 1.9)
    for ch in range(2):
        rumble = unit(band(noise(r, d), 35, 320, tilt=-3)) * (0.5 + 0.5 * wander(r, d, 2.5))
        debris = unit(band(noise(r, d), 250, 700)) * np.minimum(1, t / 0.2) * np.exp(-np.maximum(0, t - 0.2) / 0.7)
        out[:, ch] += rumble * roll * 0.13 + debris * 0.02
    ring = np.clip((t - 0.35) / 0.9, 0, 1) * np.exp(-np.maximum(0, t - 1.25) / (0.35 * d))
    ring *= np.clip((d - t) / 0.5, 0, 1)
    out[:, 0] += (osc(4120, d) + 0.4 * osc(6190, d)) * ring * 0.016
    out[:, 1] += (osc(4127, d) + 0.4 * osc(6181, d)) * ring * 0.016
    return out


def dust_settle(r, c):
    """Dust and grit coming down after: a hush that thins out, small stones ticking on paving."""
    d = c.get("dur", 4.0)
    n = nsamp(d)
    t = np.arange(n) / SR
    out = stereo_noise(r, d, 2500, 9500) * (np.exp(-t / (d / 2.5)) * np.minimum(1, t / 0.2) * 0.03)[:, None]
    out += stereo_noise(r, d, 60, 260) * (np.exp(-t / 0.8) * 0.04)[:, None]
    tt = 0.05
    while tt < d - 0.05:
        rate = 2.0 + 45.0 * np.exp(-tt / (d / 3.0))
        tt += r.exponential(1.0 / rate)
        if r.random() < 0.12:
            grit = modal(r, 0.06, [(r.uniform(600, 1300), 1.0, 0.008), (r.uniform(1800, 3000), 0.6, 0.006)], click=0.6)
            put(out, grit, tt, r.uniform(0.03, 0.06), r.uniform(-0.9, 0.9))
        else:
            grit = band(noise(r, 0.006), 2000, 9000) * ad(0.006, 0.0003, 0.0012)[:nsamp(0.006)]
            put(out, grit, tt, r.uniform(0.01, 0.04), r.uniform(-0.9, 0.9))
    return out


def flag_rope(r, c):
    """One tick of the rope against the pole (count = more)."""
    count = int(c.get("count", 1))
    out = np.zeros(nsamp(0.5 + 0.2 * count))
    t = 0.0
    for i in range(count):
        put(out, flag_tick(r, r.uniform(0.7, 1.0) if i == 0 else r.uniform(0.3, 0.7)), t, 0.07)
        t += r.uniform(0.12, 0.22)
    return out


def footsteps(r, c):
    """One walker: heel, then sole."""
    d, rate = c.get("dur", 3.0), float(c.get("rate", 1.8))
    out = np.zeros(nsamp(d))
    t = 0.08
    while t < d - 0.12:
        a = r.uniform(0.75, 1.0)
        put(out, base.footstep(0.9), t, 0.5 * a)
        put(out, base.footstep(0.5), t + min(0.08, 0.14 / rate), 0.2 * a)
        t += r.uniform(0.94, 1.06) / rate
    return out


def paper_rustle(r, c):
    """Paper in a hand: a leaflet, a small photograph taken from an apron pocket."""
    d = c.get("dur", 0.7)
    n = nsamp(d)
    hits = (r.random(n) < 140.0 / SR) * r.uniform(0.2, 1.0, n)
    crackle = np.convolve(hits, np.exp(-np.arange(nsamp(0.012)) / SR / 0.0025))[:n]
    x = np.linspace(0, 1, n)
    env = np.exp(-((x - 0.25) / 0.15) ** 2) + 0.8 * np.exp(-((x - 0.7) / 0.18) ** 2)
    out = band(noise(r, d), 1800, 11000, tilt=2) * crackle * env * 0.25
    out += band(noise(r, d), 300, 900) * env * 0.02
    return out


def oranges_roll(r, c):
    """Three oranges out of a shopping bag: soft thuds, then each one trundling off its own way over the paving."""
    out = np.zeros((nsamp(2.6), 2))
    for i, t0 in enumerate((0.0, 0.13, 0.31)):
        p0 = (-0.2, 0.0, 0.2)[i]
        for bounce, (dt, a) in enumerate(((0.0, 1.0), (0.17, 0.4), (0.27, 0.15))):
            m = nsamp(0.14)
            thud = osc(110 + 80 * np.exp(-np.arange(m) / SR / 0.02)) * ad(0.14, 0.003, 0.03)[:m]
            thud += 0.3 * band(noise(r, 0.14), 200, 900) * ad(0.14, 0.002, 0.012)[:m]
            put(out, thud, t0 + dt, 0.3 * a, p0)
        length = r.uniform(1.4, 2.0)
        m = nsamp(length)
        x = np.linspace(0, 1, m)
        turn = 0.55 + 0.45 * np.sin(TWO_PI * np.cumsum(r.uniform(8, 10) * (1 - 0.6 * x)) / SR)
        trundle = band(noise(r, length), 90, 480) * turn * (1 - x) ** 1.2 * np.minimum(1, x / 0.05)
        put(out, trundle, t0 + 0.3, 0.12, np.linspace(p0, p0 * 4.0 if p0 else r.choice([-0.6, 0.6]), m))
    return out


def whoosh(r, c):
    """Something passing fast through the air: a broom, a body drifting sideways out of a door."""
    d = c.get("dur", 0.6)
    n = nsamp(d)
    x = np.linspace(0, 1, n)
    s = np.sin(np.pi * x)
    y = band(noise(r, d), 200, 700) * s * 0.5 + band(noise(r, d), 700, 2500) * s ** 3
    y += band(noise(r, d), 2500, 8000) * s ** 6                 # the bright part only as it passes
    return base.pan(y * 0.16, np.linspace(-0.5, 0.5, n))


def babble_cue(r, c):
    who, mood = c.get("who", "greet"), c.get("mood")
    if who not in CHAR:
        raise CueError(f"babble: unknown who {who!r} (have {', '.join(CHAR)})")
    if mood not in MOOD:
        print(f"warning: babble: unknown mood {mood!r}, using none", file=sys.stderr)
        mood = None
    return speak(r, who, float(c.get("dur", 2.0)), mood)


BEDS = {"amb_square": amb_square, "amb_station_hall": amb_station_hall, "amb_night_street": amb_night_street,
        "amb_street_morning": amb_street_morning, "amb_canal": amb_canal, "amb_dusk": amb_dusk,
        "amb_quiet": amb_quiet, "crowd": crowd, "organ": organ_cue}
SHOTS = {"wheelie_cases": wheelie_cases, "bike_bell": bike_bell, "tram_bell": tram_bell, "gull": gull,
         "heron_croak": heron_croak, "singing_lads": singing_lads, "giggle": giggle, "window_open": window_open,
         "door_open": door_open, "door_slam": door_slam, "broom_sweep": broom_sweep, "bikes_domino": bikes_domino,
         "keys_jingle": keys_jingle, "bridge_creak": bridge_creak, "megaphone_squeal": megaphone_squeal,
         "cash_box": cash_box, "coin": coin, "plunger_click": plunger_click, "explosion_far": explosion_far,
         "dust_settle": dust_settle, "flag_rope": flag_rope, "footsteps": footsteps, "paper_rustle": paper_rustle,
         "oranges_roll": oranges_roll, "whoosh": whoosh}
VOICES = {"babble": babble_cue}
CUES = {**BEDS, **SHOTS, **VOICES}


# ---------------------------------------------------------------- the mixer

def render_cue(c, duration):
    """One cue as a stereo array, with its gain, pan, distance and fades applied; None if it cannot be made."""
    name = c.get("cue")
    if name not in CUES:
        print(f"warning: unknown cue {name!r} at t={c.get('t', 0)}: skipped", file=sys.stderr)
        return None
    c = dict(c)
    t0 = float(c.get("t", 0.0))
    if name in BEDS and "dur" not in c:
        c["dur"] = max(0.1, duration - t0)
    if "dur" in c:
        c["dur"] = float(c["dur"])
        if c["dur"] <= 0:
            print(f"warning: {name} at t={t0}: dur must be positive: skipped", file=sys.stderr)
            return None
    # the same cue at the same time is always the same take
    key = "|".join(str(c.get(k, "")) for k in ("cue", "t", "dur", "who", "seed"))
    r = np.random.default_rng(zlib.crc32(key.encode()))
    base.rng = r                                    # the borrowed generators draw from the first film's module rng
    try:
        x = CUES[name](r, c)
    except CueError as err:
        print(f"warning: {err}: skipped", file=sys.stderr)
        return None
    gain = float(c.get("gain", 1.0)) * 10 ** (TRIM.get(name, 0.0) / 20)
    x = distant(x, float(np.clip(c.get("far", 0.0), 0, 1)))
    p = c.get("pan", 0.0)
    p = np.linspace(float(p[0]), float(p[1]), len(x)) if isinstance(p, (list, tuple)) else float(p)
    p = np.clip(p, -1, 1)
    if x.ndim == 1:
        x = base.pan(x, p) * np.sqrt(2)             # a centred mono sound keeps its level
    else:
        x = x * np.stack([np.minimum(1, 1 - p), np.minimum(1, 1 + p)], axis=-1)
    for key, default in (("fade_in", 0.03 if name in BEDS else 0.0), ("fade_out", 0.05 if name in BEDS else 0.0)):
        k = min(len(x), int(float(c.get(key, default)) * SR))
        if k > 1 and key == "fade_in":
            x[:k] *= np.linspace(0, 1, k)[:, None]
        elif k > 1:
            x[-k:] *= np.linspace(1, 0, k)[:, None]
    return x * gain


def true_peak_db(x):
    """Peak of the waveform between the samples as well: four times oversampled."""
    n = fast_len(len(x))
    up = np.fft.irfft(np.fft.rfft(x, n, axis=0), 4 * n, axis=0) * 4
    return 20 * np.log10(max(1e-9, np.abs(up).max()))


def loudness(x):
    """Integrated LUFS (the first film's meter); -inf for silence."""
    with np.errstate(all="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore")
        v = float(base.lufs(np.pad(x, ((0, fast_len(len(x)) - len(x)), (0, 0)))))
    return v if np.isfinite(v) else -np.inf


def master_to(mix, target, max_boost, ceiling):
    """To the target loudness under a sample ceiling: gain, limit, measure, again. Returns the mix and the gain."""
    total = 0.0
    for _ in range(6):
        now = loudness(mix)
        if not np.isfinite(now):
            break
        step = min(target - now, max_boost - total)
        over = np.abs(mix).max() * 10 ** (step / 20) > ceiling
        if abs(step) < 0.05 and not over:
            break
        mix = mix * 10 ** (step / 20)
        total += step
        if not over:
            break
        mix = base.limit(mix, ceiling)
    return np.clip(mix, -ceiling, ceiling), total


def master(mix, target, max_boost=MAX_BOOST_DB):
    """To the target loudness with the true peak under TRUE_PEAK_DB, but never more than max_boost dB up from the
    mix as made. The limiter works on samples, so the ceiling comes down until the peaks between them fit too."""
    ceiling_db = SAMPLE_CEILING_DB
    for _ in range(3):
        out, total = master_to(mix, target, max_boost, 10 ** (ceiling_db / 20))
        tp = true_peak_db(out)
        if tp <= TRUE_PEAK_DB - 0.3:
            return out, total
        ceiling_db -= tp - (TRUE_PEAK_DB - 0.6)
    drop = TRUE_PEAK_DB - 0.3 - tp
    return out * 10 ** (drop / 20), total + drop


def build(spec):
    duration = float(spec["duration"])
    n = nsamp(duration)
    mix = np.zeros((n, 2))
    blast = np.zeros((n, 2))
    duck = np.ones(n)
    t = np.arange(n) / SR
    for c in sorted(spec.get("cues", []), key=lambda c: float(c.get("t", 0.0))):
        x = render_cue(c, duration)
        if x is None:
            continue
        t0 = float(c.get("t", 0.0))
        if c["cue"] == "explosion_far":
            place(blast, x, t0)
            depth = float(np.clip(c.get("duck", 0.75), 0, 1))    # the world goes away, and comes back slowly
            u = t - t0 - 0.03
            duck *= 1 - depth * np.clip(u / 0.12, 0, 1) * (0.5 + 0.5 * np.cos(np.pi * np.clip((u - 1.2) / 5.0, 0, 1)))
        else:
            place(mix, x, t0)
    mix = mix * duck[:, None] + blast
    mix = np.stack([band(mix[:, 0], 24), band(mix[:, 1], 24)], axis=1)        # nothing useful below 24 Hz
    for key, default, edge in (("fade_in", 0.02, 0), ("fade_out", 0.05, -1)):
        k = min(n, int(float(spec.get(key, default)) * SR))
        if k > 1:
            e = (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, k)))[:, None]
            if edge == 0:
                mix[:k] *= e
            else:
                mix[-k:] *= e[::-1]
    raw = loudness(mix)
    mix, gain_db = master(mix, float(spec.get("target_lufs", TARGET_LUFS)))
    return mix, raw, gain_db


def report(mix, raw, gain_db, target):
    print(f"{len(mix) / SR:.3f} s, {SR} Hz stereo; mix as made {raw:.1f} LUFS, gain {gain_db:+.1f} dB "
          f"(target {target:.1f}, at most +{MAX_BOOST_DB:.0f}); integrated {loudness(mix):.1f} LUFS, "
          f"sample peak {20 * np.log10(max(1e-9, np.abs(mix).max())):.1f} dBFS, true peak {true_peak_db(mix):.1f} dBTP")
    print("RMS per second (dBFS), left / right:")
    for s in range(int(np.ceil(len(mix) / SR))):
        seg = mix[s * SR:(s + 1) * SR]
        l, rr = (20 * np.log10(max(1e-9, np.sqrt((seg[:, ch] ** 2).mean()))) for ch in (0, 1))
        print(f"  {s:2d}-{s + 1:2d} s  {l:6.1f} {rr:6.1f}  " + "#" * int(max(0, 70 + (l + rr) / 2)))


def ffmpeg_measure(path):
    """Integrated loudness and true peak as ffmpeg's ebur128 hears the file."""
    exe = shutil.which("ffmpeg")
    if not exe:
        print("ffmpeg not found: no second opinion")
        return
    log = subprocess.run([exe, "-nostats", "-hide_banner", "-i", path, "-filter_complex", "ebur128=peak=true",
                          "-f", "null", "-"], capture_output=True, text=True).stderr
    tail = log[log.rfind("Summary:"):] if "Summary:" in log else ""
    found = {}
    for line in tail.splitlines():
        s = line.strip()
        if s.startswith("I:"):
            found["I"] = s.split()[1]
        elif s.startswith("LRA:"):
            found["LRA"] = s.split()[1]
        elif s.startswith("Peak:"):
            found["TP"] = s.split()[1]
    print(f"ffmpeg ebur128: integrated {found.get('I', '?')} LUFS, loudness range {found.get('LRA', '?')} LU, "
          f"true peak {found.get('TP', '?')} dBFS")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = {a for a in sys.argv[1:] if a.startswith("--")}
    if "--list" in flags:
        print("beds:     ", ", ".join(BEDS))
        print("one-shots:", ", ".join(SHOTS))
        print("voices:    babble, who =", ", ".join(CHAR), "; mood =", ", ".join(k for k in MOOD if k))
        return
    if len(args) != 2 or flags - {"--measure"}:
        sys.exit(__doc__)
    with open(args[0]) as fh:
        spec = json.load(fh)
    mix, raw, gain_db = build(spec)
    report(mix, raw, gain_db, float(spec.get("target_lufs", TARGET_LUFS)))
    dither = np.random.default_rng(1889)
    pcm = mix * 32767 + (dither.random(mix.shape) - dither.random(mix.shape))
    pcm = np.round(pcm).clip(-32768, 32767).astype("<i2")
    with wave.open(args[1], "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print("wrote", args[1])
    if "--measure" in flags:
        ffmpeg_measure(args[1])


if __name__ == "__main__":
    main()
