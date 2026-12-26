import os
import math
import wave
import struct
import random

SFX_DIR = os.path.join("work", "sfx")
SAMPLE_RATE = 44100


def save_wav(path: str, samples):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        data = bytearray()
        for s in samples:
            clamped = max(-1.0, min(1.0, s))
            data.extend(struct.pack("<h", int(clamped * 32767)))
        wf.writeframes(bytes(data))


def gen_whoosh(duration=0.35):
    n = int(SAMPLE_RATE * duration)
    out, lp, rng = [], 0.0, random.Random(42)
    for i in range(n):
        t = i / n
        env = math.sin(math.pi * t) ** 1.6
        cutoff = 0.04 + 0.32 * math.sin(math.pi * t)
        noise = rng.uniform(-1.0, 1.0)
        lp += cutoff * (noise - lp)
        out.append(lp * env * 0.85)
    return out


def gen_pop(duration=0.14):
    n = int(SAMPLE_RATE * duration)
    out, phase = [], 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        p = i / n
        freq = 580.0 * (0.28 ** p) + 140.0
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        env = math.exp(-t * 28.0) * min(1.0, i / 120.0)
        out.append(math.sin(phase) * env * 0.9)
    return out


def gen_ding(duration=0.60):
    n = int(SAMPLE_RATE * duration)
    out = []
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.exp(-t * 6.5) * min(1.0, i / 150.0)
        val = (
            0.60 * math.sin(2 * math.pi * 1046.5 * t) +
            0.28 * math.sin(2 * math.pi * 2093.0 * t) +
            0.12 * math.sin(2 * math.pi * 3139.5 * t)
        )
        out.append(val * env * 0.75)
    return out


def gen_boom(duration=0.65):
    n = int(SAMPLE_RATE * duration)
    out, phase = [], 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        p = i / n
        freq = 125.0 * math.exp(-p * 3.2) + 38.0
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        env = math.exp(-t * 5.2) * min(1.0, i / 100.0)
        sub = math.sin(phase)
        punch = math.sin(phase * 2.0) * math.exp(-t * 18.0) * 0.35
        out.append((sub + punch) * env * 0.92)
    return out


def gen_riser(duration=0.65):
    n = int(SAMPLE_RATE * duration)
    out, phase, lp, rng = [], 0.0, 0.0, random.Random(99)
    for i in range(n):
        p = i / n
        freq = 220.0 + 660.0 * (p ** 2)
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        env = (p ** 1.8) * (1.0 if p < 0.92 else (1.0 - p) / 0.08)
        noise = rng.uniform(-1.0, 1.0)
        lp += (0.05 + 0.25 * p) * (noise - lp)
        out.append((0.55 * math.sin(phase) + 0.45 * lp) * env * 0.7)
    return out


def gen_chime(duration=0.75):
    n = int(SAMPLE_RATE * duration)
    freqs = [523.25, 659.25, 783.99, 1046.50]
    out = []
    for i in range(n):
        t = i / SAMPLE_RATE
        val = 0.0
        for idx, f in enumerate(freqs):
            delay = idx * 0.06
            if t >= delay:
                dt = t - delay
                env = math.exp(-dt * 4.5) * min(1.0, dt * 80.0)
                val += math.sin(2 * math.pi * f * dt) * env * 0.25
        out.append(val * 0.85)
    return out


GENERATORS = {
    "whoosh.wav": gen_whoosh,
    "pop.wav": gen_pop,
    "ding.wav": gen_ding,
    "boom.wav": gen_boom,
    "riser.wav": gen_riser,
    "chime.wav": gen_chime,
}


def main():
    os.makedirs(SFX_DIR, exist_ok=True)
    for filename, fn in GENERATORS.items():
        path = os.path.join(SFX_DIR, filename)
        save_wav(path, fn())
        print(f"[Step 0] Đã tạo SFX: {path}")


if __name__ == "__main__":
    main()
