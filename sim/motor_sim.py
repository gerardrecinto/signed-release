"""Simulated motor controller: the stand-in for hardware in the test stage.

Reads one frame at a time and answers ACK or NACK the way firmware would.
"""

import framecheck

SET_VELOCITY, STOP = 0x01, 0x02
ACK, NACK = 0x80, 0x81
LIMIT_MRAD_S = 5000


class Motor:
    def __init__(self) -> None:
        self.velocity = 0
        self.last_seq = None

    def handle(self, frame: bytes) -> bytes:
        try:
            seq, cmd, payload = framecheck.decode(frame)
        except ValueError:
            return framecheck.encode(0, NACK)  # corrupted: never act on it
        if seq == self.last_seq:
            return framecheck.encode(seq, ACK)  # retransmit: ack, do not apply twice
        if cmd == STOP and not payload:
            self.velocity = 0
        elif cmd == SET_VELOCITY and len(payload) == 2:
            wanted = int.from_bytes(payload, "big", signed=True)
            if abs(wanted) > LIMIT_MRAD_S:
                return framecheck.encode(seq, NACK)
            self.velocity = wanted
        else:
            return framecheck.encode(seq, NACK)
        self.last_seq = seq
        return framecheck.encode(seq, ACK)
