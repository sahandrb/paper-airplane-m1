"""Airflow mix. These tests do not open the mixer."""

import numpy as np
import pytest

from paper_airplane.app.audio import FlightAudio, audio_levels


def test_still_air_keeps_only_the_low_loop_at_the_floor() -> None:
    low, high = audio_levels(0.0, 3.55)
    assert low == pytest.approx(0.12)
    assert high == pytest.approx(0.0)


def test_three_v_star_is_the_high_loop_alone() -> None:
    v_star = 3.55
    low, high = audio_levels(3.0 * v_star, v_star)
    assert low == pytest.approx(0.0)
    assert high == pytest.approx(0.9)


def test_faster_than_the_reference_stays_clamped() -> None:
    v_star = 3.55
    assert audio_levels(100.0, v_star) == pytest.approx(audio_levels(3.0 * v_star, v_star))


def test_freeze_holds_the_sample_cursor_and_writes_silence() -> None:
    audio = FlightAudio()
    audio._low_pcm = np.ones(1000, dtype=np.float32)
    audio._high_pcm = np.zeros(1000, dtype=np.float32)
    audio._whoosh_pcm = np.ones(100, dtype=np.float32)
    audio._whoosh_left = 100
    audio._low_vol = 1.0
    audio.master = 0.5
    audio.frozen = True
    held = audio.render(735)
    assert held.shape == (735, 2)
    assert int(held.max()) == 0
    assert audio._low_cursor == 0
    assert audio._whoosh_cursor == 0
    assert audio._whoosh_left == 100
    audio.frozen = False
    heard = audio.render(10)
    assert audio._low_cursor == 10
    assert audio._whoosh_cursor == 10
    assert audio._whoosh_left == 90
    assert int(heard[0, 0]) > 0
    assert int(heard[0, 0]) == int(heard[0, 1])
