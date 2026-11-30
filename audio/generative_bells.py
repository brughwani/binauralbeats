import math
import random
import numpy as np

# Gentle pentatonic scale offsets (kept within a single warm octave + 5th)
PENTATONIC_SCALE = [0, 2, 4, 7, 9, 12, 14, 16]

# Warm felt-harp / soft singing-bowl harmonics (NO harsh high metallic clang overtones!)
WARM_OVERTONES = [
    (1.000, 1.00, 1.0),    # Pure warm fundamental
    (2.000, 0.16, 1.8),    # Soft octave warmth, decays faster
    (3.000, 0.04, 2.8),    # Barely-there 12th, decays quickly
]


class ActiveChime:
    """A soft, blooming ambient swell / felt-chime note with gentle attack and long decay."""

    def __init__(self, sample_rate: int, root_hz: float, semitone: int, pan: float):
        self.sample_rate = sample_rate
        self.base_freq = root_hz * (2.0 ** (semitone / 12.0))
        self.pan = max(0.15, min(0.85, pan))
        self.t = 0
        self.attack_time = random.uniform(0.35, 0.70)  # Soft 350-700ms swell (zero alarm attack!)
        self.decay_time = random.uniform(7.0, 11.0)
        self.total_samples = int(self.sample_rate * self.decay_time)
        self.phases = [random.uniform(0, 2 * math.pi) for _ in WARM_OVERTONES]
        self.is_finished = False

    def render(self, num_samples: int) -> tuple[np.ndarray, np.ndarray]:
        if self.is_finished:
            zero = np.zeros(num_samples, dtype=np.float32)
            return zero, zero

        samples_to_render = min(num_samples, self.total_samples - self.t)
        if samples_to_render <= 0:
            self.is_finished = True
            zero = np.zeros(num_samples, dtype=np.float32)
            return zero, zero

        dt = 1.0 / self.sample_rate
        indices = np.arange(samples_to_render, dtype=np.float64)
        time_arr = (self.t + indices) * dt

        # Smooth cosine fade-in attack so notes bloom gently out of the pad
        attack_env = np.where(
            time_arr < self.attack_time,
            0.5 * (1.0 - np.cos(math.pi * (time_arr / self.attack_time))),
            1.0,
        )

        signal = np.zeros(samples_to_render, dtype=np.float64)
        for i, (ratio, amp, decay_mult) in enumerate(WARM_OVERTONES):
            freq = self.base_freq * ratio
            tau = self.decay_time / (3.2 * decay_mult)
            env = attack_env * np.exp(-time_arr / tau)
            dphi = 2.0 * math.pi * freq * dt
            phases = self.phases[i] + indices * dphi
            self.phases[i] = float((self.phases[i] + samples_to_render * dphi) % (2.0 * math.pi))
            signal += np.sin(phases) * (amp * env)

        self.t += samples_to_render
        if self.t >= self.total_samples:
            self.is_finished = True

        if samples_to_render < num_samples:
            signal = np.pad(signal, (0, num_samples - samples_to_render))

        left_gain = math.cos(self.pan * (math.pi / 2.0))
        right_gain = math.sin(self.pan * (math.pi / 2.0))

        return (signal * left_gain).astype(np.float32), (signal * right_gain).astype(np.float32)


class GenerativeBells:
    """
    Algorithmic soft felt-harp / singing bowl swells with stereo ambient echo tail.
    """

    def __init__(self, sample_rate: int = 48000, root_hz: float = 144.0):
        self.sample_rate = sample_rate
        self.root_hz = self._anchor_melody_root(float(root_hz))
        self.active_chimes: list[ActiveChime] = []
        # Wait 1.5s before first gentle note so pad establishes first
        self.samples_until_next_strike = int(sample_rate * 1.5)

        # Stereo ambient delay buffer (0.65s left, 0.95s right) for spacious reverb feel
        self.delay_len_l = int(sample_rate * 0.65)
        self.delay_len_r = int(sample_rate * 0.95)
        self.delay_buf_l = np.zeros(self.delay_len_l, dtype=np.float32)
        self.delay_buf_r = np.zeros(self.delay_len_r, dtype=np.float32)
        self.delay_pos_l = 0
        self.delay_pos_r = 0

    def _anchor_melody_root(self, hz: float) -> float:
        """Keep melody notes in a warm, cozy mid-low range (180 - 320 Hz)."""
        while hz > 320.0:
            hz *= 0.5
        while hz < 180.0:
            hz *= 2.0
        return hz

    def set_root_hz(self, root_hz: float):
        self.root_hz = self._anchor_melody_root(float(root_hz))

    def _apply_delay_line(self, inp: np.ndarray, buf: np.ndarray, pos: int, feedback: float) -> tuple[np.ndarray, int]:
        n = len(inp)
        buf_len = len(buf)
        out = np.empty(n, dtype=np.float32)
        # Chunked circular read/write
        written = 0
        while written < n:
            take = min(n - written, buf_len - pos)
            delayed = buf[pos : pos + take]
            dry_slice = inp[written : written + take]
            out[written : written + take] = dry_slice + delayed * 0.45
            buf[pos : pos + take] = dry_slice + delayed * feedback
            pos = (pos + take) % buf_len
            written += take
        return out, pos

    def generate_chunk(self, num_samples: int) -> np.ndarray:
        self.samples_until_next_strike -= num_samples
        if self.samples_until_next_strike <= 0:
            semitone = random.choice(PENTATONIC_SCALE)
            pan = random.uniform(0.25, 0.75)
            self.active_chimes.append(ActiveChime(self.sample_rate, self.root_hz, semitone, pan))
            next_interval_sec = random.uniform(3.5, 8.5)
            self.samples_until_next_strike = int(self.sample_rate * next_interval_sec)

        left_mix = np.zeros(num_samples, dtype=np.float32)
        right_mix = np.zeros(num_samples, dtype=np.float32)

        remaining_chimes = []
        for chime in self.active_chimes:
            l, r = chime.render(num_samples)
            left_mix += l
            right_mix += r
            if not chime.is_finished:
                remaining_chimes.append(chime)
        self.active_chimes = remaining_chimes

        # Cross-fed spacious stereo delay tail
        wet_l, self.delay_pos_l = self._apply_delay_line(left_mix, self.delay_buf_l, self.delay_pos_l, 0.42)
        wet_r, self.delay_pos_r = self._apply_delay_line(right_mix, self.delay_buf_r, self.delay_pos_r, 0.45)

        stereo = np.column_stack((wet_l, wet_r)) * 0.28
        return stereo
