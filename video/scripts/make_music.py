import array
import math
import os
import random
import sys
import wave

SR = 48000
BPM = 128
BEAT = 60 / BPM
BAR = BEAT * 4
DUR = float(os.environ.get("DUR", "90"))
BARS = int(round(DUR / BAR))
N = int(SR * DUR)
OUT = os.path.join(os.path.dirname(__file__), "..", "assets", "audio", "drive.wav")
TAU = math.tau

CHORDS = [
    {"root": 73.42, "notes": [146.83, 185.00, 220.00, 293.66, 369.99]},
    {"root": 55.00, "notes": [110.00, 138.59, 164.81, 220.00, 277.18]},
    {"root": 61.74, "notes": [123.47, 146.83, 185.00, 246.94, 293.66]},
    {"root": 49.00, "notes": [98.00, 123.47, 146.83, 196.00, 246.94]},
]
ARP = [0, 2, 1, 3, 2, 4, 3, 1, 0, 2, 3, 4, 2, 3, 1, 2]

left = array.array("f", [0.0]) * N
right = array.array("f", [0.0]) * N
rng = random.Random(128)


def mix(start, duration, signal, pan=0.0):
    first = max(0, int(start * SR))
    last = min(N, first + int(duration * SR))
    if first >= last:
        return
    angle = (pan + 1) * math.pi / 4
    gl = math.cos(angle)
    gr = math.sin(angle)
    iterator = iter(signal)
    for i in range(last - first):
        sample = next(iterator)
        j = first + i
        left[j] += sample * gl
        right[j] += sample * gr


def pluck(start, frequency, amplitude, pan):
    duration = BEAT * 0.46
    phase = TAU * frequency
    signal = []
    for i in range(int(duration * SR)):
        t = i / SR
        env = min(1.0, t / 0.004) * math.exp(-9.5 * t)
        value = math.sin(phase * t) + 0.32 * math.sin(2 * phase * t) + 0.12 * math.sin(3 * phase * t)
        signal.append(value * env * amplitude)
    mix(start, duration, signal, pan)


def bass(start, frequency, amplitude):
    duration = BEAT * 0.92
    phase = TAU * frequency
    signal = []
    for i in range(int(duration * SR)):
        t = i / SR
        env = min(1.0, t / 0.006) * math.exp(-4.8 * t) * min(1.0, (duration - t) / 0.045)
        value = math.sin(phase * t) + 0.28 * math.sin(2 * phase * t) + 0.09 * math.sin(3 * phase * t)
        signal.append(value * env * amplitude)
    mix(start, duration, signal)


def pad(start, frequencies, amplitude):
    duration = BAR + 0.08
    signal = [0.0] * int(duration * SR)
    for voice, frequency in enumerate(frequencies):
        phase = TAU * frequency
        detune = 1 + (voice - 1.5) * 0.0011
        for i in range(len(signal)):
            t = i / SR
            env = min(1.0, t / 0.10) * min(1.0, max(0.0, (duration - t) / 0.24))
            pump = 0.66 + 0.34 * (1 - math.exp(-(t % BEAT) / 0.075))
            signal[i] += (math.sin(phase * detune * t + voice * 0.8) + 0.12 * math.sin(2 * phase * t)) * env * pump
    scale = amplitude / max(1, len(frequencies))
    mix(start, duration, (value * scale for value in signal), -0.28 if len(frequencies) % 2 else 0.28)


def lead(start, frequency, amplitude, pan):
    duration = BEAT * 0.82
    phase = TAU * frequency
    signal = []
    for i in range(int(duration * SR)):
        t = i / SR
        vibrato = 0.003 * math.sin(TAU * 5.2 * t)
        env = min(1.0, t / 0.012) * math.exp(-5.4 * t) * min(1.0, (duration - t) / 0.05)
        value = math.sin(phase * (1 + vibrato) * t) + 0.22 * math.sin(2 * phase * t) + 0.08 * math.sin(3 * phase * t)
        signal.append(value * env * amplitude)
    mix(start, duration, signal, pan)
    mix(start + BEAT * 0.75, duration, (value * 0.24 for value in signal), -pan)


def kick(start, amplitude):
    duration = 0.38
    signal = []
    for i in range(int(duration * SR)):
        t = i / SR
        phase = TAU * (48 * t + 118 * 0.026 * (1 - math.exp(-t / 0.026)))
        env = math.exp(-12.5 * t) * min(1.0, t / 0.002)
        click = rng.uniform(-1, 1) * math.exp(-90 * t) * 0.12
        signal.append((math.sin(phase) + click) * env * amplitude)
    mix(start, duration, signal)


def clap(start, amplitude):
    duration = 0.24
    signal = []
    previous = 0.0
    for i in range(int(duration * SR)):
        t = i / SR
        noise = rng.uniform(-1, 1)
        high = noise - 0.72 * previous
        previous = noise
        bursts = math.exp(-34 * t)
        bursts += 0.7 * math.exp(-34 * max(0.0, t - 0.013)) if t >= 0.013 else 0.0
        bursts += 0.5 * math.exp(-34 * max(0.0, t - 0.027)) if t >= 0.027 else 0.0
        signal.append(high * bursts * min(1.0, t / 0.001) * amplitude)
    mix(start, duration, signal, 0.05)


def hat(start, amplitude, pan, open_hat=False):
    duration = 0.20 if open_hat else 0.065
    signal = []
    previous = 0.0
    for i in range(int(duration * SR)):
        t = i / SR
        noise = rng.uniform(-1, 1)
        high = noise - previous
        previous = noise
        env = math.exp(-(20 if open_hat else 62) * t) * min(1.0, t / 0.001)
        signal.append(high * env * amplitude)
    mix(start, duration, signal, pan)


for bar in range(BARS):
    start = bar * BAR
    chord = CHORDS[bar % 4]
    section = bar // 8
    pad_level = [0.070, 0.090, 0.085, 0.065, 0.090, 0.095, 0.090, 0.055][min(section, 7)]
    pad(start, chord["notes"][:4], pad_level)

    steps = 16 if section not in (0, 3) else 8
    for step in range(steps):
        if section == 0 and bar < 2 and step % 2:
            continue
        note = chord["notes"][ARP[step]]
        level = 0.070 if section in (0, 3, 7) else 0.095
        if section in (2, 4, 5, 6) and step in (3, 7, 11, 15):
            note *= 2
        pluck(start + step * BEAT / 4, note, level, -0.46 if step % 2 == 0 else 0.46)

    drums = 2 <= bar < BARS - 3 and not (24 <= bar < 28)
    if drums:
        for beat in range(4):
            kick(start + beat * BEAT, 0.46 if section not in (0, 7) else 0.36)
        clap(start + BEAT, 0.15)
        clap(start + 3 * BEAT, 0.17)
        for step in range(8):
            hat(start + step * BEAT / 2, 0.038 if step % 2 == 0 else 0.026, -0.32 if step % 2 == 0 else 0.32)
        if section in (2, 4, 5, 6):
            for step in range(1, 16, 2):
                hat(start + step * BEAT / 4, 0.017, 0.42 if step % 4 == 1 else -0.42)
            hat(start + BEAT * 0.5, 0.038, 0.38, True)
            hat(start + BEAT * 2.5, 0.038, -0.38, True)

    if bar >= 2 and not (24 <= bar < 28):
        bass(start, chord["root"], 0.22)
        bass(start + BEAT, chord["root"], 0.16)
        bass(start + BEAT * 1.5, chord["root"] * 2, 0.12)
        bass(start + BEAT * 2, chord["root"], 0.20)
        bass(start + BEAT * 3.5, chord["root"] * 2, 0.12)

    if section in (2, 4, 5, 6):
        melody = [4, 3, 2, 3]
        for beat, note_index in enumerate(melody):
            lead(start + (beat + 0.5) * BEAT, chord["notes"][note_index], 0.060, -0.18 if beat % 2 == 0 else 0.18)

fade_in = int(0.45 * SR)
fade_out = int(2.4 * SR)
for i in range(fade_in):
    gain = i / fade_in
    left[i] *= gain
    right[i] *= gain
for i in range(fade_out):
    gain = i / fade_out
    j = N - 1 - i
    left[j] *= gain
    right[j] *= gain

peak = max(max(abs(value) for value in left), max(abs(value) for value in right)) or 1.0
scale = 0.82 / peak
pcm = array.array("h", [0]) * (N * 2)
for i in range(N):
    pcm[2 * i] = int(max(-1.0, min(1.0, left[i] * scale)) * 32767)
    pcm[2 * i + 1] = int(max(-1.0, min(1.0, right[i] * scale)) * 32767)
if sys.byteorder != "little":
    pcm.byteswap()

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with wave.open(OUT, "wb") as output:
    output.setnchannels(2)
    output.setsampwidth(2)
    output.setframerate(SR)
    output.writeframes(pcm.tobytes())
print("wrote", OUT, f"{DUR}s, {BPM} BPM, D major, peak normalized to 0.82")
