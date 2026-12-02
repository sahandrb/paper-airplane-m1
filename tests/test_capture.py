"""Pause holds simulation time. Capture writes a window mp4 without a microphone."""

from __future__ import annotations

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from pathlib import Path

import numpy as np
import pygame
import pytest

from paper_airplane.analysis import Overlays
from paper_airplane.app.capture import WindowCapture, mix_pcm
from paper_airplane.app.dock import hit_test
from paper_airplane.app.main import _advance
from paper_airplane.simulation import Trajectory
from paper_airplane.trails import Session


def _path() -> Trajectory:
    zeros = np.zeros(2)
    return Trajectory(
        t=np.array([0.0, 2.0]),
        v=np.array([2.0, 4.0]),
        gamma=np.array([0.0, -0.2]),
        h=np.array([2.0, 1.0]),
        r=np.array([0.0, 10.0]),
        theta=np.array([0.1, -0.1]),
        q_dyn=zeros,
        ke=zeros,
        pe=zeros,
        energy=zeros,
        status="ok",
        terminated_by="tf",
    )


def test_pause_does_not_advance_simulation_time() -> None:
    session = Session(phase="playing", paused=True, t_sim=0.25, flight=_path(), speed=4.0)
    held = _advance(session, 0.5, Overlays())
    assert held.t_sim == pytest.approx(0.25)
    assert held.phase == "playing"
    held.paused = False
    moved = _advance(held, 0.5, Overlays())
    assert moved.t_sim == pytest.approx(2.0)


def test_pause_and_record_are_on_the_ground_bar() -> None:
    assert hit_test((920, 570)) == "pause"
    assert hit_test((1010, 570)) == "record"


def test_mix_pads_a_short_microphone_take() -> None:
    sim = np.zeros((8, 2), dtype=np.int16)
    sim[:, 0] = 1000
    sim[:, 1] = 1000
    mic = np.full(3, 0.5, dtype=np.float32)
    mixed = mix_pcm(sim, mic)
    plain = mix_pcm(sim, None)
    assert mixed.shape == (8, 2)
    assert int(mixed[0, 0]) > int(plain[0, 0])
    assert int(mixed[7, 0]) == int(plain[7, 0])


def test_capture_reads_the_simulator_surface(tmp_path: Path) -> None:
    pygame.display.init()
    screen = pygame.Surface((16, 16))
    screen.fill((0, 180, 40))
    capture = WindowCapture()
    assert capture.start(16, 16, microphone=False, directory=tmp_path)
    capture.write_surface(screen, np.zeros((735, 2), dtype=np.int16))
    path = capture.stop()
    assert path is not None and path.stat().st_size > 0


def test_a_pause_keeps_recording_for_the_real_pause(tmp_path: Path) -> None:
    capture = WindowCapture()
    assert capture.start(16, 16, microphone=False, directory=tmp_path)
    frame = np.zeros((16, 16, 3), dtype=np.uint8)
    asked: list[int] = []

    def silence(count: int) -> np.ndarray:
        asked.append(count)
        return np.zeros((count, 2), dtype=np.int16)

    capture.write_realtime(frame, silence, 0.5)
    assert capture._frames == 30
    assert asked == [30 * 735]
    path = capture.stop()
    assert path is not None and path.stat().st_size > 0


def test_capture_writes_a_short_mp4_without_a_microphone(tmp_path: Path) -> None:
    capture = WindowCapture()
    assert capture.start(16, 16, microphone=False, directory=tmp_path)
    frame = np.zeros((16, 16, 3), dtype=np.uint8)
    frame[..., 0] = 255
    silence = np.zeros((735, 2), dtype=np.int16)
    capture.write_frame(frame, silence)
    capture.write_frame(frame, silence)
    path = capture.stop()
    assert path is not None
    assert path.exists()
    assert path.stat().st_size > 0
    assert path.parent == tmp_path
    assert not list(tmp_path.glob("*.video.mp4"))
    assert not list(tmp_path.glob("*.s16le"))
