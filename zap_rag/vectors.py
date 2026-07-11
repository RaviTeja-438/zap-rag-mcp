"""Float vector helpers matching Java OpenAiHttp big-endian serialization."""

from __future__ import annotations

import math
import struct
from typing import Sequence


def deserialize_floats(blob: bytes) -> list[float]:
    n = len(blob) // 4
    if n == 0:
        return []
    # big-endian float32 — matches Java Float.floatToIntBits write order
    return list(struct.unpack(f">{n}f", blob))


def normalize(v: Sequence[float]) -> list[float]:
    s = math.sqrt(sum(x * x for x in v))
    if s <= 0:
        return list(v)
    return [x / s for x in v]


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    n = min(len(a), len(b))
    if n == 0:
        return 0.0
    dot = 0.0
    na = 0.0
    nb = 0.0
    for i in range(n):
        dot += a[i] * b[i]
        na += a[i] * a[i]
        nb += b[i] * b[i]
    if na <= 0 or nb <= 0:
        return 0.0
    return float(dot / (math.sqrt(na) * math.sqrt(nb)))
