import os
import queue
import shutil
import subprocess
import threading
import logging
from typing import BinaryIO

try:
    import imageio_ffmpeg
except ImportError:
    imageio_ffmpeg = None

logger = logging.getLogger("streamer")


def get_ffmpeg_executable() -> str:
    """Finds system FFmpeg or falls back to bundled imageio-ffmpeg executable."""
    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return system_ffmpeg
    if imageio_ffmpeg is not None:
        return imageio_ffmpeg.get_ffmpeg_exe()
    raise RuntimeError("FFmpeg executable could not be found. Please install ffmpeg or imageio-ffmpeg.")


class FFmpegStreamer:
    """
    Subprocess manager for muxing raw RGB video and PCM audio into an RTMP stream or MP4 file.
    Uses dedicated background writer threads for both pipe:0 (video) and the audio pipe to
    prevent OS pipe buffer deadlocks during startup probing and live streaming.
    """

    def __init__(self, config: dict, output_target: str, is_file: bool = False):
        self.config = config
        self.output_target = output_target
        self.is_file = is_file

        vid_cfg = config.get("video", {})
        self.width = vid_cfg.get("width", 1280)
        self.height = vid_cfg.get("height", 720)
        self.fps = vid_cfg.get("fps", 30)

        audio_cfg = config.get("audio", {})
        self.sample_rate = audio_cfg.get("sample_rate", 48000)

        stream_cfg = config.get("streaming", {})
        self.v_bitrate = stream_cfg.get("video_bitrate", "2500k")
        self.a_bitrate = stream_cfg.get("audio_bitrate", "192k")
        self.preset = stream_cfg.get("video_preset", "veryfast")
        self.gop = stream_cfg.get("keyframe_interval", 60)

        self.ffmpeg_bin = get_ffmpeg_executable()
        self.process: subprocess.Popen | None = None
        self.audio_pipe_w: BinaryIO | None = None
        self.log_file = None

        self._video_queue: queue.Queue[bytes | None] = queue.Queue(maxsize=30)
        self._audio_queue: queue.Queue[bytes | None] = queue.Queue(maxsize=60)
        self._video_thread: threading.Thread | None = None
        self._audio_thread: threading.Thread | None = None
        self._pipe_error: Exception | None = None

        self._start_ffmpeg()

    def _pipe_writer_loop(
        self,
        chunk_queue: queue.Queue[bytes | None],
        pipe_stream: BinaryIO,
        stream_name: str,
    ):
        """Background thread draining queued media chunks into an FFmpeg input pipe."""
        try:
            while True:
                chunk = chunk_queue.get()
                if chunk is None:
                    break
                pipe_stream.write(chunk)
                pipe_stream.flush()
        except Exception as e:
            self._pipe_error = RuntimeError(f"{stream_name} pipe error: {e}")

    def _start_ffmpeg(self):
        audio_r, audio_w = os.pipe()
        self.audio_pipe_w = os.fdopen(audio_w, "wb")
        self._pipe_error = None
        self._video_queue = queue.Queue(maxsize=30)
        self._audio_queue = queue.Queue(maxsize=60)

        cmd = [
            self.ffmpeg_bin,
            "-y",
            # Input 0: Raw video from stdin (pipe:0)
            "-analyzeduration", "0",
            "-f", "rawvideo",
            "-vcodec", "rawvideo",
            "-pix_fmt", "rgb24",
            "-s", f"{self.width}x{self.height}",
            "-r", str(self.fps),
            "-i", "pipe:0",
            # Input 1: Raw PCM stereo audio from the actual audio_r FD
            "-analyzeduration", "0",
            "-probesize", "32",
            "-f", "s16le",
            "-ar", str(self.sample_rate),
            "-ac", "2",
            "-i", f"pipe:{audio_r}",
            # Video encoding
            "-c:v", "libx264",
            "-preset", self.preset,
            "-pix_fmt", "yuv420p",
            # Audio encoding
            "-c:a", "aac",
            "-b:a", self.a_bitrate,
            "-ar", str(self.sample_rate),
        ]

        if self.is_file:
            cmd.extend([
                "-crf", "22",
                "-movflags", "+faststart",
                self.output_target,
            ])
        else:
            cmd.extend([
                "-b:v", self.v_bitrate,
                "-maxrate", self.v_bitrate,
                "-bufsize", "5000k",
                "-g", str(self.gop),
                "-f", "flv",
                "-flvflags", "no_duration_filesize",
                self.output_target,
            ])

        safe_target = (
            self.output_target
            if self.is_file
            else f"{self.output_target.rsplit('/', 1)[0]}/***"
        )
        logger.info(f"Launching FFmpeg: {self.ffmpeg_bin} -> {safe_target}")

        self.process = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            pass_fds=[audio_r],
            stdout=subprocess.DEVNULL,
            stderr=None,  # Print FFmpeg output directly to GitHub Actions logs
        )

        os.close(audio_r)

        self._video_thread = threading.Thread(
            target=self._pipe_writer_loop,
            args=(self._video_queue, self.process.stdin, "video"),
            daemon=True,
        )
        self._audio_thread = threading.Thread(
            target=self._pipe_writer_loop,
            args=(self._audio_queue, self.audio_pipe_w, "audio"),
            daemon=True,
        )
        self._video_thread.start()
        self._audio_thread.start()

    def write_chunk(self, video_bytes: bytes, audio_bytes: bytes):
        """Enqueues one frame of video and audio for concurrent non-deadlocking pipe writes."""
        if self._pipe_error:
            raise BrokenPipeError(str(self._pipe_error))
        if not self.is_alive():
            raise BrokenPipeError("FFmpeg process is not running.")

        for q, data, name in (
            (self._audio_queue, audio_bytes, "audio"),
            (self._video_queue, video_bytes, "video"),
        ):
            try:
                q.put(data, timeout=5)
            except queue.Full as e:
                raise BrokenPipeError(f"FFmpeg {name} queue stalled.") from e

    def is_alive(self) -> bool:
        """Returns True while the FFmpeg subprocess is still running."""
        if self.process is None:
            return False
        return self.process.poll() is None

    def close(self):
        """Cleanly terminates the streaming process, flushes buffers, and closes pipes."""
        for q in (self._video_queue, self._audio_queue):
            try:
                q.put(None, timeout=2)
            except Exception:
                pass

        for t in (self._video_thread, self._audio_thread):
            if t and t.is_alive():
                t.join(timeout=5)

        if self.process and self.process.stdin:
            try:
                self.process.stdin.flush()
                self.process.stdin.close()
            except Exception:
                pass

        if self.audio_pipe_w is not None:
            try:
                self.audio_pipe_w.close()
            except Exception:
                pass
            self.audio_pipe_w = None

        if self.process:
            try:
                self.process.wait(timeout=15)
            except Exception:
                try:
                    self.process.terminate()
                    self.process.wait(timeout=3)
                except Exception:
                    self.process.kill()
            self.process = None

        if self.log_file:
            try:
                self.log_file.close()
            except Exception:
                pass
            self.log_file = None
