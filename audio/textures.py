import math
import numpy as np


class OrganicTextures:
    """
    Procedural organic ambient textures.
    Synthesizes warm ocean surf / distant rain using two-stage low-pass filtered
    brown/pink noise with slow wave swells.
    """

    def __init__(self, sample_rate: int = 48000):
        self.sample_rate = sample_rate
        self.lp1_l = 0.0
        self.lp1_r = 0.0
        self.lp2_l = 0.0
        self.lp2_r = 0.0
        self.wave_phase = 0.0

        # Two-stage leaky integrator coefficients for smooth, non-hissy ocean/rain warmth
        self._r1 = 1.0 / 1.04
        self._r2 = 1.0 / 1.06
        self._block_size = 256
        idx = np.arange(1, self._block_size + 1, dtype=np.float64)
        self._r1_pow = self._r1 ** idx
        self._r1_inv = self._r1 ** (-idx)
        self._r2_pow = self._r2 ** idx
        self._r2_inv = self._r2 ** (-idx)

    def _leaky_integrate(self, x: np.ndarray, last_val: float, r: float, r_pow: np.ndarray, r_inv: np.ndarray) -> tuple[np.ndarray, float]:
        n = len(x)
        out = np.empty(n, dtype=np.float64)
        bsize = self._block_size
        pos = 0
        while pos < n:
            end = min(pos + bsize, n)
            m = end - pos
            block = (last_val + np.cumsum(x[pos:end] * r * r_inv[:m])) * r_pow[:m]
            out[pos:end] = block
            last_val = float(block[-1])
            pos = end
        return out, last_val

    def generate_chunk(self, num_samples: int) -> np.ndarray:
        white_l = np.random.randn(num_samples).astype(np.float64) * 0.14
        white_r = np.random.randn(num_samples).astype(np.float64) * 0.14

        # Stage 1: warm brown-ish bed
        s1_l, self.lp1_l = self._leaky_integrate(white_l, self.lp1_l, self._r1, self._r1_pow, self._r1_inv)
        s1_r, self.lp1_r = self._leaky_integrate(white_r, self.lp1_r, self._r1, self._r1_pow, self._r1_inv)

        # Stage 2: ultra-smooth deep ocean surf
        s2_l, self.lp2_l = self._leaky_integrate(s1_l * 0.15, self.lp2_l, self._r2, self._r2_pow, self._r2_inv)
        s2_r, self.lp2_r = self._leaky_integrate(s1_r * 0.15, self.lp2_r, self._r2, self._r2_pow, self._r2_inv)

        # Gentle rain + deep surf blend
        surf_l = s1_l * 0.22 + s2_l * 0.90
        surf_r = s1_r * 0.22 + s2_r * 0.90

        # Slow ocean tide breathing (0.07 Hz = ~14s wave cycle)
        dt = 1.0 / self.sample_rate
        dphi = 2.0 * math.pi * 0.07 * dt
        indices = np.arange(num_samples, dtype=np.float64)
        swell = 0.65 + 0.35 * np.sin(self.wave_phase + indices * dphi)
        self.wave_phase = float((self.wave_phase + num_samples * dphi) % (2.0 * math.pi))

        stereo = np.column_stack((surf_l * swell, surf_r * swell)).astype(np.float32) * 0.45
        return stereo
