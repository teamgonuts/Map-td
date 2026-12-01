#!/usr/bin/env python3
"""Sound for the level 1 cutscene "Arrival at Centraal": 15.0 s, stereo, 44.1 kHz, synthesised from nothing.

    python tools/audio/centraal_arrival_sfx.py out.wav

No samples and no third-party audio: every layer is noise, sines and pulse trains shaped with FFT filters, and a
synthetic impulse response for the great hall. The timeline follows the picture (tools/blender/cutscene/
centraal_arrival.py):
    0.0- 4.5 s  the shed: hall air, far murmur, the train rolling in (rumble, wheel clacks slowing, brake squeal,
                a last hiss of air)
    4.5- 8.5 s  the doors: three beeps, the leaves sliding, a soft three-note chime (our own, no operator's jingle),
                then feet, suitcase wheels and voices pouring out
    8.5-15.0 s  outside: the room opens up; gulls, a tram bell and the tram passing left to right, bicycle bells,
                the city, the crowd growing, a swell that peaks with a low thump at 13.5 s and a held tail
Mastered to about -14 LUFS with peaks under -1 dBFS (also after AAC encoding); the last 0.3 s fades out.
Needs only numpy. It prints the RMS level of every second, so a silent or clipped stretch shows without listening.
"""
import sys
import wave

import numpy as np

SR, DUR = 44100, 15.0
N = int(SR * DUR)
T_DOORS, T_OUT, T_HIT = 4.5, 8.5, 13.5
TRAIN_T, TRAIN_RUN, TRAIN_V0 = 4.2, 42.0, 20.0  # seconds to stop, metres rolled, speed at the start (as in the film)
rng = np.random.default_rng(1889)


# ---------------------------------------------------------------- building blocks

def secs(d):
    return np.arange(int(round(d * SR))) / SR


def white(d):
    return rng.standard_normal(int(round(d * SR)))


def band(x, lo=None, hi=None, order=2.0, tilt=0.0):
    """Zero-phase band filter in the frequency domain. tilt: dB per octave relative to 1 kHz."""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    f[0] = 1e-3
    g = np.ones_like(f)
    if lo:
        g *= 1 / np.sqrt(1 + (lo / f) ** (2 * order))
    if hi:
        g *= 1 / np.sqrt(1 + (f / hi) ** (2 * order))
    if tilt:
        g *= (f / 1000.0) ** (tilt / 6.02)
    return np.fft.irfft(X * g, len(x))


def peak_filter(x, fc, q):
    """Resonance at fc (a formant, a bell mode)."""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    f[0] = 1e-3
    g = 1 / np.sqrt(1 + (q * (f / fc - fc / f)) ** 2)
    return np.fft.irfft(X * g, len(x))


def convolve(x, ir):
    n = len(x) + len(ir) - 1
    size = 1 << (n - 1).bit_length()
    return np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(ir, size), size)[:n]


def curve(times, values, n=N, t0=0.0):
    """Piecewise-linear envelope over n samples starting at t0."""
    return np.interp(t0 + np.arange(n) / SR, times, values)


def ad(d, attack, decay):
    """Attack / exponential-decay envelope of length d."""
    t = secs(d)
    return np.minimum(1.0, t / max(attack, 1e-4)) * np.exp(-np.maximum(0.0, t - attack) / decay)


def pan(x, p):
    """Constant-power pan, p in -1 (left) .. 1 (right); p may be an array."""
    a = (np.clip(p, -1, 1) + 1) * np.pi / 4
    return np.stack([x * np.cos(a), x * np.sin(a)], axis=1)


def place(bus, sig, t0, gain=1.0):
    i = int(round(t0 * SR))
    if i < 0:
        sig, i = sig[-i:], 0
    n = min(len(sig), len(bus) - i)
    if n > 0:
        bus[i:i + n] += sig[:n] * gain


def tone(freq, d, phase=0.0):
    """Sine whose frequency may be an array (one value per sample)."""
    f = np.broadcast_to(freq, (int(round(d * SR)),))
    return np.sin(2 * np.pi * np.cumsum(f) / SR + phase)


def hall_ir(rt60=3.6, d=4.2, seed=0):
    """Impulse response of a huge iron-and-glass shed: early slaps, then a long tail that darkens as it dies."""
    r = np.random.default_rng(seed)
    t = secs(d)
    ir = np.zeros((len(t), 2))
    for ch in range(2):
        tail = np.zeros(len(t))
        for lo, hi, k in ((60, 250, 1.15), (250, 1000, 1.0), (1000, 3000, 0.7), (3000, 9000, 0.38)):
            tail += band(r.standard_normal(len(t)), lo, hi) * np.exp(-6.91 * t / (rt60 * k))
        tail *= np.minimum(1.0, t / 0.06)       # the tail builds after the first reflections
        for delay, g in ((0.031, 0.5), (0.047, 0.42), (0.083, 0.36), (0.121, 0.3), (0.19, 0.24), (0.27, 0.2)):
            i = int((delay + r.uniform(-0.004, 0.004)) * SR)
            tail[i] += g * 6
        ir[:, ch] = tail
    return ir / np.sqrt((ir ** 2).sum(axis=0).mean())


def reverb(stereo, ir, wet):
    out = np.zeros((len(stereo) + len(ir) - 1, 2))
    for ch in range(2):
        out[:, ch] = convolve(stereo[:, ch], ir[:, ch]) * 0.5 + convolve(stereo[:, 1 - ch], ir[:, ch]) * 0.22
    out *= wet
    out[:len(stereo)] += stereo
    return out[:len(stereo)]


# ---------------------------------------------------------------- voices, feet, wheels

VOWELS = [(730, 1090, 2440), (570, 840, 2410), (440, 1020, 2240), (300, 870, 2240), (660, 1720, 2410),
          (530, 1840, 2480), (390, 1990, 2550), (270, 2290, 3010)]


def voice(d, f0, liveliness):
    """One far-off talker: a buzzing source through drifting vowel formants, in syllables."""
    n = int(round(d * SR))
    t = np.arange(n) / SR
    knots = np.arange(0, d + 0.5, rng.uniform(0.16, 0.3))
    melody = f0 * 2 ** (rng.normal(0, 0.12 + 0.1 * liveliness, len(knots)))
    f = np.interp(t, knots, melody) * (1 + 0.012 * np.sin(2 * np.pi * rng.uniform(4, 6) * t))
    ph = np.cumsum(f) / SR
    src = (2 * (ph % 1.0) - 1) + 0.25 * rng.standard_normal(n)
    out = np.zeros(n)
    a, b = rng.choice(len(VOWELS), 2, replace=False)
    blend = 0.5 + 0.5 * np.sin(2 * np.pi * rng.uniform(1.2, 2.6) * t + rng.uniform(0, 6))
    for v, w in ((a, blend), (b, 1 - blend)):
        for fc, g in zip(VOWELS[v], (1.0, 0.6, 0.25)):
            out += peak_filter(src, fc * rng.uniform(0.95, 1.1), 9.0) * g * w
    syl = np.interp(t, knots, (rng.random(len(knots)) < 0.72).astype(float))
    breath = np.arange(0, d + 2, 1.7)
    gaps = np.interp(t, breath, (rng.random(len(breath)) < 0.75).astype(float))
    return out * band(syl, hi=14.0, order=1) * np.clip(gaps, 0, 1)


def babble(d, voices, liveliness, spread=0.9):
    out = np.zeros((int(round(d * SR)), 2))
    for _ in range(voices):
        f0 = rng.choice([rng.uniform(95, 150), rng.uniform(170, 280), rng.uniform(250, 380)],
                        p=[0.4, 0.4, 0.2] if liveliness < 0.5 else [0.25, 0.45, 0.3])
        v = voice(d, f0, liveliness)
        out += pan(v * rng.uniform(0.5, 1.0), rng.uniform(-spread, spread))
    return out / np.sqrt(voices)


def whoop(d, f_a, f_b):
    """An excited 'woo!': a voiced glide."""
    n = int(round(d * SR))
    f = f_a + (f_b - f_a) * np.sin(np.linspace(0, np.pi, n)) ** 1.5
    ph = np.cumsum(f) / SR
    src = 2 * (ph % 1.0) - 1
    out = peak_filter(src, 420, 5) + 0.7 * peak_filter(src, 1000, 6) + 0.3 * peak_filter(src, 2600, 6)
    return out * np.sin(np.linspace(0, np.pi, n)) ** 0.7


def footstep(hard=1.0):
    d = 0.09
    thud = tone(rng.uniform(95, 170), d) * ad(d, 0.002, 0.018)
    tick = band(white(d), 700, rng.uniform(2200, 4200)) * ad(d, 0.001, 0.008 + 0.006 * rng.random())
    return thud * 0.45 + tick * 0.7 * hard


def feet(d, rate_curve, spread=0.9):
    """rate_curve(t) = steps per second at time t within the layer."""
    out = np.zeros((int(round(d * SR)), 2))
    t = 0.0
    while t < d - 0.1:
        r = max(0.5, rate_curve(t))
        t += rng.exponential(1.0 / r)
        place(out, pan(footstep(), rng.uniform(-spread, spread)), t, rng.uniform(0.35, 1.0))
    return out


def suitcase(d, pan_a, pan_b, rate=27.0):
    """Hard little wheels chattering over the joints of stone paving."""
    n = int(round(d * SR))
    out = np.zeros(n)
    t = 0.0
    while t < d - 0.03:
        t += (1.0 / rate) * rng.uniform(0.6, 1.5)
        click = band(white(0.03), 1200, 5200) * ad(0.03, 0.0005, 0.004) + \
            0.6 * tone(rng.uniform(210, 320), 0.03) * ad(0.03, 0.001, 0.008)
        place(out, click, t, rng.uniform(0.4, 1.0))
    out += band(white(d), 120, 700) * 0.05                       # the hollow shell rumbling
    out *= np.sin(np.linspace(0, np.pi, n)) ** 0.4
    return pan(out, np.linspace(pan_a, pan_b, n))


# ---------------------------------------------------------------- one-shots

def bell(d, f0, partials, decay):
    out = np.zeros(int(round(d * SR)))
    for mult, g, k in partials:
        out += g * tone(f0 * mult, d, rng.uniform(0, 6)) * ad(d, 0.001, decay * k)
    return out


def tram_bell():
    """Ding-ding: a struck gong under the cab floor."""
    modes = ((1.0, 1.0, 1.0), (2.32, 0.6, 0.7), (3.74, 0.42, 0.5), (4.95, 0.3, 0.35), (6.6, 0.18, 0.25))
    ding = bell(0.9, 1180.0, modes, 0.22) + 0.3 * band(white(0.9), 2000, 7000) * ad(0.9, 0.0005, 0.006)
    out = np.zeros(int(1.4 * SR))
    place(out, ding, 0.0)
    place(out, ding, 0.34, 0.9)
    return out


def bike_bell(f0=3350.0):
    """Tring-tring: the hammer of a rotary bell chattering on its dome, twice."""
    modes = ((1.0, 1.0, 1.0), (1.51, 0.55, 0.8), (2.44, 0.3, 0.5))
    out = np.zeros(int(1.1 * SR))
    for start in (0.0, 0.42):
        t = start
        for k in range(9):
            place(out, bell(0.35, f0 * rng.uniform(0.995, 1.005), modes, 0.11), t, 0.5 + 0.5 * rng.random())
            t += 0.034 + 0.004 * rng.random()
    return out


def gull(calls=5, f=1.0):
    """A herring gull's long call: wailing notes that speed up and fall away."""
    out = np.zeros(int(3.2 * SR))
    t, gap = 0.0, 0.42
    for k in range(calls):
        d = 0.36 if k < 2 else 0.2
        n = int(round(d * SR))
        x = np.linspace(0, 1, n)
        pitch = f * (1150 + 950 * np.sin(np.pi * x ** 0.6) ** 2 - 250 * x) * (1 + 0.02 * np.sin(2 * np.pi * 38 * x * d))
        ph = np.cumsum(pitch) / SR
        src = np.sign(np.sin(2 * np.pi * ph)) * 0.5 + np.sin(2 * np.pi * ph)
        note = peak_filter(src, 2700 * f, 3.0) + 0.5 * peak_filter(src, 1500 * f, 4.0)
        note *= np.sin(np.pi * x) ** 0.5
        place(out, note, t, 1.0 - 0.1 * k)
        t += gap
        gap = max(0.2, gap * 0.8)
    return out


# ---------------------------------------------------------------- the three scenes

def scene_hall():
    """Everything heard under the roof (shots 1 and 2), before the room is added."""
    d = T_OUT + 0.2
    n = int(round(d * SR))
    t = np.arange(n) / SR
    dry = np.zeros((n, 2))     # goes through the hall
    close = np.zeros((n, 2))   # close to the camera: mostly direct

    # the air of the place, and people far down the platforms
    air = np.stack([band(white(d), 60, 900, tilt=-3), band(white(d), 60, 900, tilt=-3)], axis=1)
    dry += air * 0.05
    dry += babble(d, 14, 0.2) * curve([0, 4.5, 6.0, d], [0.05, 0.05, 0.03, 0.03], n)[:, None]

    # the train: speed falls in a straight line to nothing at TRAIN_T; it is nearest once its nose passes us
    v = TRAIN_V0 * np.clip(1 - t / TRAIN_T, 0, 1)
    rolled = TRAIN_RUN * (1 - np.clip(1 - t / TRAIN_T, 0, 1) ** 2)
    nose = (TRAIN_RUN - 8.0) - rolled                       # metres ahead of the camera
    near = 1 / (1 + (np.maximum(nose, 0) / 11.0) ** 2)
    speed = v / TRAIN_V0
    rumble = band(white(d), 28, 140, tilt=-2) * 2.2 + band(white(d), 140, 900) * 0.5
    roll = rumble * near * (0.12 + 0.88 * speed) * (speed > 0)
    whine = sum(g * tone(np.maximum(30, base * (0.25 + 0.75 * speed)), d) for base, g in
                ((410, 0.5), (822, 0.3), (1236, 0.14))) * near * speed ** 0.5
    side = np.interp(nose, [-8, 0, 30], [-0.55, -0.45, -0.2])  # it comes in on our left
    close += pan(roll * 0.3 + whine * 0.03, side)
    dry += pan(roll * 0.24, side * 0.6)
    joint = 1.5
    while joint < TRAIN_RUN - 0.3:   # wheel clacks at the rail joints, pairs getting further apart as it slows
        tj = TRAIN_T * (1 - np.sqrt(1 - joint / TRAIN_RUN))
        vj = TRAIN_V0 * (1 - tj / TRAIN_T)
        for lag in (0.0, 2.5 / max(vj, 1.0)):
            clack = (tone(92, 0.12) * ad(0.12, 0.002, 0.03) * 1.2
                     + band(white(0.12), 500, 3200) * ad(0.12, 0.001, 0.012))
            g = float(np.interp(tj + lag, t, near)) * (0.5 + 0.5 * vj / TRAIN_V0)
            place(close, pan(clack, float(np.interp(tj, t, side))), tj + lag, 0.55 * g)
            place(dry, pan(clack, 0.0), tj + lag, 0.3 * g)
        joint += 3.4
    # brake squeal: climbs as the blocks bite, sags as the wheels stop
    sq_t = np.clip((t - 1.7) / (TRAIN_T - 1.7), 0, 1)
    sq_f = 2050 + 1150 * np.sin(np.pi * sq_t ** 0.8) ** 1.3 - 300 * sq_t
    wobble = 1 + 0.004 * np.sin(2 * np.pi * 23 * t) + 0.002 * band(white(d), 2, 30, order=1)
    squeal = (tone(sq_f * wobble, d) + 0.45 * tone(sq_f * wobble * 1.503, d) + 0.2 * tone(sq_f * wobble * 2.21, d))
    squeal *= np.sin(np.pi * sq_t) ** 1.6 * (0.7 + 0.3 * band(white(d), 3, 40, order=1))
    close += pan(squeal * 0.045, -0.5)
    dry += pan(squeal * 0.06, -0.3)
    # the last hiss of air as it settles
    hiss = band(white(1.3), 1800, 9000) * ad(1.3, 0.03, 0.34)
    place(close, pan(hiss, -0.45), TRAIN_T + 0.05, 0.16)
    place(dry, pan(hiss, -0.2), TRAIN_T + 0.05, 0.1)

    # the doors: three beeps, the leaves unplug and slide, a clunk
    beep = (tone(1980, 0.085) + 0.3 * tone(3960, 0.085)) * ad(0.085, 0.004, 0.2) * np.minimum(1, secs(0.085)[::-1] / 0.01)
    for i in range(3):
        place(close, pan(beep, -0.2), T_DOORS + 0.07 + 0.15 * i, 0.09)
        place(dry, pan(beep, -0.1), T_DOORS + 0.07 + 0.15 * i, 0.06)
    puff = band(white(0.3), 2500, 9000) * ad(0.3, 0.01, 0.07)
    place(close, pan(puff, -0.2), T_DOORS + 0.36, 0.14)
    sl = 0.62
    slide = white(sl)
    slide = band(slide, 300, 1800) * np.sin(np.linspace(0, np.pi, len(slide))) ** 0.6
    slide *= 1 + 0.5 * np.sin(2 * np.pi * 31 * secs(sl))
    place(close, pan(slide, -0.2), T_DOORS + 0.5, 0.12)
    clunk = tone(74, 0.25) * ad(0.25, 0.003, 0.05) + 0.4 * band(white(0.25), 300, 2000) * ad(0.25, 0.001, 0.015)
    place(close, pan(clunk, -0.2), T_DOORS + 1.1, 0.22)
    place(dry, pan(clunk, 0.0), T_DOORS + 1.1, 0.1)

    # a soft three-note public-address chime of our own: up a fifth, back down a minor third
    for i, f0 in enumerate((587.33, 880.0, 739.99)):
        note = bell(1.6, f0, ((1.0, 1.0, 1.0), (2.0, 0.22, 0.6), (4.0, 0.12, 0.3), (5.4, 0.05, 0.2)), 0.5)
        note *= np.minimum(1, secs(1.6) / 0.012)
        place(dry, pan(note, 0.15 - 0.15 * i), T_DOORS + 1.25 + 0.3 * i, 0.075)

    # and out they come: feet, wheels, voices
    t_c = T_DOORS + 0.9
    dc = d - t_c
    crowd = feet(dc, lambda x: 3 + 10.0 * x) * 0.26
    crowd += babble(dc, 22, 0.9, 0.8) * curve([0, 0.6, dc], [0.0, 0.14, 0.5], int(round(dc * SR)))[:, None]
    for start, length, a, b in ((0.45, 2.3, -0.5, 0.7), (1.6, 1.6, -0.2, -0.9), (2.4, 1.1, 0.1, 0.8)):
        place(crowd, suitcase(length, a, b), start, 0.2)
    for start, fa, fb, p in ((1.0, 420, 700, 0.3), (1.9, 350, 620, -0.4), (2.5, 520, 880, 0.6), (2.95, 300, 520, -0.1)):
        place(crowd, pan(whoop(rng.uniform(0.3, 0.5), fa, fb), p), start, 0.12)
    place(close, crowd, t_c, 1.0)
    place(dry, crowd, t_c, 0.55)

    room = reverb(dry, hall_ir(), 0.5)
    mix = close * 0.9 + reverb(close, hall_ir(2.6, 3.2, seed=1), 0.16) + room
    gate = curve([0, T_OUT - 0.03, T_OUT + 0.05, d], [1, 1, 0, 0], n)   # the cut to the square shuts the room off
    return mix * gate[:, None]


def scene_square():
    """Outside the front (shot 3): no room, a wide open city."""
    d = DUR - T_OUT
    n = int(round(d * SR))
    t = np.arange(n) / SR
    out = np.zeros((n, 2))
    # city bed: far traffic, wind in the open, water against the quay
    out += np.stack([band(white(d), 40, 420, tilt=-3), band(white(d), 40, 420, tilt=-3)], axis=1) * 0.17
    out += np.stack([band(white(d), 900, 6000, tilt=-2), band(white(d), 900, 6000, tilt=-2)], axis=1) * 0.012
    lap = band(white(d), 300, 1500) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.45 * t + 1.0)) ** 3
    out += pan(lap, 0.6 * np.sin(2 * np.pi * 0.11 * t)) * 0.02

    # the crowd: on top of us at the cut, then ever more of them
    grow = curve([0, 0.5, 5.0, 6.5], [0.62, 0.5, 1.0, 0.6], n)
    out += feet(d, lambda x: 14 + 5.0 * x, 0.7) * (0.42 * grow)[:, None]
    out += babble(d, 34, 1.0, 0.7) * (1.15 * grow)[:, None]
    for start, length, a, b in ((0.1, 2.0, -0.6, 0.2), (1.4, 2.2, 0.5, -0.2), (3.0, 2.0, -0.3, 0.4), (3.6, 1.5, 0.2, 0.7)):
        place(out, suitcase(length, a, b), start, 0.26 * float(np.interp(start + 1, t, grow)))
    for start, fa, fb, p in ((0.5, 400, 720, -0.3), (1.3, 520, 900, 0.4), (2.6, 360, 640, 0.1), (3.5, 480, 800, -0.5),
                             (4.2, 420, 760, 0.3)):
        place(out, pan(whoop(rng.uniform(0.3, 0.55), fa, fb), p), start, 0.18)

    # gulls: one crosses right to left with the bird in the picture, one answers from far off
    g1 = gull(5)
    place(out, pan(g1, np.linspace(0.7, -0.6, len(g1))), 0.55, 0.22)
    g2 = band(gull(4, 1.12), 400, 5000)
    place(out, pan(g2, -0.75), 3.3, 0.08)
    place(out, pan(band(gull(3, 0.93), 400, 4000), 0.5), 5.2, 0.03)

    # the tram: bell, then its hum sliding left to right and winding down as it draws up at the stop (4.6 s in)
    place(out, pan(tram_bell(), -0.15), 1.05, 0.2)
    v = np.clip(1 - t / 4.6, 0, 1)
    hum = sum(g * tone(np.maximum(20, base * (0.35 + 0.65 * v)), d) for base, g in ((98, 0.6), (196, 0.35), (588, 0.1)))
    hum += band(white(d), 60, 500) * 1.2 * v
    out += pan(hum * np.minimum(1, t / 0.3) * v ** 0.4, np.interp(t, [0, 4.6], [-0.35, 0.8])) * 0.085
    brake = band(white(0.9), 1500, 6000) * ad(0.9, 0.05, 0.25)
    place(out, pan(brake, 0.8), 4.55, 0.035)

    # bicycle bells
    place(out, pan(bike_bell(3350), -0.55), 2.1, 0.11)
    place(out, pan(bike_bell(2980), 0.6), 3.85, 0.09)

    # open air: a faint slap back off the long brick front, nothing more
    echo = np.zeros_like(out)
    crossed = np.stack([band(out[:, 1], 200, 3500), band(out[:, 0], 200, 3500)], axis=1)
    for delay, g in ((0.21, 0.16), (0.37, 0.1)):
        i = int(delay * SR)
        echo[i:] += crossed[:n - i] * g
    out += echo

    # the stand-off: a swell that peaks where the title lands, a low thump, a held tail
    hit = T_HIT - T_OUT
    rise = np.clip((t - (hit - 3.2)) / 3.2, 0, 1)
    held = np.where(t < hit, rise ** 2.2, np.exp(-(t - hit) / 1.4) * 0.55)
    drone = np.zeros(n)
    for f0, g in ((73.42, 1.0), (110.0, 0.7), (146.83, 0.5), (155.56, 0.28), (220.0, 0.3)):   # D, A, D and a rub
        for det in (-0.6, 0.0, 0.7):
            ph = np.cumsum(np.full(n, f0 * 2 ** (det / 120))) / SR
            drone += g * (2 * (ph % 1.0) - 1) / 3
    opened = band(drone, 40, 420) * (1 - rise) + band(drone, 40, 2600) * rise
    out += np.stack([opened, np.roll(opened, 331)], axis=1) * (held * 0.26)[:, None]
    air = band(white(d), 500, 9000, tilt=2) * rise ** 3 * (t < hit)
    out += np.stack([air, band(white(d), 500, 9000, tilt=2) * rise ** 3 * (t < hit)], axis=1) * 0.07
    th = 1.3
    sweep = 44 + 70 * np.exp(-secs(th) / 0.045)
    thump = tone(sweep, th) * ad(th, 0.002, 0.33) + 0.5 * band(white(th), 60, 1200) * ad(th, 0.001, 0.02)
    thump = np.tanh(thump * 1.6) * 0.8
    place(out, pan(thump, 0.0), hit, 0.8)
    return out


# ---------------------------------------------------------------- master

def k_weight(x):
    """ITU-R BS.1770 pre-filter, applied in the frequency domain."""
    f = np.fft.rfftfreq(len(x), 1 / SR)
    z = np.exp(-2j * np.pi * f / 48000.0)   # the standard's coefficients are given for 48 kHz
    h = (1.53512485958697 - 2.69169618940638 * z + 1.19839281085285 * z ** 2) / \
        (1 - 1.69065929318241 * z + 0.73248077421585 * z ** 2)
    h *= (1 - 2 * z + z ** 2) / (1 - 1.99004745483398 * z + 0.99007225036621 * z ** 2)
    return np.fft.irfft(np.fft.rfft(x) * h, len(x))


def lufs(stereo):
    """Integrated loudness with the standard's two gates."""
    w = np.stack([k_weight(stereo[:, 0]), k_weight(stereo[:, 1])], axis=1)
    size, hop = int(0.4 * SR), int(0.1 * SR)
    power = np.array([(w[i:i + size] ** 2).mean(axis=0).sum() for i in range(0, len(w) - size + 1, hop)])
    loud = -0.691 + 10 * np.log10(np.maximum(power, 1e-12))
    keep = power[loud > -70]
    rel = -0.691 + 10 * np.log10(keep.mean()) - 10
    return -0.691 + 10 * np.log10(power[(loud > -70) & (loud > rel)].mean())


def limit(x, ceiling):
    """Look-ahead peak limiter: a smoothed gain curve that never lets a sample over the ceiling."""
    peak = np.abs(x).max(axis=1)
    need = np.minimum(1.0, ceiling / np.maximum(peak, 1e-9))
    win = int(0.004 * SR)
    pad = np.pad(need, (win, win), mode="edge")
    low = np.min(np.lib.stride_tricks.sliding_window_view(pad, 2 * win + 1), axis=1)
    kernel = np.hanning(2 * win + 1)
    gain = np.convolve(np.pad(low, (win, win), mode="edge"), kernel / kernel.sum(), mode="valid")
    return x * np.minimum(gain, need)[:, None]


def master(mix, target=-14.0, ceiling_db=-2.6):  # headroom for the AAC encoder's overshoot
    ceiling = 10 ** (ceiling_db / 20)
    for _ in range(6):
        mix = mix * 10 ** ((target - lufs(mix)) / 20)
        if np.abs(mix).max() <= ceiling:
            break
        mix = limit(mix, ceiling)
    mix = np.clip(mix, -ceiling, ceiling)
    return mix


def build():
    mix = np.zeros((N, 2))
    hall = scene_hall()
    mix[:min(N, len(hall))] += hall[:N]
    square = scene_square()
    start = int(T_OUT * SR)
    square[:int(0.015 * SR)] *= np.linspace(0, 1, int(0.015 * SR))[:, None]
    mix[start:start + len(square)] += square[:N - start]
    mix[:int(0.03 * SR)] *= np.linspace(0, 1, int(0.03 * SR))[:, None]
    mix = np.stack([band(mix[:, 0], 28), band(mix[:, 1], 28)], axis=1)   # nothing useful below 28 Hz
    fade = int(0.3 * SR)
    mix[-fade:] *= (np.cos(np.linspace(0, np.pi, fade)) * 0.5 + 0.5)[:, None]
    mix = master(mix)
    mix[-fade:] *= np.minimum(1.0, np.linspace(1.6, 0, fade))[:, None]   # the limiter must not undo the fade
    return mix


def report(mix):
    print(f"{len(mix) / SR:.3f} s, {SR} Hz stereo, integrated {lufs(mix):.1f} LUFS, "
          f"peak {20 * np.log10(np.abs(mix).max()):.1f} dBFS")
    print("RMS per second (dBFS), left / right:")
    for s in range(int(np.ceil(DUR))):
        seg = mix[s * SR:(s + 1) * SR]
        l, r = (20 * np.log10(max(1e-9, np.sqrt((seg[:, ch] ** 2).mean()))) for ch in (0, 1))
        print(f"  {s:2d}-{s + 1:2d} s  {l:6.1f} {r:6.1f}  " + "#" * int(max(0, 60 + (l + r) / 2)))


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    mix = build()
    report(mix)
    pcm = np.round(mix * 32767 + (rng.random(mix.shape) - rng.random(mix.shape))).clip(-32768, 32767).astype("<i2")
    with wave.open(sys.argv[1], "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print("wrote", sys.argv[1])


if __name__ == "__main__":
    main()
