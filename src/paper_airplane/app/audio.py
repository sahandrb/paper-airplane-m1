"""Airflow loops and the launch whoosh.

A missing device or file logs a warning and leaves the window silent.
The level function does not touch the mixer.
"""

from __future__ import annotations

import logging
import wave
from pathlib import Path

import numpy as np

log = logging.getLogger(__name__)

MASTER_DEFAULT = 0.8
SLEW_FLIGHT_S = 0.05
SLEW_QUIET_S = 0.3
SAMPLE_RATE = 44100
CAPTURE_FPS = 60
SAMPLES_PER_FRAME = SAMPLE_RATE // CAPTURE_FPS


def audio_levels(v_m_s: float, v_star: float) -> tuple[float, float]:
    """Low and high loop gains for a true airspeed, before the master gain.

    ``V_ref`` is ``3 V*``. The extra loudness and the high-loop weight follow
    ``(V / V_ref)^2``, clamped to the unit interval.
    """
    v_ref = 3.0 * v_star
    if v_ref <= 0.0:
        ratio = 0.0
    else:
        ratio = min(1.0, max(0.0, v_m_s / v_ref))
    volume = 0.12 + 0.78 * ratio * ratio
    return ((1.0 - ratio) * volume, ratio * volume)


def _sound_dir() -> Path:
    return Path(__file__).resolve().parents[3] / "assets" / "sound"


class FlightAudio:
    """Two seamless loops plus one whoosh. Volumes slew; the loops stay running."""

    def __init__(self) -> None:
        self.master = MASTER_DEFAULT
        self.muted = False
        self.enabled = False
        self._low = None
        self._high = None
        self._whoosh = None
        self._low_vol = 0.0
        self._high_vol = 0.0
        self.frozen = False
        self._low_pcm: np.ndarray | None = None
        self._high_pcm: np.ndarray | None = None
        self._whoosh_pcm: np.ndarray | None = None
        self._low_cursor = 0
        self._high_cursor = 0
        self._whoosh_cursor = 0
        self._whoosh_left = 0

    def start(self) -> None:
        """Open the mixer and start both loops at silence. Failure stays quiet."""
        self._load_clips()
        try:
            import pygame

            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=SAMPLE_RATE, size=-16, channels=2)
            pygame.mixer.set_num_channels(3)
            folder = _sound_dir()
            low = pygame.mixer.Sound(str(folder / "airflow_loop.wav"))
            high = pygame.mixer.Sound(str(folder / "airflow_loop_high.wav"))
            whoosh = pygame.mixer.Sound(str(folder / "launch_whoosh.wav"))
            low_channel = pygame.mixer.Channel(0)
            high_channel = pygame.mixer.Channel(1)
            low_channel.play(low, loops=-1)
            high_channel.play(high, loops=-1)
            low_channel.set_volume(0.0)
            high_channel.set_volume(0.0)
            self._low = low_channel
            self._high = high_channel
            self._whoosh = whoosh
            self.enabled = True
        except Exception as exc:
            log.warning("Flight audio is off: %s", exc)
            self.enabled = False

    def play_whoosh(self) -> None:
        """Play the launch one-shot. A mute or a dead mixer skips it."""
        if self.muted or self._whoosh_pcm is None:
            self._whoosh_left = 0
        else:
            self._whoosh_cursor = 0
            self._whoosh_left = int(self._whoosh_pcm.shape[0])
        if not self.enabled or self.muted or self._whoosh is None:
            return
        try:
            import pygame

            channel = pygame.mixer.Channel(2)
            channel.set_volume(self.master)
            channel.play(self._whoosh)
        except Exception as exc:
            log.warning("Launch whoosh did not play: %s", exc)

    def freeze(self) -> None:
        """Hold every channel on its current sample."""
        self.frozen = True
        if not self.enabled:
            return
        try:
            import pygame

            pygame.mixer.pause()
        except Exception as exc:
            log.warning("Flight audio did not pause: %s", exc)

    def resume(self) -> None:
        """Continue channels from the sample freeze held."""
        self.frozen = False
        if not self.enabled:
            return
        try:
            import pygame

            pygame.mixer.unpause()
        except Exception as exc:
            log.warning("Flight audio did not resume: %s", exc)

    def render(self, n_samples: int) -> np.ndarray:
        """Stereo int16 for this many samples.

        A freeze returns silence and leaves the clip cursors where they are.
        """
        count = int(n_samples)
        if count <= 0:
            return np.zeros((0, 2), dtype=np.int16)
        if self.frozen or self._low_pcm is None or self._high_pcm is None:
            return np.zeros((count, 2), dtype=np.int16)
        mix = np.zeros(count, dtype=np.float32)
        mix += _take_loop(self._low_pcm, self._low_cursor, count) * self._low_vol
        mix += _take_loop(self._high_pcm, self._high_cursor, count) * self._high_vol
        self._low_cursor = (self._low_cursor + count) % int(self._low_pcm.shape[0])
        self._high_cursor = (self._high_cursor + count) % int(self._high_pcm.shape[0])
        if self._whoosh_left > 0 and self._whoosh_pcm is not None:
            take = min(count, self._whoosh_left)
            start = self._whoosh_cursor
            mix[:take] += self._whoosh_pcm[start : start + take] * self.master
            self._whoosh_cursor = start + take
            self._whoosh_left -= take
        return _to_stereo(mix)

    def update(self, phase: str, v_m_s: float, v_star: float, dt_s: float) -> None:
        """Aim the loops at this frame's airspeed, or fade them out off the rail."""
        if not self.enabled or self._low is None or self._high is None:
            return
        if phase == "playing":
            if self.muted:
                low_target, high_target = 0.0, 0.0
            else:
                low_target, high_target = audio_levels(v_m_s, v_star)
                low_target *= self.master
                high_target *= self.master
            tau = SLEW_FLIGHT_S
        else:
            low_target, high_target = 0.0, 0.0
            tau = SLEW_QUIET_S
        self._low_vol = _approach(self._low_vol, low_target, dt_s, tau)
        self._high_vol = _approach(self._high_vol, high_target, dt_s, tau)
        try:
            self._low.set_volume(self._low_vol)
            self._high.set_volume(self._high_vol)
        except Exception as exc:
            log.warning("Flight audio volume failed: %s", exc)
            self.enabled = False

    def toggle_mute(self) -> bool:
        self.muted = not self.muted
        return self.muted

    def _load_clips(self) -> None:
        """Read the same files the mixer plays, for the capture tap."""
        try:
            folder = _sound_dir()
            self._low_pcm = _load_mono(folder / "airflow_loop.wav")
            self._high_pcm = _load_mono(folder / "airflow_loop_high.wav")
            self._whoosh_pcm = _load_mono(folder / "launch_whoosh.wav")
        except Exception as exc:
            log.warning("Flight audio clips did not load: %s", exc)
            self._low_pcm = None
            self._high_pcm = None
            self._whoosh_pcm = None


def _load_mono(path: Path) -> np.ndarray:
    """Float samples in [-1, 1]. Stereo files collapse to one channel."""
    with wave.open(str(path)) as handle:
        channels = handle.getnchannels()
        frames = handle.readframes(handle.getnframes())
    samples = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
    if channels > 1:
        samples = samples.reshape(-1, channels).mean(axis=1)
    return np.ascontiguousarray(samples)


def _take_loop(clip: np.ndarray, cursor: int, count: int) -> np.ndarray:
    length = int(clip.shape[0])
    if length <= 0 or count <= 0:
        return np.zeros(count, dtype=np.float32)
    start = cursor % length
    if start + count <= length:
        return clip[start : start + count]
    out = np.empty(count, dtype=np.float32)
    filled = 0
    index = start
    while filled < count:
        take = min(length - index, count - filled)
        out[filled : filled + take] = clip[index : index + take]
        filled += take
        index = 0
    return out


def _to_stereo(mono: np.ndarray) -> np.ndarray:
    clipped = np.clip(mono, -1.0, 1.0)
    channel = (clipped * 32767.0).astype(np.int16)
    return np.column_stack((channel, channel))


def _approach(current: float, target: float, dt_s: float, tau_s: float) -> float:
    if tau_s <= 0.0 or dt_s <= 0.0:
        return target
    step = min(1.0, dt_s / tau_s)
    return current + (target - current) * step
