"""Record the flight-lab window, its own sound, and the microphone.

Frames come from the pygame surface, never from the desktop. Simulator audio
is the PCM tap in FlightAudio. The microphone is mixed in when a device opens.
"""

from __future__ import annotations

import logging
import os
import subprocess
import threading
import time
from pathlib import Path

import numpy as np

from paper_airplane.app.audio import CAPTURE_FPS, SAMPLE_RATE, SAMPLES_PER_FRAME

log = logging.getLogger(__name__)

MIC_NOTE = "Microphone is off. Recording the simulator sound."
_NO_WINDOW = 0x08000000


class WindowCapture:
    """One mp4 of the simulator. stop() is safe to call more than once."""

    def __init__(self) -> None:
        self.active = False
        self.note = ""
        self._proc: subprocess.Popen[bytes] | None = None
        self._ffmpeg = ""
        self._video_path: Path | None = None
        self._final_path: Path | None = None
        self._width = 0
        self._height = 0
        self._frames = 0
        self._sim: list[np.ndarray] = []
        self._mic: list[np.ndarray] = []
        self._mic_lock = threading.Lock()
        self._stream = None

    def toggle(self, width: int, height: int) -> bool:
        """Start, or finish the file. Returns whether recording is now on."""
        if self.active:
            self.stop()
            return False
        return self.start(width, height)

    def start(
        self,
        width: int,
        height: int,
        *,
        microphone: bool = True,
        directory: Path | None = None,
    ) -> bool:
        """Open ffmpeg and, unless disabled, the default microphone."""
        if self.active:
            return True
        try:
            import imageio_ffmpeg

            exe = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception as exc:
            self.note = "Recording is off: ffmpeg is missing."
            log.warning("Capture did not start: %s", exc)
            return False
        even_w = int(width) - int(width) % 2
        even_h = int(height) - int(height) % 2
        if even_w <= 0 or even_h <= 0:
            self.note = "Recording is off: the window is too small."
            return False
        folder = directory if directory is not None else _output_dir()
        folder.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        self._final_path = folder / f"capture_{stamp}.mp4"
        self._video_path = folder / f"capture_{stamp}.video.mp4"
        command = [
            exe,
            "-y",
            "-loglevel",
            "error",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            f"{even_w}x{even_h}",
            "-r",
            "60",
            "-i",
            "pipe:0",
            "-an",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-preset",
            "veryfast",
            "-crf",
            "20",
            str(self._video_path),
        ]
        try:
            self._proc = _popen(
                command,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except Exception as exc:
            self.note = "Recording is off: ffmpeg did not start."
            log.warning("Capture ffmpeg did not start: %s", exc)
            self._proc = None
            return False
        self._ffmpeg = exe
        self._width = even_w
        self._height = even_h
        self._frames = 0
        self._sim = []
        self._mic = []
        self.note = ""
        self._clock = 0.0
        self.active = True
        if microphone:
            self._open_mic()
        return True

    def write_frame(self, frame: np.ndarray, pcm: np.ndarray) -> None:
        """Append one RGB frame and one 60 Hz block of stereo int16 audio."""
        if not self.active or self._proc is None or self._proc.stdin is None:
            return
        image = np.ascontiguousarray(frame[: self._height, : self._width, :3], dtype=np.uint8)
        try:
            self._proc.stdin.write(image.tobytes())
        except (BrokenPipeError, OSError) as exc:
            log.warning("Capture video pipe closed: %s", exc)
            self.active = False
            return
        self._frames += 1
        self._clock += 1.0 / CAPTURE_FPS
        self._sim.append(_fit_audio(pcm))

    def write_realtime(self, frame: np.ndarray, render, dt_s: float) -> None:
        """Keep recording for the real elapsed time, repeating this picture.

        Flight audio is whatever ``render`` returns. During a pause that is
        silence, while the microphone stream stays open for the explanation.
        """
        if not self.active or self._proc is None or self._proc.stdin is None:
            return
        self._clock += max(0.0, float(dt_s))
        repeats = int(round(self._clock * CAPTURE_FPS)) - self._frames
        if repeats <= 0:
            return
        image = np.ascontiguousarray(frame[: self._height, : self._width, :3], dtype=np.uint8)
        blob = image.tobytes()
        pcm = _fit_block(render(repeats * SAMPLES_PER_FRAME), repeats * SAMPLES_PER_FRAME)
        try:
            for _ in range(repeats):
                self._proc.stdin.write(blob)
        except (BrokenPipeError, OSError) as exc:
            log.warning("Capture video pipe closed: %s", exc)
            self.active = False
            return
        self._frames += repeats
        self._sim.append(pcm)

    def write_surface_realtime(self, screen: object, render, dt_s: float) -> None:
        """Record the simulator surface for this slice of real time."""
        import pygame

        raw = pygame.surfarray.array3d(screen)
        self.write_realtime(np.transpose(raw, (1, 0, 2)), render, dt_s)

    def write_surface(self, screen: object, pcm: np.ndarray) -> None:
        """Read a pygame surface. The desktop is never sampled."""
        import pygame

        raw = pygame.surfarray.array3d(screen)
        frame = np.transpose(raw, (1, 0, 2))
        self.write_frame(frame, pcm)

    def stop(self) -> Path | None:
        """Close the encoder and mix microphone audio into the mp4."""
        was_running = self.active or self._proc is not None
        self.active = False
        mic = self._take_mic()
        proc = self._proc
        self._proc = None
        video_path = self._video_path
        final_path = self._final_path
        frames = self._frames
        sim_parts = self._sim
        self._sim = []
        self._frames = 0
        if proc is not None and proc.stdin is not None:
            try:
                proc.stdin.close()
            except OSError:
                pass
            try:
                proc.wait(timeout=60)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=10)
        if not was_running or frames <= 0 or video_path is None or final_path is None:
            _remove(video_path)
            self._video_path = None
            return None
        if not video_path.exists():
            return None
        sim = np.concatenate(sim_parts) if sim_parts else np.zeros((0, 2), dtype=np.int16)
        mixed = mix_pcm(sim, mic)
        raw_path = video_path.with_suffix(".s16le")
        raw_path.write_bytes(mixed.tobytes())
        command = [
            self._ffmpeg,
            "-y",
            "-loglevel",
            "error",
            "-i",
            str(video_path),
            "-f",
            "s16le",
            "-ar",
            str(SAMPLE_RATE),
            "-ac",
            "2",
            "-i",
            str(raw_path),
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "160k",
            "-shortest",
            str(final_path),
        ]
        _run(command)
        _remove(raw_path)
        _remove(video_path)
        self._video_path = None
        if final_path.exists() and final_path.stat().st_size > 0:
            return final_path
        return None

    def _open_mic(self) -> None:
        try:
            import sounddevice as sd

            def _callback(indata: np.ndarray, frames: int, time_info: object, status: object) -> None:
                del frames, time_info
                if status:
                    log.warning("Microphone status: %s", status)
                with self._mic_lock:
                    self._mic.append(np.array(indata, dtype=np.float32, copy=True))

            stream = sd.InputStream(
                samplerate=SAMPLE_RATE,
                channels=1,
                dtype="float32",
                callback=_callback,
            )
            stream.start()
            self._stream = stream
        except Exception as exc:
            self.note = MIC_NOTE
            self._stream = None
            log.warning("Microphone is off: %s", exc)

    def _take_mic(self) -> np.ndarray | None:
        stream = self._stream
        self._stream = None
        if stream is not None:
            try:
                stream.stop()
                stream.close()
            except Exception as exc:
                log.warning("Microphone did not close: %s", exc)
        with self._mic_lock:
            chunks = self._mic
            self._mic = []
        if not chunks:
            return None
        return np.concatenate(chunks, axis=0)


def mix_pcm(sim: np.ndarray, mic: np.ndarray | None) -> np.ndarray:
    """Add microphone samples onto the simulator track. Missing mic is unchanged."""
    sim_f = np.asarray(sim, dtype=np.float32)
    if sim_f.ndim == 1:
        sim_f = np.column_stack((sim_f, sim_f))
    sim_f = sim_f[:, :2] / 32768.0
    if mic is None or len(mic) == 0:
        mixed = sim_f
    else:
        voice = np.asarray(mic, dtype=np.float32)
        if voice.ndim == 2:
            voice = voice.mean(axis=1)
        voice = voice.reshape(-1)
        if voice.shape[0] < sim_f.shape[0]:
            voice = np.pad(voice, (0, sim_f.shape[0] - voice.shape[0]))
        else:
            voice = voice[: sim_f.shape[0]]
        mixed = sim_f + np.column_stack((voice, voice)) * 0.9
    clipped = np.clip(mixed, -1.0, 1.0)
    return (clipped * 32767.0).astype(np.int16)


def _fit_block(pcm: np.ndarray, count: int) -> np.ndarray:
    audio = np.asarray(pcm, dtype=np.int16)
    if audio.ndim == 1:
        audio = np.column_stack((audio, audio))
    fitted = np.zeros((count, 2), dtype=np.int16)
    take = min(count, int(audio.shape[0]))
    if take > 0:
        fitted[:take] = audio[:take, :2]
    return fitted


def _fit_audio(pcm: np.ndarray) -> np.ndarray:
    return _fit_block(pcm, SAMPLES_PER_FRAME)


def _popen(command: list[str], **kwargs: object) -> subprocess.Popen[bytes]:
    if os.name == "nt":
        kwargs["creationflags"] = _NO_WINDOW
    return subprocess.Popen(command, **kwargs)  # type: ignore[arg-type]


def _run(command: list[str]) -> None:
    flags = {"creationflags": _NO_WINDOW} if os.name == "nt" else {}
    subprocess.run(
        command,
        check=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        **flags,
    )


def _output_dir() -> Path:
    return Path(__file__).resolve().parents[3] / "outputs"


def _remove(path: Path | None) -> None:
    if path is None or not path.exists():
        return
    try:
        path.unlink()
    except OSError as exc:
        log.warning("Could not remove %s: %s", path, exc)
