"""Sound recipes. Each one is designed from first principles (oscillators, shaped noise, envelopes):
no recording, sample or analysis of any existing sound is used anywhere in this package.

A recipe takes (seed, sr) and returns a stereo float array (n, 2) plus its sync anchor in seconds:
the instant that should land on the visual event (an onset, the peak of a sweep, or the end of a riser).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Tuple

import numpy as np

from .synth import (SR, adsr, chirp, exp_decay, fade, highpass, lowpass, modes, normalize, rng, room, shaped_noise,
                    soft_clip, stereo, sweep_filter_noise, t_axis)

Stereo = np.ndarray


@dataclass(frozen=True)
class Recipe:
    id: str
    title: str
    category: str
    anchor: str                 # 'onset' | 'peak' | 'end'
    tags: Tuple[str, ...]
    use: str
    level_db: float             # suggested gain under a −16 LUFS voice (starting point, not a rule)
    fn: Callable[[int, int], Tuple[Stereo, float]] = field(repr=False, compare=False)
    seed: int = 1


RECIPES: Dict[str, Recipe] = {}


def recipe(id, title, category, anchor, tags, use, level_db, seed=1):
    def deco(fn):
        RECIPES[id] = Recipe(id, title, category, anchor, tuple(tags), use, level_db, fn, seed)
        return fn
    return deco


def _moving_pan(x: np.ndarray, start: float, end: float) -> Stereo:
    """Mono → stereo with the pan travelling from `start` to `end` (−1..1), constant power."""
    p = np.linspace(start, end, len(x)); th = (p + 1) * np.pi / 4
    return np.stack([x * np.cos(th), x * np.sin(th)], 1) * np.sqrt(2)


def _bump(n: int, peak_at: float, rise_pow: float = 2.0, fall_pow: float = 2.5) -> np.ndarray:
    """0 → 1 → 0 envelope peaking at fraction `peak_at` of the length."""
    k = max(1, int(n * peak_at)); a = np.linspace(0, 1, k) ** rise_pow; b = np.linspace(1, 0, n - k) ** fall_pow
    return np.r_[a, b]


# ── whooshes ────────────────────────────────────────────────────────────────────────────────────────

@recipe('whoosh.soft', 'Soft low whoosh', 'whoosh', 'peak', ['whoosh', 'transition', 'swipe', 'soft', 'dark'],
        'Cuts, slides and camera moves; the loudest instant lands on the cut.', -14, seed=11)
def whoosh_soft(seed, sr):
    n = int(0.9 * sr); g = rng(seed); peak = 0.48
    fc = 350 * (1400 / 350) ** _bump(n, peak, 1.2, 1.4)
    x = sweep_filter_noise(n, sr, g, fc, q=1.6) * _bump(n, peak, 2.2, 2.8)
    y = _moving_pan(lowpass(x, sr, 3000), -0.5, 0.5)
    return normalize(fade(y, sr, 0.01, 0.05)), peak * 0.9


@recipe('whoosh.air', 'Airy bright whoosh', 'whoosh', 'peak', ['whoosh', 'air', 'bright', 'transition', 'reveal'],
        'Lighter transitions, text or sticker reveals.', -16, seed=12)
def whoosh_air(seed, sr):
    n = int(0.7 * sr); g = rng(seed); peak = 0.55
    fc = 1500 * (6500 / 1500) ** _bump(n, peak, 1.0, 1.6)
    x = sweep_filter_noise(n, sr, g, fc, q=1.2) * _bump(n, peak, 2.5, 3.0)
    y = _moving_pan(x, 0.4, -0.4)
    return normalize(fade(y, sr, 0.005, 0.04)), peak * 0.7


@recipe('whoosh.swipe', 'Fast swipe', 'whoosh', 'peak', ['whoosh', 'swipe', 'fast', 'ui', 'slide'],
        'Quick UI slides, card flicks, short wipes.', -15, seed=13)
def whoosh_swipe(seed, sr):
    n = int(0.32 * sr); g = rng(seed); peak = 0.6
    fc = 900 * (4200 / 900) ** np.linspace(0, 1, n) ** 0.7
    x = sweep_filter_noise(n, sr, g, fc, q=1.4, block=512) * _bump(n, peak, 1.8, 2.2)
    y = _moving_pan(x, -0.3, 0.3)
    return normalize(fade(y, sr, 0.003, 0.02)), peak * 0.32


# ── risers and swells (anchor = end) ────────────────────────────────────────────────────────────────

@recipe('riser.noise', 'Noise riser', 'riser', 'end', ['riser', 'build', 'tension', 'transition'],
        'Build-up into a reveal; place the end on the reveal frame.', -14, seed=21)
def riser_noise(seed, sr):
    dur = 2.0; n = int(dur * sr); g = rng(seed); t = t_axis(dur, sr)
    fc = 300 * (9000 / 300) ** (t / dur) ** 1.6
    env = (t / dur) ** 2.4
    air = sweep_filter_noise(n, sr, g, fc, q=1.3) * env
    tone = chirp(110 * 4 ** (t / dur) ** 1.4, sr) * env ** 1.5 * 0.25
    y = stereo(air + tone, width=0.5, gen=g)
    return normalize(fade(y, sr, 0.05, 0.004)), dur


@recipe('riser.tonal', 'Tonal riser', 'riser', 'end', ['riser', 'synth', 'build', 'pitch'],
        'Musical build-up into a hit or a title.', -15, seed=22)
def riser_tonal(seed, sr):
    dur = 1.6; t = t_axis(dur, sr); g = rng(seed)
    f0 = 220 * 4 ** (t / dur) ** 1.3
    y = np.zeros_like(t)
    for k, det in zip(range(1, 7), (0, 0.3, -0.2, 0.15, -0.35, 0.25)):
        y += chirp(f0 * k * (1 + det / 100), sr, g.uniform(0, 6.28)) / k ** 1.1
    y *= (t / dur) ** 1.8
    return normalize(fade(stereo(y, width=0.35, gen=g), sr, 0.05, 0.004)), dur


@recipe('swell.reverse', 'Reverse swell', 'riser', 'end', ['swell', 'reverse', 'suck', 'transition'],
        'Short reversed bloom that pulls into a cut.', -14, seed=23)
def swell_reverse(seed, sr):
    dur = 1.1; n = int(dur * sr); g = rng(seed); t = t_axis(dur, sr)
    ring = sum(np.sin(2 * np.pi * f * t + g.uniform(0, 6.28)) * np.exp(-t / tau) * a
               for f, tau, a in ((392, 0.5, 1.0), (587, 0.35, 0.6), (784, 0.25, 0.4), (1175, 0.18, 0.25)))
    noise = shaped_noise(n, sr, g, 200, 6000, -3) * np.exp(-t / 0.3) * 0.5
    y = (ring + noise)[::-1]
    return normalize(fade(stereo(y, width=0.6, gen=g), sr, 0.02, 0.006)), dur


# ── impacts ─────────────────────────────────────────────────────────────────────────────────────────

@recipe('impact.sub', 'Sub impact', 'impact', 'onset', ['impact', 'hit', 'sub', 'punch', 'reveal'],
        'A heavy hit on a reveal, a title slam or a punch-in.', -10, seed=31)
def impact_sub(seed, sr):
    # a big body hit in a large space: a noise-driven low body (no pitch sweep, which is what makes a kick drum),
    # a short mid crunch, a low tail that settles slowly, then a computed hall
    dur = 2.4; n = int(dur * sr); t = t_axis(dur, sr); g = rng(seed)
    excite = shaped_noise(n, sr, g, 25, 260, -2) * np.exp(-t / 0.22)
    sub = np.sin(2 * np.pi * 41 * t + 0.4) * np.exp(-t / 0.5) * adsr(n, sr, 0.006)
    crunch = soft_clip(shaped_noise(n, sr, g, 300, 3500, -3) * np.exp(-t / 0.035) * 2.5, 2.0) * 0.45
    snap = shaped_noise(n, sr, g, 2000, 12000) * np.exp(-t / 0.002) * 0.35
    y = soft_clip(1.1 * excite + 0.7 * sub + crunch + snap, 1.4)
    y = room(stereo(y, width=0.25, gen=g), sr, g, rt60=1.8, mix=0.45, damp_hz=3500, predelay_ms=14)
    return normalize(fade(y, sr, 0.0005, 0.5)), 0.0005


@recipe('impact.boom', 'Distant boom', 'impact', 'onset', ['boom', 'impact', 'rumble', 'cinematic', 'low'],
        'A wide, distant low boom for big moments.', -10, seed=32)
def impact_boom(seed, sr):
    dur = 3.0; n = int(dur * sr); g = rng(seed); t = t_axis(dur, sr); hit = 0.12
    after = np.clip(t - hit, 0, None)
    env = np.where(t < hit, (t / hit) ** 3 * 0.25, np.exp(-after / 0.7))
    rumble = lowpass(shaped_noise(n, sr, g, 20, 900, -4), sr, 300) * env
    sub = np.sin(2 * np.pi * 44 * after) * np.exp(-after / 0.9) * (t >= hit)
    y = soft_clip(0.8 * rumble / (np.abs(rumble).max() + 1e-12) + 0.8 * sub, 1.3)
    return normalize(fade(stereo(y, width=0.55, gen=g), sr, 0.01, 0.4)), hit


@recipe('drop.sub', 'Sub drop', 'impact', 'onset', ['808', 'sub', 'drop', 'bass', 'slide'],
        'Bass drop under a beat change or a punchline.', -10, seed=33)
def drop_sub(seed, sr):
    dur = 1.3; n = int(dur * sr); t = t_axis(dur, sr); g = rng(seed)
    f = 45 + 65 * np.exp(-t / 0.22)
    body = chirp(f, sr) * adsr(n, sr, 0.003, 0.0, 1.0, 1.0, 2.2)
    click = np.sin(2 * np.pi * 1800 * t) * exp_decay(n, sr, 0.002) * 0.3
    y = soft_clip(body + click, 1.8)
    return normalize(fade(np.stack([y, y], 1), sr, 0.0, 0.15)), 0.0


@recipe('heartbeat', 'Heartbeat', 'impact', 'onset', ['heartbeat', 'tension', 'pulse', 'low'],
        'Tension under a decision; loop it or place it once per beat.', -12, seed=34)
def heartbeat(seed, sr):
    dur = 0.9; n = int(dur * sr); t = t_axis(dur, sr); g = rng(seed)
    def thump(t0, a):
        tt = np.clip(t - t0, 0, None); on = t >= t0
        return on * a * (np.sin(2 * np.pi * (52 + 30 * np.exp(-tt / 0.03)) * tt) * np.exp(-tt / 0.07))
    y = thump(0.0, 1.0) + thump(0.24, 0.7)
    y = lowpass(y + shaped_noise(n, sr, g, 30, 200) * 0.03 * np.exp(-t / 0.2), sr, 220)
    return normalize(fade(np.stack([y, y], 1), sr, 0.001, 0.1)), 0.0


# ── pops, blips, clicks ─────────────────────────────────────────────────────────────────────────────

@recipe('pop.short', 'Short pop', 'pop', 'onset', ['pop', 'sticker', 'appear', 'bubble'],
        'A sticker, emoji or icon appearing.', -10, seed=41)
def pop_short(seed, sr):
    # a small air cavity snapping open (bubble or cork): a broadband snap, then a Helmholtz-like resonance whose
    # pitch rises as the cavity collapses, high-passed so it never reads as a drum
    dur = 0.14; n = int(dur * sr); t = t_axis(dur, sr); g = rng(seed)
    f = 950 * (1 + 0.6 * (1 - np.exp(-t / 0.012)))
    body = chirp(f, sr, g.uniform(0, 6.28)) * np.exp(-t / 0.009)
    body += 0.35 * chirp(f * 2.3, sr, g.uniform(0, 6.28)) * np.exp(-t / 0.004)
    snap = shaped_noise(n, sr, g, 1500, 12000) * np.exp(-t / 0.0006) * 0.8
    y = highpass(body + snap, sr, 450)
    y = room(stereo(y, width=0.1, gen=g), sr, g, rt60=0.18, mix=0.12, damp_hz=7000, predelay_ms=3)
    return normalize(fade(y, sr, 0.0003, 0.03)), 0.0003


@recipe('blip.tone', 'Tonal blip', 'pop', 'onset', ['blip', 'tone', 'ui', 'notification', 'counter'],
        'Counters, small UI confirmations, list items appearing.', -13, seed=42)
def blip_tone(seed, sr):
    dur = 0.1; n = int(dur * sr); t = t_axis(dur, sr)
    y = (np.sin(2 * np.pi * 1320 * t) + 0.18 * np.sin(2 * np.pi * 2640 * t)) * adsr(n, sr, 0.002, 0.0, 1.0, 0.08, 2.0)
    return normalize(np.stack([y, y], 1)), 0.0


@recipe('bloop.up', 'Rising bloop', 'pop', 'onset', ['bloop', 'glide', 'up', 'playful', 'appear'],
        'Something growing or popping up; lighter than an impact.', -13, seed=43)
def bloop_up(seed, sr):
    dur = 0.24; n = int(dur * sr); t = t_axis(dur, sr)
    y = chirp(280 * (1250 / 280) ** (t / dur) ** 0.8, sr) * np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.4
    return normalize(fade(np.stack([y, y], 1), sr, 0.004, 0.01)), 0.004


@recipe('click.ui', 'UI click', 'click', 'onset', ['click', 'mouse', 'ui', 'button', 'tap'],
        'Cursor clicks, taps and button presses.', -6, seed=51)
def click_ui(seed, sr):
    # a mouse button: the switch's sharp tick on a short, bright plastic ring, then the switch's second, lighter tick
    # 9 ms later (press and settle). No low body: a low resonance is what makes a click read as wood
    dur = 0.06; n = int(dur * sr); t = t_axis(dur, sr); g = rng(seed); hi = 3400; tau = 0.003
    tick = shaped_noise(n, sr, g, 2000, 16000, -1) * np.exp(-t / 0.0003)
    shell = modes(t, g, (hi, hi * 1.62, hi * 2.5), (tau, tau * 0.7, tau * 0.5), (1.0, 0.5, 0.3))
    t2 = np.clip(t - 0.009, 0, None); on2 = t >= 0.009
    second = on2 * (0.5 * shaped_noise(n, sr, g, 2500, 14000) * np.exp(-t2 / 0.0003)
                    + 0.3 * modes(t2, g, (hi * 1.1,), (tau * 0.6,), (1.0,)))
    y = highpass(0.8 * tick + 0.5 * shell + second, sr, 300)
    return normalize(fade(stereo(y, width=0.05, gen=g), sr, 0.0002, 0.01)), 0.0


@recipe('tick.clock', 'Clock tick', 'click', 'onset', ['tick', 'clock', 'timer', 'countdown', 'tension'],
        'A ticking clock; repeat it and speed it up for tension.', -7, seed=52)
def tick_clock(seed, sr):
    dur = 0.05; n = int(dur * sr); t = t_axis(dur, sr); g = rng(seed)
    y = np.sin(2 * np.pi * 3600 * t) * exp_decay(n, sr, 0.003) + shaped_noise(n, sr, g, 3000, 12000) * exp_decay(n, sr, 0.0008) * 0.4
    return normalize(np.stack([y, y], 1)), 0.0


@recipe('tock.wood', 'Wooden tock', 'click', 'onset', ['wood', 'tock', 'knock', 'piece', 'chess', 'board'],
        'A wooden piece set down on a board; small knocks.', -8, seed=53)
def tock_wood(seed, sr):
    dur = 0.16; n = int(dur * sr); t = t_axis(dur, sr); g = rng(seed)
    body = 0.55 * np.sin(2 * np.pi * 520 * t) * exp_decay(n, sr, 0.018) + 0.35 * np.sin(2 * np.pi * 190 * t) * exp_decay(n, sr, 0.035)
    click = shaped_noise(n, sr, g, 1500, 6000) * exp_decay(n, sr, 0.0025) * 0.5
    return normalize(stereo(body + click, width=0.05, gen=g)), 0.0


# ── tones ───────────────────────────────────────────────────────────────────────────────────────────

@recipe('bell.ding', 'Small bell ding', 'bell', 'onset', ['bell', 'ding', 'notification', 'correct', 'chime'],
        'Notifications, a correct answer, a clean "done".', -16, seed=61)
def bell_ding(seed, sr):
    # a small desk bell: a thin metal shell struck once. Inharmonic shell modes, each split into a slowly beating
    # pair, a bright metallic strike, short enough to sit under speech, in a small computed room
    dur = 1.6; n = int(dur * sr); t = t_axis(dur, sr); g = rng(seed); f0 = 2200
    y = modes(t, g, [f0 * r for r in (1.0, 2.76, 5.40, 8.93)], (0.55, 0.28, 0.12, 0.06), (1.0, 0.45, 0.22, 0.1),
              split_hz=2.5)
    y += shaped_noise(n, sr, g, 3000, 14000) * np.exp(-t / 0.0015) * 0.5
    y = room(stereo(y, width=0.2, gen=g), sr, g, rt60=0.45, mix=0.15, damp_hz=9000, predelay_ms=4)
    return normalize(fade(y, sr, 0.0003, 0.35)), 0.0003


@recipe('bleep.censor', 'Censor bleep (1 kHz)', 'tone', 'onset', ['bleep', 'censor', 'beep', 'tone', '1khz'],
        'Covering a word; stretch it with render(..., dur=).', -18, seed=62)
def bleep_censor(seed, sr, dur=0.6):
    t = t_axis(dur, sr); y = np.sin(2 * np.pi * 1000 * t)
    return normalize(fade(np.stack([y, y], 1), sr, 0.004, 0.006), -3), 0.0


@recipe('tape.stop', 'Tape stop', 'tone', 'onset', ['tape stop', 'slow down', 'pitch dive', 'stop', 'punchline'],
        'Everything winds down: a punchline, a fail, a hard stop. The anchor is where the slowdown starts.', -16, seed=63)
def tape_stop(seed, sr):
    # a bright tone in octaves, written here, played back by a "tape" whose speed falls to zero: pitch, level and
    # brightness all follow the playback rate. A mid-high source keeps the dive audible; a low one reads as a kick
    T = 0.9; dur = T + 0.1; n = int(dur * sr); t = t_axis(dur, sr); g = rng(seed); base = 440
    rate = np.clip(1 - t / T, 0, 1) ** 1.6
    pos = np.cumsum(rate) / sr                                    # position on the tape, s
    src = np.zeros(n)
    for k, r in enumerate((1, 2, 4)):
        ph = 2 * np.pi * base * r * pos + g.uniform(0, 6.28)
        src += (np.sin(ph) + 0.5 * np.sin(2 * ph) + 0.3 * np.sin(3 * ph) + 0.2 * np.sin(4 * ph)) / (1 + 0.3 * k)
    src += 0.4 * np.sin(2 * np.pi * base / 2 * pos)               # a light bass, an octave down
    y = soft_clip(0.3 * src, 1.4) * rate ** 0.4
    out = np.zeros(n)                                             # darken as it slows (block low-pass)
    for i in range(0, n, 1024):
        out[i:i + 1024] = lowpass(y[i:i + 1024], sr, 400 + 10000 * rate[min(i, n - 1)])
    out = highpass(out, sr, 60)
    return normalize(fade(stereo(out, width=0.2, gen=g), sr, 0.003, 0.05)), 0.0


@recipe('crickets.night', 'Night crickets', 'ambience', 'onset', ['crickets', 'night', 'silence', 'awkward', 'ambience'],
        'Awkward silence after a line; a quiet bed under an end card. Loop or trim it.', -11, seed=72)
def crickets_night(seed, sr):
    # a few field crickets at different distances: each chirp is a train of short pulses on a 4-5 kHz carrier
    # (the wing's resonance), each insect with its own pitch, pulse rate and chirp rhythm, plus faint night air
    dur = 4.0; n = int(dur * sr); t = t_axis(dur, sr); g = rng(seed)
    y = np.zeros((n, 2))
    for k in range(4):
        fc = g.uniform(4100, 5100); pulse_hz = g.uniform(26, 34); pulses = int(g.integers(3, 5))
        period = g.uniform(0.42, 0.7); level = (1.0, 0.6, 0.4, 0.28)[k]; pan = g.uniform(-0.7, 0.7)
        env = np.zeros(n); start = g.uniform(0, period)
        while start < dur:
            for p in range(pulses):
                t0 = start + p / pulse_hz; i0 = int(t0 * sr); m = int(0.016 * sr)
                if i0 + m < n:
                    env[i0:i0 + m] += np.sin(np.pi * np.arange(m) / m) ** 2 * g.uniform(0.8, 1.0)
            start += period * g.uniform(0.95, 1.05)
        tone = np.sin(2 * np.pi * fc * t + g.uniform(0, 6.28)) + 0.12 * np.sin(4 * np.pi * fc * t)
        c = lowpass(tone * env, sr, 9000) * level
        y += stereo(c, pan=pan)
    air = lowpass(shaped_noise(n, sr, g, 60, 2000, -4), sr, 800) * 0.02
    y += stereo(air, width=0.9, gen=g)
    y = room(y, sr, g, rt60=0.9, mix=0.3, damp_hz=7000, predelay_ms=20)
    return normalize(fade(y, sr, 0.3, 0.6), -6), 0.0


@recipe('drone.pulse', 'Pulsing sub drone', 'drone', 'onset', ['drone', 'tension', 'pulse', 'sub', 'bed'],
        'A low tension bed under a long moment; fade it in and out.', -16, seed=71)
def drone_pulse(seed, sr):
    dur = 4.0; n = int(dur * sr); t = t_axis(dur, sr); g = rng(seed)
    am = 0.55 + 0.45 * np.sin(2 * np.pi * 5.5 * t - np.pi / 2)
    y = (np.sin(2 * np.pi * 55 * t) + 0.45 * np.sin(2 * np.pi * 110.4 * t) + 0.15 * np.sin(2 * np.pi * 165.2 * t)) * am
    y += lowpass(shaped_noise(n, sr, g, 40, 400, -3), sr, 250) * 0.25
    return normalize(fade(stereo(y, width=0.2, gen=g), sr, 0.4, 0.6)), 0.0


def ids() -> List[str]:
    return sorted(RECIPES)
