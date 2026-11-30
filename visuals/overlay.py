import time
from PIL import ImageDraw, ImageFont


class StreamOverlayHUD:
    """
    Renders on-screen telemetry, brainwave badge, carrier frequency, and live uptime.
    """

    def __init__(self, width: int, height: int):
        self.width = width
        self.height = height
        self.start_time = time.time()

        # Try to load clean system fonts (macOS, Linux/Docker, Windows), fallback to default
        font_candidates = [
            "/System/Library/Fonts/Helvetica.ttc",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            "Arial.ttf",
        ]
        self.font_large = None
        for fp in font_candidates:
            try:
                self.font_large = ImageFont.truetype(fp, 36)
                self.font_medium = ImageFont.truetype(fp, 22)
                self.font_small = ImageFont.truetype(fp, 16)
                break
            except Exception:
                continue
        if self.font_large is None:
            self.font_large = ImageFont.load_default()
            self.font_medium = ImageFont.load_default()
            self.font_small = ImageFont.load_default()

    def render(
        self,
        draw: ImageDraw.ImageDraw,
        preset_info: dict,
        carrier_hz: float,
        beat_hz: float,
        color_rgb: tuple[int, int, int],
    ):
        r, g, b = color_rgb

        # 1. Header / Stream Title
        title_text = "BINAURAL BEATS • 24/7 LIVE SOUNDSCAPE"
        draw.text((self.width // 2, 70), title_text, fill=(230, 235, 245, 240), font=self.font_large, anchor="mm")

        sub_text = preset_info.get("description", "Deep Relaxation & Healing")
        draw.text((self.width // 2, 115), sub_text, fill=(180, 190, 210, 180), font=self.font_medium, anchor="mm")

        # 2. Top-Right: LIVE indicator & Uptime
        uptime_sec = int(time.time() - self.start_time)
        hrs = uptime_sec // 3600
        mins = (uptime_sec % 3600) // 60
        secs = uptime_sec % 60
        uptime_str = f"● LIVE  {hrs:02d}:{mins:02d}:{secs:02d}"

        badge_x = self.width - 240
        badge_y = 55
        # Red pulsing recording dot indicator
        draw.ellipse([badge_x, badge_y + 4, badge_x + 12, badge_y + 16], fill=(255, 60, 60, 240))
        draw.text((badge_x + 22, badge_y + 2), f"LIVE  {hrs:02d}:{mins:02d}:{secs:02d}", fill=(240, 240, 240, 220), font=self.font_small)

        # 3. Bottom Telemetry Badges
        # Left Badge: Active Brainwave State
        band_name = preset_info.get("name", "ALPHA WAVES")
        badge_text_left = f"{band_name} • {beat_hz:.1f} Hz"
        draw.rounded_rectangle([70, self.height - 130, 380, self.height - 80], radius=8, fill=(20, 25, 38, 180), outline=(r, g, b, 140), width=1)
        draw.text((90, self.height - 117), "TARGET STATE", fill=(140, 155, 180, 180), font=self.font_small)
        draw.text((90, self.height - 98), badge_text_left, fill=(r, g, b, 240), font=self.font_medium)

        # Right Badge: Solfeggio / Carrier Frequency
        draw.rounded_rectangle([self.width - 380, self.height - 130, self.width - 70, self.height - 80], radius=8, fill=(20, 25, 38, 180), outline=(r, g, b, 140), width=1)
        draw.text((self.width - 360, self.height - 117), "CARRIER TUNING", fill=(140, 155, 180, 180), font=self.font_small)
        draw.text((self.width - 360, self.height - 98), f"Harmonic {carrier_hz:.0f} Hz", fill=(240, 240, 240, 240), font=self.font_medium)

        # 4. Center headphone advisory notice
        draw.text((self.width // 2, self.height - 45), "🎧 Headphones required for binaural beat brainwave entrainment", fill=(150, 160, 180, 160), font=self.font_small, anchor="mm")
