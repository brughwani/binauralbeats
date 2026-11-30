import math
import numpy as np
from PIL import ImageDraw


class SpectrumVisualizer:
    """
    Renders real-time audio spectrum bars and oscilloscope waveform.
    """

    def __init__(self, width: int, height: int):
        self.width = width
        self.height = height

    def render_bars(self, draw: ImageDraw.ImageDraw, spectrum_bars: np.ndarray, color_rgb: tuple[int, int, int]):
        """Renders symmetrical frequency spectrum bars at the bottom."""
        if len(spectrum_bars) == 0:
            return

        r, g, b = color_rgb
        num_bars = len(spectrum_bars)
        bar_width = (self.width * 0.70) / (num_bars * 2.0)
        gap = 3
        center_x = self.width / 2.0
        base_y = self.height - 90
        max_height = 140.0

        for i in range(num_bars):
            val = float(spectrum_bars[i])
            h = max(3.0, val * max_height)
            alpha = int(40 + min(200, val * 215))

            # Symmetrical placement (left & right from center)
            x_right = center_x + (i * (bar_width + gap))
            x_left = center_x - ((i + 1) * (bar_width + gap))

            # Right bar
            draw.rectangle([x_right, base_y - h, x_right + bar_width, base_y], fill=(r, g, b, alpha))
            # Left bar
            draw.rectangle([x_left, base_y - h, x_left + bar_width, base_y], fill=(r, g, b, alpha))

    def render_waveform(self, draw: ImageDraw.ImageDraw, waveform: np.ndarray, cy: int, color_rgb: tuple[int, int, int]):
        """Renders subtle audio oscilloscope wave across the canvas center."""
        if len(waveform) < 2:
            return

        r, g, b = color_rgb
        step = max(1, len(waveform) // 256)
        sub_samples = waveform[::step]
        n_pts = len(sub_samples)

        x_coords = np.linspace(self.width * 0.15, self.width * 0.85, n_pts)
        wave_height = 75.0
        y_coords = cy + sub_samples * wave_height

        points = list(zip(x_coords, y_coords))
        if len(points) >= 2:
            draw.line(points, fill=(r, g, b, 70), width=2)
