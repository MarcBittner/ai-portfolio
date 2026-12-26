"""WAV in and out with numpy only: PCM 8/16/24/32, float, mu-law, A-law and IMA ADPCM, always returned as 8 kHz mono."""
import struct

import numpy as np

RATE = 8000
MAX_SECONDS = 300
BLOCK, PER_BLOCK = 256, 505

STEPS = np.array([
    7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66, 73, 80, 88, 97, 107,
    118, 130, 143, 157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494, 544, 598, 658, 724, 796, 876, 963,
    1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499, 2749, 3024, 3327, 3660, 4026, 4428, 4871, 5358, 5894,
    6484, 7132, 7845, 8630, 9493, 10442, 11487, 12635, 13899, 15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794,
    32767])
MOVES = np.array([-1, -1, -1, -1, 2, 4, 6, 8] * 2)


class BadAudio(ValueError):
    pass


def _step(value, index, nibble):
    step = STEPS[index]
    delta = (step >> 3) + (step >> 2) * (nibble & 1) + (step >> 1) * (nibble >> 1 & 1) + step * (nibble >> 2 & 1)
    value = np.clip(np.where(nibble & 8, value - delta, value + delta), -32768, 32767)
    return value, np.clip(index + MOVES[nibble], 0, 88)


def encode_adpcm(wave):
    """Blocks are independent, so all of them are coded side by side, one sample at a time."""
    pcm = np.round(np.asarray(wave) * 32767).astype(np.int64)
    blocks = -(-len(pcm) // PER_BLOCK)
    pcm = np.pad(pcm, (0, blocks * PER_BLOCK - len(pcm))).reshape(blocks, PER_BLOCK)
    value = pcm[:, 0].copy()
    guess = np.abs(np.diff(pcm[:, :20], axis=1)).mean(axis=1)
    index = np.clip(np.searchsorted(STEPS, guess), 0, 88)
    head = np.zeros((blocks, 4), np.uint8)
    head[:, :2] = value.astype("<i2").view(np.uint8).reshape(blocks, 2)
    head[:, 2] = index
    nibbles = np.zeros((blocks, PER_BLOCK - 1), np.uint8)
    for i in range(1, PER_BLOCK):
        diff, step = pcm[:, i] - value, STEPS[index]
        nibble = np.minimum(np.abs(diff) * 4 // step, 7) + np.where(diff < 0, 8, 0)
        value, index = _step(value, index, nibble)
        nibbles[:, i - 1] = nibble
    body = np.concatenate([head, nibbles[:, ::2] | nibbles[:, 1::2] << 4], axis=1).tobytes()
    fmt = struct.pack("<HHIIHHHH", 17, 1, RATE, RATE * BLOCK // PER_BLOCK, BLOCK, 4, 2, PER_BLOCK)
    return _riff(fmt, body)


def _riff(fmt, body):
    chunks = b"fmt " + struct.pack("<I", len(fmt)) + fmt + b"data" + struct.pack("<I", len(body)) + body
    return b"RIFF" + struct.pack("<I", 4 + len(chunks)) + b"WAVE" + chunks


def pcm16(wave):
    body = np.round(np.clip(wave, -1, 1) * 32767).astype("<i2").tobytes()
    return _riff(struct.pack("<HHIIHH", 1, 1, RATE, RATE * 2, 2, 16), body)


def _adpcm(body, align):
    blocks = len(body) // align
    raw = np.frombuffer(body[: blocks * align], np.uint8).reshape(blocks, align)
    value = raw[:, :2].copy().view("<i2")[:, 0].astype(np.int64)
    index = np.clip(raw[:, 2].astype(np.int64), 0, 88)
    packed = raw[:, 4:].astype(np.int64)
    nibbles = np.stack([packed & 15, packed >> 4], axis=2).reshape(blocks, -1)
    out = np.empty((blocks, nibbles.shape[1] + 1), np.int64)
    out[:, 0] = value
    for i in range(nibbles.shape[1]):
        value, index = _step(value, index, nibbles[:, i])
        out[:, i + 1] = value
    return out.reshape(-1) / 32768


def _mulaw(raw):
    u = ~raw.astype(np.int64) & 255
    size = (((u & 15) << 3) + 132 << (u >> 4 & 7)) - 132
    return np.where(u & 128, -size, size) / 32768


def _alaw(raw):
    a = raw.astype(np.int64) ^ 0x55
    exp, size = a >> 4 & 7, (a & 15) << 4
    size = np.where(exp == 0, size + 8, size + 0x108 << np.maximum(exp - 1, 0))
    return np.where(a & 128, size, -size) / 32768


def _samples(kind, bits, body, align, channels):
    if kind == 17:
        if channels != 1 or align < 8:
            raise BadAudio("ADPCM files must have one channel.")
        return _adpcm(body, align)
    if kind in (6, 7):
        raw = np.frombuffer(body, np.uint8)
        return _mulaw(raw) if kind == 7 else _alaw(raw)
    if kind == 3 and bits == 32:
        wave = np.frombuffer(body[: len(body) // 4 * 4], "<f4").astype(float)
        if not np.isfinite(wave).all():
            raise BadAudio("The sound contains values that are not numbers.")
        return np.clip(wave, -1, 1)
    if kind == 1 and bits == 8:
        return (np.frombuffer(body, np.uint8).astype(float) - 128) / 128
    if kind == 1 and bits == 16:
        return np.frombuffer(body[: len(body) // 2 * 2], "<i2") / 32768
    if kind == 1 and bits == 24:
        b = np.frombuffer(body[: len(body) // 3 * 3], np.uint8).reshape(-1, 3).astype(np.int64)
        v = b[:, 0] | b[:, 1] << 8 | b[:, 2] << 16
        return np.where(v >= 1 << 23, v - (1 << 24), v) / (1 << 23)
    if kind == 1 and bits == 32:
        return np.frombuffer(body[: len(body) // 4 * 4], "<i4") / 2**31
    raise BadAudio(f"This WAV uses an encoding that is not read here (format {kind}, {bits} bit). "
                   "Save it as 16 bit PCM.")


def _resample(wave, rate):
    """Low-pass and pick, ten seconds of output at a time, so that memory does not grow with the rate."""
    if rate == RATE:
        return wave.astype(float)
    half, taps = 0, np.ones(1)
    if rate > RATE:
        half = int(12 * rate / RATE)
        cut = 0.45 * RATE / rate
        taps = 2 * cut * np.sinc(2 * cut * np.arange(-half, half + 1)) * np.hanning(2 * half + 1)
        taps /= taps.sum()
    count = int(len(wave) * RATE / rate)
    out = np.empty(count)
    for at in range(0, count, 10 * RATE):
        spot = np.arange(at, min(at + 10 * RATE, count)) * rate / RATE
        low, high = int(spot[0]) - half, int(spot[-1]) + 2 + half
        piece = np.pad(wave[max(low, 0): high], (max(-low, 0), max(high - len(wave), 0)))
        out[at: at + len(spot)] = np.interp(spot - low - half, np.arange(len(piece) - 2 * half),
                                            np.convolve(piece, taps, "valid"))
    return out


def read(data: bytes):
    if len(data) < 12 or data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise BadAudio("This is not a WAV file. Save the recording as WAV and send it again.")
    at, fmt, body = 12, None, None
    while at + 8 <= len(data):
        name, size = data[at: at + 4], struct.unpack_from("<I", data, at + 4)[0]
        chunk = data[at + 8: at + 8 + size]
        if name == b"fmt ":
            fmt = chunk
        elif name == b"data":
            body = chunk
            break
        at += 8 + size + size % 2
    if fmt is None or len(fmt) < 16 or not body:
        raise BadAudio("The WAV file has no readable sound in it.")
    kind, channels, rate, _, align, bits = struct.unpack_from("<HHIIHH", fmt)
    if kind == 0xFFFE and len(fmt) >= 26:
        kind = struct.unpack_from("<H", fmt, 24)[0]
    if not 1 <= channels <= 8 or not 6000 <= rate <= 192000:
        raise BadAudio("The WAV file needs 1 to 8 channels and a rate from 6 to 192 kHz.")
    if kind != 17 and len(body) / max(align, 1) / rate > MAX_SECONDS + 1:
        raise BadAudio(f"The recording is longer than {MAX_SECONDS // 60} minutes. Send a shorter piece.")
    unit = max(align, 1) if kind == 17 else channels * max(bits // 8, 1)
    step = max(1, 400_000 // unit) * unit
    room = len(body) * 2 if kind == 17 else len(body) // unit
    wave, filled = np.empty(room, np.float32), 0
    for at in range(0, len(body), step):
        part = _samples(kind, bits, body[at: at + step], align, channels)
        part = part[: len(part) // channels * channels].reshape(-1, channels).mean(axis=1)
        wave[filled: filled + len(part)] = part
        filled += len(part)
    wave = wave[:filled]
    if len(wave) / rate > MAX_SECONDS + 1:
        raise BadAudio(f"The recording is longer than {MAX_SECONDS // 60} minutes. Send a shorter piece.")
    if len(wave) < rate:
        raise BadAudio("The recording is shorter than one second.")
    return _resample(wave, rate)
