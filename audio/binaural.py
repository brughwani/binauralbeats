import math
import numpy as np

BRAINWAVE_PRESETS = {
    "delta": {
        "name": "DELTA WAVES",
        "description": "Deep Sleep, Healing & Restoration",
        "default_carrier": 110.0,      # Warm deep A2 bass carrier
        "default_beat": 2.5,
        "min_beat": 0.5,
        "max_beat": 4.0,
        "color": (90, 140, 255),       # Soft serene blue
    },
    "theta": {
        "name": "THETA WAVES",
        "description": "Deep Meditation, Lucid Dreaming & Intuition",
        "default_carrier": 136.1,      # Om / Earth-year warm meditative tone
        "default_beat": 6.0,
        "min_beat": 4.0,
        "max_beat": 8.0,
        "color": (160, 100, 240),      # Ethereal violet
    },
    "alpha": {
        "name": "ALPHA WAVES",
        "description": "Calm Focus, Flow State & Stress Reduction",
        "default_carrier": 144.0,      # Warm low-register soothing carrier
        "default_beat": 10.0,
        "min_beat": 8.0,
        "max_beat": 14.0,
        "color": (60, 220, 180),       # Luminous turquoise / emerald
    },
    "beta": {
        "name": "BETA WAVES",
        "description": "Active Concentration & Calm Alertness",
        "default_carrier": 174.0,      # Warm Solfeggio grounding frequency
        "default_beat": 18.0,
        "min_beat": 14.0,
        "max_beat": 30.0,
        "color": (255, 180, 50),       # Warm amber / gold
    },
    "gamma": {
        "name": "GAMMA WAVES",
        "description": "Peak Cognition, Memory Synthesis & Insight",
        "default_carrier": 192.0,      # Warm mid-low carrier
        "default_beat": 40.0,
        "min_beat": 30.0,
        "max_beat": 50.0,
        "color": (255, 90, 120),       # Vibrant crimson rose
    },
}


class BinauralBeatGenerator:
    """
    Phase-continuous stereo binaural beat oscillator.
    Uses a warm, low-register carrier (100-200 Hz) for comfortable long listening
    without ear fatigue or harsh mid-range ringing.
    """

    def __init__(self, sample_rate: int = 48000, carrier_hz: float = 144.0, beat_hz: float = 10.0):
        self.sample_rate = sample_rate
        self.target_carrier_hz = float(carrier_hz)
        self.current_carrier_hz = float(carrier_hz)
        self.target_beat_hz = float(beat_hz)
        self.current_beat_hz = float(beat_hz)

        # Phase tracking (in radians [0, 2*pi))
        self.phase_left = 0.0
        self.phase_right = 0.0
        self.phase_sub_left = 0.0
        self.phase_sub_right = 0.0

        # Gentle breathing LFO phase
        self.lfo_phase = 0.0

    def set_preset(self, preset_key: str):
        key = preset_key.lower()
        if key in BRAINWAVE_PRESETS:
            preset = BRAINWAVE_PRESETS[key]
            self.set_frequencies(preset["default_carrier"], preset["default_beat"])

    def set_frequencies(self, carrier_hz: float, beat_hz: float):
        self.target_carrier_hz = float(carrier_hz)
        self.target_beat_hz = float(beat_hz)

    def generate_chunk(self, num_samples: int) -> np.ndarray:
        """
        Generates a 2-channel (stereo) array of float32 samples in range [-1.0, 1.0].
        Shape: (num_samples, 2)
        """
        alpha = 0.005
        self.current_carrier_hz += (self.target_carrier_hz - self.current_carrier_hz) * alpha
        self.current_beat_hz += (self.target_beat_hz - self.current_beat_hz) * alpha

        freq_left = self.current_carrier_hz - (self.current_beat_hz / 2.0)
        freq_right = self.current_carrier_hz + (self.current_beat_hz / 2.0)

        # Warm sub-octave foundation
        freq_sub_left = freq_left * 0.5
        freq_sub_right = freq_right * 0.5

        dt = 1.0 / self.sample_rate
        dphi_left = 2.0 * math.pi * freq_left * dt
        dphi_right = 2.0 * math.pi * freq_right * dt
        dphi_sub_left = 2.0 * math.pi * freq_sub_left * dt
        dphi_sub_right = 2.0 * math.pi * freq_sub_right * dt

        indices = np.arange(num_samples, dtype=np.float64)

        phases_l = self.phase_left + indices * dphi_left
        phases_r = self.phase_right + indices * dphi_right
        phases_sub_l = self.phase_sub_left + indices * dphi_sub_left
        phases_sub_r = self.phase_sub_right + indices * dphi_sub_right

        left_signal = np.sin(phases_l) * 0.78 + np.sin(phases_sub_l) * 0.22
        right_signal = np.sin(phases_r) * 0.78 + np.sin(phases_sub_r) * 0.22

        # Slow breathing modulation (0.06 Hz = ~16.6s breath cycle)
        dphi_lfo = 2.0 * math.pi * 0.06 * dt
        lfo_phases = self.lfo_phase + indices * dphi_lfo
        breathing_envelope = 0.88 + 0.12 * np.sin(lfo_phases)

        left_signal *= breathing_envelope
        right_signal *= breathing_envelope

        self.phase_left = float((self.phase_left + num_samples * dphi_left) % (2.0 * math.pi))
        self.phase_right = float((self.phase_right + num_samples * dphi_right) % (2.0 * math.pi))
        self.phase_sub_left = float((self.phase_sub_left + num_samples * dphi_sub_left) % (2.0 * math.pi))
        self.phase_sub_right = float((self.phase_sub_right + num_samples * dphi_sub_right) % (2.0 * math.pi))
        self.lfo_phase = float((self.lfo_phase + num_samples * dphi_lfo) % (2.0 * math.pi))

        stereo = np.column_stack((left_signal, right_signal)).astype(np.float32)
        return stereo
