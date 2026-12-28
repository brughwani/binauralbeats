import os
import queue
import shutil
import subprocess
import threading
import logging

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
    Uses pipe:0 (stdin) for video frames and pipe:3 for audio PCM samples on a dedicated
    writer thread to prevent OS pipe buffer deadlocks.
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
        self.audio_pipe_w: int | None = None
        self.log_file = None

        self._audio_queue: queue.Queue[bytes | None] = queue.Queue(maxsize=60)
        self._audio_thread: threading.Thread | None = None
        self._pipe_error: Exception | None = None

        self._start_ffmpeg()

    # def _audio_writer_loop(self):
    #     """Background thread draining audio chunks into pipe:3."""
    #     try:
    #         while True:
    #             chunk = self._audio_queue.get()
    #             if chunk is None:
    #                 break
    #             if self.audio_pipe_w is not None:
    #                 os.write(self.audio_pipe_w, chunk)
    #     except Exception as e:
    #         self._pipe_error = e

    # def _start_ffmpeg(self):
    #     audio_r, audio_w = os.pipe()
    #     self.audio_pipe_w = audio_w
    #     self._pipe_error = None
    #     self._audio_queue = queue.Queue(maxsize=60)

    #     cmd = [
    #         self.ffmpeg_bin,
    #         "-y",
    #         # Input 0: Raw video from stdin (pipe:0)
    #         "-f", "rawvideo",
    #         "-vcodec", "rawvideo",
    #         "-pix_fmt", "rgb24",
    #         "-s", f"{self.width}x{self.height}",
    #         "-r", str(self.fps),
    #         "-i", "pipe:0",
    #         # Input 1: Raw PCM stereo audio from pipe:3
    #         "-f", "s16le",
    #         "-ar", str(self.sample_rate),
    #         "-ac", "2",
    #         "-i", "pipe:3",
    #         # Video encoding
    #         "-c:v", "libx264",
    #         "-preset", self.preset,
    #         "-pix_fmt", "yuv420p",
    #         # Audio encoding
    #         "-c:a", "aac",
    #         "-b:a", self.a_bitrate,
    #         "-ar", str(self.sample_rate),
    #     ]

    #     if self.is_file:
    #         cmd.extend([
    #             "-crf", "22",
    #             "-movflags", "+faststart",
    #             self.output_target,
    #         ])
    #     else:
    #         cmd.extend([
    #             "-b:v", self.v_bitrate,
    #             "-maxrate", self.v_bitrate,
    #             "-bufsize", "5000k",
    #             "-g", str(self.gop),
    #             "-f", "flv",
    #             "-flvflags", "no_duration_filesize",
    #             self.output_target,
    #         ])

    #     logger.info(f"Launching FFmpeg: {self.ffmpeg_bin} -> {self.output_target}")

    #     log_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ffmpeg.log")
    #     self.log_file = open(log_path, "wb")

    #     self.process = subprocess.Popen(
    #         cmd,
    #         stdin=subprocess.PIPE,
    #         pass_fds=[audio_r],
    #         stdout=subprocess.DEVNULL,
    #         stderr=self.log_file,
    #     )

    #     os.close(audio_r)

    #     self._audio_thread = threading.Thread(target=self._audio_writer_loop, daemon=True)
    #     self._audio_thread.start()

    # def write_chunk(self, video_bytes: bytes, audio_bytes: bytes):
    #     """Pushes one frame of video and one frame's worth of audio without pipe deadlock."""
    #     if self._pipe_error:
    #         raise BrokenPipeError(f"Audio pipe error: {self._pipe_error}")
    #     if not self.is_alive():
    #         raise BrokenPipeError("FFmpeg process is not running.")

    #     # Enqueue audio first so FFmpeg always has matching audio ready while reading video
    #     self._audio_queue.put(audio_bytes)
    #     self.process.stdin.write(video_bytes)
    #     self.process.stdin.flush()

    # def is_alive(self) -> bool:
    #     if self.process is None:
    #         return False
    #     return self.process.poll() is None
    def _audio_writer_loop(self):
        """Background thread draining audio chunks into the audio pipe."""
        try:
            while True:
                chunk = self._audio_queue.get()
                if chunk is None:
                    break
                if self.audio_pipe_w is not None:
                    self.audio_pipe_w.write(chunk)
                    self.audio_pipe_w.flush()
        except Exception as e:
            self._pipe_error = e

    def _start_ffmpeg(self):
        audio_r, audio_w = os.pipe()
        self.audio_pipe_w = os.fdopen(audio_w, "wb")
        self._pipe_error = None
        self._audio_queue = queue.Queue(maxsize=60)

        cmd = [
            self.ffmpeg_bin,
            "-y",
            # Input 0: Raw video from stdin (pipe:0)
            "-f", "rawvideo",
            "-vcodec", "rawvideo",
            "-pix_fmt", "rgb24",
            "-s", f"{self.width}x{self.height}",
            "-r", str(self.fps),
            "-i", "pipe:0",
            # Input 1: Raw PCM stereo audio from the actual audio_r FD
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

        logger.info(f"Launching FFmpeg: {self.ffmpeg_bin} -> {self.output_target}")

        self.process = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            pass_fds=[audio_r],
            stdout=subprocess.DEVNULL,
            stderr=None,  # Print FFmpeg output directly to GitHub Actions logs
        )

        os.close(audio_r)

        self._audio_thread = threading.Thread(target=self._audio_writer_loop, daemon=True)
        self._audio_thread.start()
    def close(self):
        """Cleanly terminates the streaming process, flushes buffers, and closes pipes."""
        # Signal audio thread to drain and exit
        try:
            self._audio_queue.put(None, timeout=2)
        except Exception:
            pass

        if self._audio_thread and self._audio_thread.is_alive():
            self._audio_thread.join(timeout=5)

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
