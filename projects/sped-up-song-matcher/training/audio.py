"""ffmpeg does the changing (with Rubber Band), the encoding and the decoding."""

import subprocess

import numpy as np
from synth import SR


def _ffmpeg(args: list[str], data: bytes) -> bytes:
    cmd = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", *args]
    return subprocess.run(cmd, input=data, stdout=subprocess.PIPE, check=True).stdout


def change(wave: np.ndarray, speed: float, semitones: float, mp3: bool = False) -> bytes:
    """A wave played at `speed` (1.0 = as it was) and moved by `semitones`, each without the other."""
    args = ["-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "pipe:0"]
    if speed != 1.0 or semitones != 0:
        args += ["-af", f"rubberband=tempo={speed:.4f}:pitch={2 ** (semitones / 12):.6f}"]
    if mp3:
        args += ["-c:a", "libmp3lame", "-b:a", "16k", "-ar", str(SR), "-f", "mp3", "pipe:1"]
    else:
        args += ["-f", "f32le", "pipe:1"]
    return _ffmpeg(args, wave.astype(np.float32).tobytes())


def floats(data: bytes) -> np.ndarray:
    return np.frombuffer(data, dtype=np.float32).copy()


def decode(data: bytes) -> np.ndarray:
    return floats(_ffmpeg(["-i", "pipe:0", "-f", "f32le", "-ar", str(SR), "-ac", "1", "pipe:1"], data))
