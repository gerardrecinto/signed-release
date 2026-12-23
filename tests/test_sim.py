"""Simulation stage: the compiled C++ tool drives the simulated controller."""

import os
import subprocess

import pytest

import framecheck
from motor_sim import ACK, NACK, SET_VELOCITY, STOP, Motor

TOOL = os.environ.get("FRAMETOOL")
pytestmark = pytest.mark.skipif(not TOOL, reason="set FRAMETOOL to the built binary")


def cpp_frame(seq: int, cmd: int, payload: str = "") -> bytes:
    args = [TOOL, "encode", str(seq), str(cmd)] + ([payload] if payload else [])
    return bytes.fromhex(subprocess.run(args, check=True, capture_output=True, text=True).stdout.strip())


def reply(motor: Motor, frame: bytes) -> int:
    return framecheck.decode(motor.handle(frame))[1]


def test_command_then_stop():
    motor = Motor()
    assert reply(motor, cpp_frame(1, SET_VELOCITY, "03e8")) == ACK
    assert motor.velocity == 1000
    assert reply(motor, cpp_frame(2, STOP)) == ACK
    assert motor.velocity == 0


def test_over_limit_and_corrupted_frames_never_move_the_motor():
    motor = Motor()
    assert reply(motor, cpp_frame(1, SET_VELOCITY, "7fff")) == NACK
    bad = bytearray(cpp_frame(2, SET_VELOCITY, "03e8"))
    bad[6] ^= 0x01
    assert reply(motor, bytes(bad)) == NACK
    assert motor.velocity == 0


def test_retransmit_is_not_applied_twice():
    motor = Motor()
    frame = cpp_frame(7, SET_VELOCITY, "03e8")
    assert reply(motor, frame) == ACK
    motor.velocity = 0  # something else stopped the motor
    assert reply(motor, frame) == ACK
    assert motor.velocity == 0


def test_cpp_tool_rejects_a_corrupted_frame():
    result = subprocess.run([TOOL, "decode", "a55a0002000000"], capture_output=True, text=True)
    assert result.returncode == 1
    assert "rejected" in result.stderr
