"""Composes the game's sound cues from FluidR3_GM instrument samples.

Samples: https://github.com/gleitz/midi-js-soundfonts (FluidR3_GM, CC BY 3.0, Frank Wen).
Run:  SF_DIR=/path/to/midi-js-soundfonts/FluidR3_GM python3 tools/sounds.py
Writes public/sounds/<cue>.mp3
"""
import os
import subprocess
import numpy as np
from scipy.signal import fftconvolve

SR = 44100
SF = os.environ.get("SF_DIR", "/home/claude/sf/midi-js-soundfonts/FluidR3_GM")
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "public", "sounds")
NAMES = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"]
SHARP = {"C#": "Db", "D#": "Eb", "F#": "Gb", "G#": "Ab", "A#": "Bb"}
_cache = {}


def sample(instr, note):
    for k, v in SHARP.items():
        note = note.replace(k, v)
    key = (instr, note)
    if key not in _cache:
        path = os.path.join(SF, f"{instr}-mp3", f"{note}.mp3")
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
                             capture_output=True, check=True).stdout
        a = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).copy()
        # drop the encoder's leading silence
        nz = np.argmax(np.abs(a).max(axis=1) > 1e-4)
        _cache[key] = a[nz:]
    return _cache[key]


def transpose(note, semis):
    name = note.rstrip("0123456789-")
    octv = int(note[len(name):])
    for k, v in SHARP.items():
        name = name.replace(k, v)
    i = NAMES.index(name) + semis
    return NAMES[i % 12] + str(octv + i // 12)


class Mix:
    def __init__(self, seconds):
        self.buf = np.zeros((int(seconds * SR) + SR * 3, 2), dtype=np.float32)
        self.len = int(seconds * SR)

    def add(self, instr, note, t, dur=None, vel=0.8, pan=0.0, release=0.35, fade_in=0.0):
        s = sample(instr, note)
        if dur is not None:
            n = min(len(s), int((dur + release) * SR))
            s = s[:n].copy()
            r = int(release * SR)
            if r and n > r:
                s[-r:] *= np.linspace(1, 0, r)[:, None] ** 2
        else:
            s = s.copy()
        if fade_in:
            f = min(len(s), int(fade_in * SR))
            s[:f] *= np.linspace(0, 1, f)[:, None]
        g = np.array([min(1, 1 - pan), min(1, 1 + pan)], dtype=np.float32) * vel
        i = int(t * SR)
        end = min(len(self.buf), i + len(s))
        self.buf[i:end] += s[: end - i] * g

    def chord(self, instr, notes, t, dur=None, vel=0.6, spread=0.5, **kw):
        for j, n in enumerate(notes):
            pan = (j / max(1, len(notes) - 1) - 0.5) * spread
            self.add(instr, n, t, dur, vel, pan, **kw)

    def roll(self, instr, note, t, dur, v0, v1, rate=22):
        k = int(dur * rate)
        for i in range(k):
            v = v0 + (v1 - v0) * (i / max(1, k - 1)) ** 1.6
            self.add(instr, note, t + i / rate + np.random.uniform(-.004, .004), 0.09, v, pan=(-.25 if i % 2 else .25), release=0.06)

    def swell(self, t_peak, vel=0.6):
        """Reverse cymbal whose loudest point lands on t_peak."""
        s = sample("reverse_cymbal", "C4")
        env = np.abs(s).max(axis=1)
        peak = int(np.argmax(env))
        start = max(0.0, t_peak - peak / SR)
        cut = s[: peak + int(0.05 * SR)].copy()
        cut[-int(0.05 * SR):] *= np.linspace(1, 0, int(0.05 * SR))[:, None]
        i = int(start * SR)
        off = int(max(0, peak / SR - t_peak) * SR)
        seg = cut[off:]
        self.buf[i:i + len(seg)] += seg * vel

    def render(self, path, tail=1.2, wet=0.2, loop=False, rms_db=-18.0):
        dry = self.buf[: self.len + int(tail * SR) + SR]
        rv = reverb(dry, wet * 1.6)
        out = dry + rv
        if loop:
            body = out[: self.len].copy()
            t = out[self.len:]
            body[: len(t)] += t
            out = body
        else:
            env = np.abs(out).max(axis=1)
            thr = env.max() * 10 ** (-52 / 20)
            last = len(env) - np.argmax(env[::-1] > thr)
            out = out[: min(len(out), last + int(0.15 * SR))]
            f = int(0.3 * SR)
            out[-f:] *= np.linspace(1, 0, f)[:, None] ** 2
        rms = np.sqrt(np.mean(out[np.abs(out).max(axis=1) > 1e-3] ** 2)) or 1
        out = out / rms * (10 ** (rms_db / 20))
        out = 0.82 * np.tanh(out / 0.82)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-",
                        "-c:a", "libmp3lame", "-b:a", "128k", path], input=out.astype(np.float32).tobytes(), check=True)
        print(os.path.basename(path), f"{len(out)/SR:.2f}s")


_ir = None


def reverb(x, wet):
    global _ir
    if _ir is None:
        rng = np.random.default_rng(7)
        n = int(1.9 * SR)
        t = np.arange(n) / SR
        env = np.exp(-t * 3.4)
        ir = rng.standard_normal((n, 2)) * env[:, None]
        # darker tail
        k = np.exp(-np.arange(64) / 10.0); k /= k.sum()
        ir = np.stack([np.convolve(ir[:, c], k, mode="same") for c in range(2)], axis=1)
        ir[: int(0.012 * SR)] = 0
        _ir = ir / np.sqrt((ir ** 2).sum(axis=0))
    y = np.stack([fftconvolve(x[:, c], _ir[:, c])[: len(x)] for c in range(2)], axis=1)
    return y * wet


def out(name):
    return os.path.join(OUT, name + ".mp3")


np.random.seed(3)

# 1. Suspense while a box lifts and shakes (~1.75 s, then the reveal cue takes over)
m = Mix(1.8)
m.roll("timpani", "G2", 0.0, 1.72, 0.12, 0.95, rate=24)
m.add("tremolo_strings", "G2", 0.0, 1.75, 0.35, -.3, fade_in=1.2)
m.add("tremolo_strings", "D3", 0.0, 1.75, 0.3, .3, fade_in=1.2)
m.add("tremolo_strings", "G3", 0.4, 1.35, 0.28, 0, fade_in=1.0)
m.add("contrabass", "G1", 0.0, 1.75, 0.35, 0, fade_in=0.8)
m.swell(1.74, 0.5)
m.render(out("roll"), tail=0.6, wet=0.18)

# 2. A blue (low) value goes: bright, happy fanfare in C major
m = Mix(2.4)
for i, n in enumerate(["C5", "E5", "G5"]):
    m.add("trumpet", n, i * 0.1, 0.12, 0.75, -.15)
m.add("trumpet", "C6", 0.3, 0.9, 0.85, -.1)
m.add("trumpet", "G5", 0.3, 0.9, 0.55, .2)
m.chord("french_horn", ["C4", "E4", "G4"], 0.3, 1.1, 0.5)
m.chord("string_ensemble_1", ["C4", "G4", "C5", "E5"], 0.3, 1.5, 0.45)
m.add("timpani", "C3", 0.3, None, 0.9, 0)
m.add("orchestra_hit", "C5", 0.3, None, 0.35, 0)
for i, n in enumerate(["C6", "E6", "G6", "C7", "E7"]):
    m.add("glockenspiel", n, 0.32 + i * 0.07, None, 0.5, .35)
for i, n in enumerate(["C4", "E4", "G4", "C5", "E5", "G5", "C6"]):
    m.add("orchestral_harp", n, 0.02 + i * 0.035, None, 0.4, -.4)
m.render(out("lo"), tail=1.2, wet=0.22)

# 3. A red (high) value goes: sad descending brass in G minor
m = Mix(2.8)
for i, (n, d) in enumerate([("D4", .32), ("Db4", .32), ("C4", .32), ("B3", 1.3)]):
    m.add("trombone", n, i * 0.36, d, 0.75, -.1)
    m.add("french_horn", transpose(n, -12), i * 0.36, d, 0.35, .2)
m.chord("string_ensemble_1", ["G3", "Bb3", "D4"], 1.08, 1.5, 0.35, fade_in=0.3)
m.add("tuba", "G2", 1.08, 1.4, 0.6, 0)
m.add("contrabass", "G1", 1.08, 1.4, 0.4, 0)
m.add("timpani", "G2", 1.08, None, 0.45, 0)
m.render(out("hi"), tail=1.3, wet=0.22)

# 4. One of the three top prizes goes: dramatic hit and a long fall in C minor
m = Mix(3.4)
m.add("orchestra_hit", "C4", 0.0, None, 0.8, 0)
m.add("timpani", "C3", 0.0, None, 1.0, 0)
m.add("taiko_drum", "C3", 0.0, None, 0.7, 0)
m.chord("brass_section", ["C3", "Eb3", "G3", "C4"], 0.0, 2.6, 0.55, release=0.6)
m.chord("choir_aahs", ["C4", "Eb4", "G4"], 0.05, 2.6, 0.35, fade_in=0.2, release=0.6)
for i, n in enumerate(["G5", "F5", "Eb5", "D5", "C5"]):
    m.add("string_ensemble_1", n, 0.5 + i * 0.42, 0.5 if i < 4 else 1.3, 0.5, .2)
m.add("contrabass", "C2", 0.0, 3.0, 0.5, 0)
m.add("timpani", "C3", 2.18, None, 0.6, 0)
m.render(out("top"), tail=1.4, wet=0.25)

# 5. The banker calls: three telephone rings
m = Mix(6.2)
for k in range(3):
    m.add("telephone_ring", "C5", k * 2.1, 1.25, 0.8, 0, release=0.1)
m.render(out("ring"), tail=0.4, wet=0.1)

# 6. Offer refused: two hard stabs
m = Mix(1.6)
m.chord("brass_section", ["D3", "F3", "A3", "D4"], 0.0, 0.16, 0.7, release=0.08)
m.add("timpani", "D3", 0.0, None, 0.8, 0)
m.add("orchestra_hit", "D4", 0.0, None, 0.4, 0)
m.chord("brass_section", ["Db3", "E3", "Bb3", "Db4"], 0.28, 0.75, 0.75, release=0.3)
m.add("timpani", "Db3", 0.28, None, 0.95, 0)
m.add("taiko_drum", "C3", 0.28, None, 0.7, 0)
m.add("contrabass", "Db2", 0.28, 0.9, 0.5, 0)
m.render(out("no"), tail=1.0, wet=0.2)

# 7. Offer accepted: triumphant fanfare in Bb major
m = Mix(3.6)
seq = [("F4", 0, .14), ("Bb4", .16, .14), ("D5", .32, .14), ("F5", .48, .3), ("D5", .82, .12), ("F5", .96, 1.6)]
for n, t, d in seq:
    m.add("trumpet", n, t, d, 0.8, -.1)
    m.add("trumpet", transpose(n, -4) if n != "F5" else "D5", t, d, 0.45, .15)
m.chord("french_horn", ["Bb3", "D4", "F4"], 0.96, 1.6, 0.5)
m.chord("brass_section", ["Bb2", "F3", "Bb3"], 0.96, 1.6, 0.45)
m.chord("tremolo_strings", ["Bb3", "D4", "F4", "Bb4"], 0.96, 1.8, 0.4)
m.roll("timpani", "F2", 0.48, 0.46, 0.25, 0.75, rate=26)
m.add("timpani", "Bb2", 0.96, None, 1.0, 0)
m.add("orchestra_hit", "Bb4", 0.96, None, 0.4, 0)
for i, n in enumerate(["Bb5", "D6", "F6", "Bb6", "D7", "F7"]):
    m.add("glockenspiel", n, 0.98 + i * 0.06, None, 0.45, .35)
m.swell(0.96, 0.35)
m.render(out("yes"), tail=1.6, wet=0.24)

# 8. Box swap: harp sweep up and down with celesta sparkle
m = Mix(1.9)
up = ["G3", "A3", "B3", "D4", "E4", "G4", "A4", "B4", "D5", "E5", "G5", "A5", "B5", "D6"]
for i, n in enumerate(up):
    m.add("orchestral_harp", n, i * 0.03, None, 0.45, -.5 + i / len(up))
for i, n in enumerate(reversed(up)):
    m.add("orchestral_harp", n, 0.55 + i * 0.028, None, 0.4, .5 - i / len(up))
for i, n in enumerate(["D6", "G6", "B6", "D7"]):
    m.add("celesta", n, 0.42 + i * 0.09, None, 0.5, .3)
m.add("pizzicato_strings", "G3", 0.95, None, 0.5, 0)
m.add("pizzicato_strings", "D4", 0.95, None, 0.4, .2)
m.render(out("swap"), tail=1.0, wet=0.24)

# 9. The contestant's box opens: big final hit in D major
m = Mix(4.0)
m.add("orchestra_hit", "D4", 0.0, None, 0.7, 0)
m.add("timpani", "D3", 0.0, None, 1.0, 0)
m.add("taiko_drum", "C3", 0.0, None, 0.6, 0)
m.chord("brass_section", ["D3", "A3", "D4", "F#4"], 0.0, 2.8, 0.55, release=0.7)
m.chord("trumpet", ["A4", "D5", "F#5"], 0.0, 2.6, 0.5, release=0.7)
m.chord("tremolo_strings", ["D4", "F#4", "A4", "D5"], 0.0, 3.0, 0.4, release=0.7)
m.chord("choir_aahs", ["D4", "F#4", "A4"], 0.05, 2.8, 0.3, release=0.7)
m.add("tubular_bells", "D5", 0.0, None, 0.5, -.3)
for i, n in enumerate(["D6", "F#6", "A6", "D7", "F#7", "A7"]):
    m.add("glockenspiel", n, 0.05 + i * 0.07, None, 0.4, .35)
m.add("contrabass", "D2", 0.0, 3.0, 0.5, 0)
m.render(out("final"), tail=1.5, wet=0.26)

# 10. Background tension bed that loops: A minor, 96 bpm, 8 bars
bpm = 96
beat = 60 / bpm
bar = 4 * beat
m = Mix(8 * bar)
prog = [("A", ["A2", "E3", "A3", "C4"], ["A3", "C4", "E4"]), ("F", ["F2", "C3", "F3", "A3"], ["F3", "A3", "C4"]),
        ("D", ["D2", "A2", "D3", "F3"], ["D3", "F3", "A3"]), ("E", ["E2", "B2", "E3", "G#3"], ["E3", "G#3", "B3"])]
for b in range(8):
    root, arp, pad = prog[(b // 2) % 4] if b < 8 else prog[0]
    t0 = b * bar
    pattern = [arp[0], arp[2], arp[1], arp[3], arp[2], arp[1], arp[3], arp[2]]
    for i, n in enumerate(pattern):
        m.add("pizzicato_strings", n, t0 + i * beat / 2, None, 0.42 if i % 2 == 0 else 0.3, (-.3 if i % 2 else .3))
    if b % 2 == 0:
        m.chord("tremolo_strings", pad, t0, 2 * bar - 0.05, 0.16, release=0.5, fade_in=0.6)
        m.add("contrabass", arp[0].replace("2", "1") if arp[0].endswith("2") else arp[0], t0, 2 * bar - 0.1, 0.32, 0, release=0.5)
    m.add("timpani", arp[0], t0, None, 0.22, 0)
    if b % 2 == 1:
        m.add("timpani", arp[0], t0 + 3 * beat, None, 0.14, 0)
        m.add("timpani", arp[0], t0 + 3.5 * beat, None, 0.18, 0)
for t, n in [(2 * bar + 2 * beat, "E6"), (2 * bar + 2.5 * beat, "C6"), (6 * bar + 2 * beat, "E6"), (6 * bar + 2.5 * beat, "B5")]:
    m.add("celesta", n, t, None, 0.22, .4)
m.render(out("bg"), tail=2.0, wet=0.2, loop=True, rms_db=-20.0)
