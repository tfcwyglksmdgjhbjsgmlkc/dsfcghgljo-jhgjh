"""Keyframe helpers: eased pose-to-pose curves, walk cycles, idle life, handheld camera."""
import math

def clamp(x, a=0.0, b=1.0): return a if x < a else b if x > b else x
def ease(x, kind='io'):
    x = clamp(x)
    if kind == 'l': return x
    if kind == 's': return 1.0 if x >= 1 else 0.0
    if kind == 'i': return x * x * x
    if kind == 'o': return 1 - (1 - x) ** 3
    if kind == 'b':                       # ease out with overshoot (snappy pose hit)
        c1 = 1.9; c3 = c1 + 1
        return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2
    if kind == 'e':                       # elastic settle (door slam, bounce)
        if x in (0.0, 1.0): return x
        return 2 ** (-9 * x) * math.sin((x * 10 - 0.75) * (2 * math.pi / 3)) + 1
    return x * x * x * (x * (6 * x - 15) + 10)   # 'io' smootherstep

def lerp(a, b, k):
    if isinstance(a, (tuple, list)): return tuple(x + (y - x) * k for x, y in zip(a, b))
    return a + (b - a) * k

def K(t, keys, default_kind='io'):
    """keys: [(t0, v0), (t1, v1[, kind]), ...] -> value at t. kind is the easing INTO that key."""
    if t <= keys[0][0]: return keys[0][1]
    for i in range(1, len(keys)):
        if t <= keys[i][0]:
            t0, v0 = keys[i - 1][0], keys[i - 1][1]; t1, v1 = keys[i][0], keys[i][1]
            kind = keys[i][2] if len(keys[i]) > 2 else default_kind
            return lerp(v0, v1, ease((t - t0) / max(t1 - t0, 1e-6), kind))
    return keys[-1][1]

def noise(t, seed=0.0, f=1.0):
    """smooth pseudo-noise in about -1..1"""
    return (math.sin(t * 1.7 * f + seed) * 0.5 + math.sin(t * 2.9 * f + seed * 1.3 + 1.1) * 0.3 + math.sin(t * 5.3 * f + seed * 2.1 + 2.3) * 0.2)

def breathe(t, seed=0.0, amt=1.0):
    return math.sin(t * 2 * math.pi / 2.6 + seed) * amt

def blink(t, times, dur=0.16):
    """eye openness multiplier, 1 = open; a quick blink at each time"""
    o = 1.0
    for b in times:
        x = (t - b) / dur
        if 0 <= x <= 1: o = min(o, abs(1 - 2 * x) ** 0.7)
    return o

def walk(t, t0, t1, p0, p1, cadence=2.0, amp=38.0, ramp=0.18):
    """walk from p0 to p1 between t0 and t1. returns (pos, phase, w) with w the stride amount (0 at rest)."""
    k = (t - t0) / max(t1 - t0, 1e-6)
    pos = lerp(p0, p1, ease(k, 'io') * 0.15 + clamp(k) * 0.85)
    w = clamp(min((t - t0) / ramp, (t1 - t) / ramp)) if t0 <= t <= t1 else 0.0
    phase = (clamp(t, t0, t1) - t0) * cadence
    return pos, phase, w

def stride(phase, w, amp=38.0, arm=32.0):
    s = math.sin(phase * 2 * math.pi)
    return dict(legL=s * amp * w, legR=-s * amp * w, armL=(-s * arm * w, 6 * w), armR=(s * arm * w, 6 * w),
                hipz=abs(math.cos(phase * 2 * math.pi)) * 0.035 * w, twist=s * 6 * w, side=0.0)
