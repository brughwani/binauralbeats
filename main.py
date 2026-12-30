#!/usr/bin/env python3
"""
==============================================================================
24/7 Binaural Beats & Ambient Generative Live Stream for YouTube
==============================================================================
Generates real-time stereo binaural beats, procedural ambient music pads,
algorithmic bells, and organic rain textures, muxed with aesthetic visualizer
frames and streamed 24/7 to YouTube Live.
"""

import os
import sys
import time
import signal
import logging
import argparse
import yaml
from pathlib import Path

# Add project root to path
ROOT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT_DIR))

from audio.mixer import AudioEngine
from audio.binaural import BRAINWAVE_PRESETS
from visuals.visualizer import VisualEngine
from streamer.ffmpeg_streamer import FFmpegStreamer, get_ffmpeg_executable
from streamer.reconnect import StreamSupervisor

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("main")


def load_env_file(filepath: Path):
    """Loads simple KEY=VALUE pairs from .env if present."""
    if not filepath.exists():
        return
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip().strip("'\"")
                if k not in os.environ:
                    os.environ[k] = v
    except Exception as e:
        logger.warning(f"Could not read .env file: {e}")


def load_config(config_path: Path) -> dict:
    load_env_file(ROOT_DIR / ".env")
    if not config_path.exists():
        logger.error(f"Config file not found at {config_path}")
        sys.exit(1)

    with open(config_path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f) or {}

    # Override with environment variables if present
    env_key = os.environ.get("YOUTUBE_STREAM_KEY")
    if env_key:
        config.setdefault("youtube", {})["stream_key"] = env_key

    env_rtmp = os.environ.get("RTMP_URL")
    if env_rtmp:
        config.setdefault("youtube", {})["rtmp_url"] = env_rtmp

    return config


def run_stream(args):
    config_path = Path(args.config)
    config = load_config(config_path)

    # Command line overrides
    preset_key = (args.preset or config.get("audio", {}).get("preset", "alpha")).lower()
    if preset_key not in BRAINWAVE_PRESETS:
        logger.warning(f"Unknown preset '{preset_key}', falling back to 'alpha'.")
        preset_key = "alpha"

    preset_data = BRAINWAVE_PRESETS[preset_key]
    carrier_hz = float(args.carrier or config.get("audio", {}).get("carrier_hz", preset_data["default_carrier"]))
    beat_hz = float(args.beat or config.get("audio", {}).get("beat_hz", preset_data["default_beat"]))

    # Update config with active values
    config.setdefault("audio", {})["preset"] = preset_key
    config["audio"]["carrier_hz"] = carrier_hz
    config["audio"]["beat_hz"] = beat_hz

    sample_rate = config["audio"].get("sample_rate", 48000)
    fps = config.get("video", {}).get("fps", 30)
    samples_per_frame = int(sample_rate / fps)

    # Determine mode and target
    mode = args.mode
    is_file_mode = (mode == "test-file")

    if is_file_mode:
        target_output = args.output or str(ROOT_DIR / "test_stream.mp4")
        logger.info(f"==> RUNNING IN TEST-FILE MODE: generating {args.duration}s to '{target_output}'")
    else:
        stream_key = (args.stream_key or config.get("youtube", {}).get("stream_key", "")).strip()
        if stream_key.startswith("{#") and stream_key.endswith("}"):
            stream_key = ""
        if stream_key.startswith(("rtmp://", "rtmps://")):
            logger.warning("YOUTUBE_STREAM_KEY includes an RTMP URL; extracting only the trailing stream key.")
            stream_key = stream_key.rstrip("/").rsplit("/", 1)[-1]
        if not stream_key:
            logger.error(
                "\n"
                "===================================================================\n"
                "ERROR: YouTube Stream Key is required for live streaming!\n"
                "Provide it via --stream-key YOUR_KEY or set YOUTUBE_STREAM_KEY in .env\n"
                "To test locally without broadcasting, run:\n"
                "  python main.py --mode test-file\n"
                "===================================================================\n"
            )
            sys.exit(1)

        rtmp_base = config.get("youtube", {}).get("rtmp_url", "rtmp://a.rtmp.youtube.com/live2").rstrip("/")
        target_output = f"{rtmp_base}/{stream_key}"
        logger.info(f"==> RUNNING IN 24/7 YOUTUBE LIVE MODE: broadcasting to {rtmp_base}/...")

    logger.info(f"Initializing Audio Engine ({sample_rate} Hz, {carrier_hz} Hz Carrier, {beat_hz} Hz {preset_key.upper()} Beat)")
    audio_engine = AudioEngine(config)
    audio_engine.set_frequencies(carrier_hz, beat_hz)

    logger.info(f"Initializing Visual Engine ({config.get('video', {}).get('width')}x{config.get('video', {}).get('height')} @ {fps} fps)")
    visual_engine = VisualEngine(config)

    supervisor = StreamSupervisor(
        max_retries=config.get("streaming", {}).get("max_reconnect_attempts", 100)
    )

    # Streamer handle
    streamer: FFmpegStreamer | None = None
    frames_since_connect = 0
    startup_failures = 0

    def init_streamer():
        nonlocal streamer, frames_since_connect
        if streamer:
            streamer.close()
        frames_since_connect = 0
        streamer = FFmpegStreamer(config, target_output, is_file=is_file_mode)

    init_streamer()

    # Graceful shutdown handler
    running = True

    def sig_handler(sig, frame):
        nonlocal running
        logger.info("Received termination signal. Shutting down gracefully...")
        running = False

    signal.signal(signal.SIGINT, sig_handler)
    signal.signal(signal.SIGTERM, sig_handler)

    frame_index = 0
    total_frames = int(args.duration * fps) if is_file_mode else None
    frame_interval = 1.0 / fps
    start_time = time.time()

    logger.info("Stream started! Press Ctrl+C to terminate.")

    try:
        while running:
            loop_start = time.time()

            if total_frames and frame_index >= total_frames:
                logger.info(f"Completed {args.duration}s test rendering ({total_frames} frames).")
                break

            # 1. Synthesize audio chunk
            _, pcm_bytes = audio_engine.generate_chunk(samples_per_frame)
            waveform, spectrum = audio_engine.get_visualization_data()

            # 2. Render visual frame
            rgb_bytes = visual_engine.render_frame(
                frame_idx=frame_index,
                preset_key=preset_key,
                carrier_hz=carrier_hz,
                beat_hz=beat_hz,
                waveform=waveform,
                spectrum_bars=spectrum,
            )

            # 3. Push to FFmpeg pipe
            try:
                if streamer and streamer.is_alive():
                    streamer.write_chunk(rgb_bytes, pcm_bytes)
                    frames_since_connect += 1
                    if not is_file_mode and frames_since_connect == fps * 15:
                        startup_failures = 0
                        supervisor.reset()
                else:
                    raise BrokenPipeError("FFmpeg process terminated unexpectedly.")
            except (BrokenPipeError, OSError) as e:
                if is_file_mode:
                    logger.error(f"FFmpeg pipeline error during file write: {e}")
                    break
                else:
                    if frames_since_connect < fps * 5:
                        startup_failures += 1
                        if startup_failures >= 5:
                            logger.error(
                                "FFmpeg failed to establish a stream 5 times in a row. "
                                "Verify your YOUTUBE_STREAM_KEY secret (key only, no whitespace or rtmp:// prefix) "
                                "and confirm your stream is active/enabled in YouTube Studio -> Go Live."
                            )
                            sys.exit(1)
                    logger.warning(f"Pipe write failed ({e}). Triggering supervisor reconnect...")
                    supervisor.handle_disconnect(init_streamer)

            frame_index += 1

            # Log periodic status
            if frame_index % (fps * 30) == 0:  # Every 30 seconds
                elapsed = time.time() - start_time
                avg_fps = frame_index / elapsed if elapsed > 0 else 0
                logger.info(
                    f"Status: {frame_index} frames streamed | Uptime: {int(elapsed)}s | Avg: {avg_fps:.1f} fps"
                )

            # Real-time pacing (only when streaming live, not for fast file export)
            if not is_file_mode:
                elapsed_in_frame = time.time() - loop_start
                sleep_needed = frame_interval - elapsed_in_frame
                if sleep_needed > 0:
                    time.sleep(sleep_needed)

    finally:
        if streamer:
            logger.info("Closing FFmpeg streaming session...")
            streamer.close()
        logger.info("Stream pipeline safely stopped.")


def main():
    parser = argparse.ArgumentParser(
        description="24/7 Binaural Beats & Ambient Generative Live Stream for YouTube"
    )
    parser.add_argument(
        "--mode",
        choices=["youtube", "test-file"],
        default="youtube",
        help="Streaming mode: 'youtube' (live 24/7 broadcast) or 'test-file' (local MP4 file export)",
    )
    parser.add_argument(
        "--config",
        default=str(ROOT_DIR / "config.yaml"),
        help="Path to configuration YAML file",
    )
    parser.add_argument(
        "--stream-key",
        help="YouTube Live Stream Key (overrides config and .env)",
    )
    parser.add_argument(
        "--preset",
        choices=["delta", "theta", "alpha", "beta", "gamma"],
        help="Brainwave state preset to play",
    )
    parser.add_argument(
        "--carrier",
        type=float,
        help="Carrier frequency in Hz (e.g. 432, 528)",
    )
    parser.add_argument(
        "--beat",
        type=float,
        help="Binaural beat frequency in Hz (e.g. 10.0 for Alpha, 6.0 for Theta)",
    )
    parser.add_argument(
        "--duration",
        type=float,
        default=15.0,
        help="Duration in seconds when running in 'test-file' mode (default: 15s)",
    )
    parser.add_argument(
        "--output",
        help="Target MP4 file path when in 'test-file' mode (default: test_stream.mp4)",
    )

    args = parser.parse_args()
    run_stream(args)


if __name__ == "__main__":
    main()
