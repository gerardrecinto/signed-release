from pathlib import Path

import pytest

import framecheck

VECTORS = [line.split() for line in Path(__file__).with_name("vectors.txt").read_text().splitlines()]


@pytest.mark.parametrize("seq,cmd,payload,frame", VECTORS)
def test_matches_the_cpp_vectors(seq, cmd, payload, frame):
    data = b"" if payload == "-" else bytes.fromhex(payload)
    assert framecheck.encode(int(seq), int(cmd), data).hex() == frame
    assert framecheck.decode(bytes.fromhex(frame)) == (int(seq), int(cmd), data)


def test_rejects_oversized_and_truncated():
    with pytest.raises(ValueError):
        framecheck.encode(0, 1, bytes(33))
    with pytest.raises(ValueError):
        framecheck.decode(framecheck.encode(0, 1, b"ab")[:-1])
