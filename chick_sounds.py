"""Chick peeps, made from scratch with sine waves: no downloads, no sound files to ship.

ensure_sounds(folder) writes a few short .wav files the first time; play(path) plays one.
"""
import math
import os
import struct
import wave

RATE = 22050
VOLUME = 0.30                       # of full scale; kept low so it never startles


def _chirp(f0, f1, seconds, volume):
    """One rising 'pip': a quick pitch sweep with a little warble, like a real chick."""
    n = int(RATE * seconds)
    phase, out = 0.0, []
    for i in range(n):
        t = i / n
        freq = (f0 + (f1 - f0) * t ** 0.8) * (1 + 0.025 * math.sin(2 * math.pi * 38 * i / RATE))
        phase += 2 * math.pi * freq / RATE
        attack = min(1.0, i / (RATE * 0.006))
        release = 1.0 if t < 0.8 else (1 - t) / 0.2
        env = attack * release * math.exp(-2.6 * t)
        tone = math.sin(phase) + 0.35 * math.sin(2 * phase) + 0.12 * math.sin(3 * phase)
        out.append(volume * env * tone / 1.5)
    return out


def _gap(seconds):
    return [0.0] * int(RATE * seconds)


# Each call is a few pips: (start pitch Hz, end pitch Hz, seconds) or a pause in seconds.
CALLS = {
    "peep1": [(2500, 3500, 0.09), 0.05, (2700, 3800, 0.11)],
    "peep2": [(2900, 3600, 0.07), 0.04, (2700, 3500, 0.07), 0.04, (3000, 3900, 0.09)],
    "peep3": [(2300, 3700, 0.16), 0.06, (3300, 2800, 0.08)],
}


def _write(path, samples):
    with wave.open(path, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(RATE)
        wav.writeframes(b"".join(
            struct.pack("<h", int(max(-1.0, min(1.0, s)) * 32767)) for s in samples))


def ensure_sounds(folder):
    """Make the peep files if they aren't there yet. Returns their paths."""
    os.makedirs(folder, exist_ok=True)
    paths = []
    for name, parts in CALLS.items():
        path = os.path.join(folder, name + ".wav")
        if not os.path.exists(path):
            samples = []
            for part in parts:
                samples += _gap(part) if isinstance(part, float) else _chirp(*part, VOLUME)
            _write(path, samples + _gap(0.05))
        paths.append(path)
    return paths


def play(path):
    """Play a file in the background. Silently does nothing if there is no sound device."""
    try:
        import winsound
        winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        return True
    except (ImportError, RuntimeError):
        return False
