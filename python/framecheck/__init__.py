"""Python side of the frame format in include/framecheck/frame.hpp."""

from __future__ import annotations

MAX_PAYLOAD = 32


def crc16(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021 if crc & 0x8000 else crc << 1) & 0xFFFF
    return crc


def encode(seq: int, cmd: int, payload: bytes = b"") -> bytes:
    if len(payload) > MAX_PAYLOAD:
        raise ValueError("payload is over 32 bytes")
    body = bytes([seq, cmd, len(payload)]) + payload
    return b"\xa5\x5a" + body + crc16(body).to_bytes(2, "big")


def decode(frame: bytes) -> tuple[int, int, bytes]:
    if len(frame) < 7 or frame[:2] != b"\xa5\x5a":
        raise ValueError("bad header")
    length = frame[4]
    if length > MAX_PAYLOAD or len(frame) != length + 7:
        raise ValueError("bad length")
    if crc16(frame[2:-2]) != int.from_bytes(frame[-2:], "big"):
        raise ValueError("bad CRC")
    return frame[2], frame[3], frame[5:-2]
