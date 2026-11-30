import math
import random
import time
import numpy as np
from PIL import Image, ImageDraw

from .mandala import SacredGeometryVisualizer
from .spectrum import SpectrumVisualizer
from .overlay import StreamOverlayHUD
from audio.binaural import BRAINWAVE_PRESETS


class VisualEngine:
    """
    Real-time aesthetic video frame compositor.
    Generates high-definition frames with animated starfields, sacred geometry,
    live audio spectrum, and stream telemetry.
    """

    def __init__(self, config: dict):
        vid_cfg = config.get("video", {})
        self.width = vid_cfg.get("width", 1920)
        self.height = vid_cfg.get("height", 1080)
        self.fps = vid_cfg.get("fps", 30)

        self.cx = self.width // 2
        self.cy = self.height // 2

        # Sub-renderers
        self.mandala = SacredGeometryVisualizer(self.cx, self.cy - 20, base_radius=int(self.height * 0.22))
        self.spectrum = SpectrumVisualizer(self.width, self.height)
        self.hud = StreamOverlayHUD(self.width, self.height)

        # Pre-generate drifting stars for smooth cosmic motion
        self.num_stars = 120
        self.stars = [
            {
                "x": random.uniform(0, self.width),
                "y": random.uniform(0, self.height),
                "speed": random.uniform(0.15, 0.75),
                "size": random.uniform(1.0, 2.5),
                "brightness": random.uniform(80, 220),
            }
            for _ in range(self.num_stars)
        ]

        # Pre-render static base gradient background for blazing fast rendering
        self.base_background = self._generate_cosmic_gradient()

    def _generate_cosmic_gradient(self) -> Image.Image:
        """Generates a deep cosmic radial background vignette."""
        img = Image.new("RGBA", (self.width, self.height), (7, 10, 18, 255))
        draw = ImageDraw.Draw(img)

        # Draw deep subtle concentric radial glows
        max_r = math.sqrt((self.width / 2) ** 2 + (self.height / 2) ** 2)
        steps = 16
        for step in range(steps, 0, -1):
            r = max_r * (step / steps)
            # Deep indigo / twilight violet core
            alpha = int(22 * (1.0 - (step / steps)))
            bbox = [self.cx - r, self.cy - r, self.cx + r, self.cy + r]
            draw.ellipse(bbox, fill=(20, 15, 45, alpha))

        return img

    def render_frame(
        self,
        frame_idx: int,
        preset_key: str,
        carrier_hz: float,
        beat_hz: float,
        waveform: np.ndarray,
        spectrum_bars: np.ndarray,
    ) -> bytes:
        """
        Renders a single frame and returns raw RGB bytes (width * height * 3).
        """
        t_sec = frame_idx / float(self.fps)
        preset_info = BRAINWAVE_PRESETS.get(preset_key.lower(), BRAINWAVE_PRESETS["alpha"])
        accent_color = preset_info.get("color", (60, 220, 180))

        # Copy pre-rendered cosmic background
        frame = self.base_background.copy()
        draw = ImageDraw.Draw(frame, "RGBA")

        # 1. Update and draw drifting background stars
        for star in self.stars:
            star["y"] -= star["speed"]
            if star["y"] < 0:
                star["y"] = self.height
                star["x"] = random.uniform(0, self.width)
            sx = star["x"]
            sy = star["y"]
            sz = star["size"]
            b = int(star["brightness"])
            draw.ellipse([sx, sy, sx + sz, sy + sz], fill=(220, 230, 255, b))

        # 2. Draw real-time audio waveform oscilloscope line
        self.spectrum.render_waveform(draw, waveform, self.cy - 20, accent_color)

        # 3. Draw pulsating sacred geometry mandala in center
        self.mandala.render(draw, beat_hz, t_sec, accent_color)

        # 4. Draw bottom audio frequency spectrum bars
        self.spectrum.render_bars(draw, spectrum_bars, accent_color)

        # 5. Draw stream HUD and telemetry overlay
        self.hud.render(draw, preset_info, carrier_hz, beat_hz, accent_color)

        # Convert RGBA image to raw RGB bytes for FFmpeg stdin
        rgb_frame = frame.convert("RGB")
        return rgb_frame.tobytes()
