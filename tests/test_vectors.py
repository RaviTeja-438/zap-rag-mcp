import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from zap_rag.vectors import cosine, deserialize_floats, normalize


def test_deserialize_big_endian():
    # Java-style big-endian float bits for 1.0, 2.0
    blob = struct.pack(">2f", 1.0, 2.0)
    v = deserialize_floats(blob)
    assert abs(v[0] - 1.0) < 1e-6
    assert abs(v[1] - 2.0) < 1e-6


def test_normalize_and_cosine():
    a = normalize([3.0, 0.0, 0.0])
    b = normalize([3.0, 0.0, 0.0])
    assert abs(cosine(a, b) - 1.0) < 1e-5
    c = normalize([0.0, 4.0, 0.0])
    assert abs(cosine(a, c)) < 1e-5
