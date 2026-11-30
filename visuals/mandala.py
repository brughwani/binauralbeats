import math
from PIL import Image, ImageDraw


class SacredGeometryVisualizer:
    """
    Renders an ethereal, breathing sacred geometry mandala.
    Pulsates in size and rotation speed synced to the binaural beat frequency.
    """

    def __init__(self, cx: int, cy: int, base_radius: int = 220):
        self.cx = cx
        self.cy = cy
        self.base_radius = base_radius
        self.rotation_angle = 0.0

    def render(self, draw: ImageDraw.ImageDraw, beat_hz: float, t_sec: float, color_rgb: tuple[int, int, int]):
        # Rotate slowly over time
        self.rotation_angle = (t_sec * 0.15) % (2 * math.pi)

        # Pulse breathing envelope synced to beat frequency
        pulse = 0.94 + 0.06 * math.sin(2.0 * math.pi * beat_hz * t_sec)
        r = self.base_radius * pulse

        r_int, g_int, b_int = color_rgb

        # Draw concentric harmonic circles
        radii = [r * 0.35, r * 0.65, r * 1.0, r * 1.25]
        alphas = [140, 100, 70, 35]

        for rad, a in zip(radii, alphas):
            bbox = [self.cx - rad, self.cy - rad, self.cx + rad, self.cy + rad]
            c = (r_int, g_int, b_int, a)
            draw.ellipse(bbox, outline=c, width=2)

        # Draw Flower of Life / Seed of Life petal rings
        num_petals = 8
        petal_r = r * 0.60
        for i in range(num_petals):
            angle = self.rotation_angle + (i * (2 * math.pi / num_petals))
            px = self.cx + petal_r * math.cos(angle)
            py = self.cy + petal_r * math.sin(angle)
            bbox = [px - petal_r, py - petal_r, px + petal_r, py + petal_r]
            draw.ellipse(bbox, outline=(r_int, g_int, b_int, 45), width=1)

        # Counter-rotating outer star polygon
        num_points = 12
        star_points = []
        for i in range(num_points):
            angle = -self.rotation_angle * 0.75 + (i * (2 * math.pi / num_points))
            point_r = (r * 1.15) if (i % 2 == 0) else (r * 0.90)
            sx = self.cx + point_r * math.cos(angle)
            sy = self.cy + point_r * math.sin(angle)
            star_points.append((sx, sy))

        if len(star_points) >= 3:
            draw.polygon(star_points, outline=(r_int, g_int, b_int, 55), width=1)

        # Glowing central core
        core_r = 14 * pulse
        draw.ellipse([self.cx - core_r, self.cy - core_r, self.cx + core_r, self.cy + core_r], fill=(255, 255, 255, 200))
