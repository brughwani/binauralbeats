import math
import random
import numpy as np

# Warm, consonant open ambient chord voicings (in semitones from root)
# Carefully chosen to avoid muddy low clusters or harsh dissonances
CHORD_PROGRESSIONS = [
    [0, 7, 12, 14, 19],       # Root, 5th, Oct, 9th, 12th (warm open sus2)
    [5, 12, 17, 19, 24],      # IV sus2 floating chord
    [3, 10, 15, 19, 22],      # bIII Maj9 ethereal
    [0, 7, 10, 14, 19],       # Minor 9 (calm & introspective)
    [-2, 5, 10, 14, 17],      # bVII Maj7 warm lift
    [0, 7, 12, 16, 19],       # Peaceful Major add9 resolution
]


class WarmPadVoice:
    """Phase-continuous dual-detuned warm sine/harmonic voice for a single chord tone."""

    def __init__(self, sample_rate: int):
        self.sample_rate = sample_rate
        self.phase_l = random.uniform(0, 2 * math.pi)
        self.phase_r = random.uniform(0, 2 * math.pi)
        self.phase_2l = random.uniform(0, 2 * math.pi)
        self.phase_2r = random.uniform(0, 2 * math.pi)
        self.drift_phase = random.uniform(0, 2 * math.pi)

    def generate(self, freq: float, num_samples: int) -> tuple[np.ndarray, np.ndarray]:
        dt = 1.0 / self.sample_rate
        indices = np.arange(num_samples, dtype=np.float64)

        # Gentle stereo chorus detune (+/- 0.18%)
        f_l = freq * 1.0018
        f_r = freq * 0.9982

        dphi_l = 2.0 * math.pi * f_l * dt
        dphi_r = 2.0 * math.pi * f_r * dt

        p_l = self.phase_l + indices * dphi_l
        p_r = self.phase_r + indices * dphi_r

        # Warm fundamental + subtle soft 2nd harmonic (warmth without brightness)
        p_2l = self.phase_2l + indices * (2.0 * dphi_l)
        p_2r = self.phase_2r + indices * (2.0 * dphi_r)

        sig_l = np.sin(p_l) * 0.88 + np.sin(p_2l) * 0.12
        sig_r = np.sin(p_r) * 0.88 + np.sin(p_2r) * 0.12

        # Slow organic amplitude shimmer per voice (0.07 - 0.11 Hz)
        dphi_drift = 2.0 * math.pi * 0.07 * dt
        drift = 0.82 + 0.18 * np.sin(self.drift_phase + indices * dphi_drift)
        sig_l *= drift
        sig_r *= drift

        self.phase_l = float((self.phase_l + num_samples * dphi_l) % (2.0 * math.pi))
        self.phase_r = float((self.phase_r + num_samples * dphi_r) % (2.0 * math.pi))
        self.phase_2l = float((self.phase_2l + num_samples * 2.0 * dphi_l) % (2.0 * math.pi))
        self.phase_2r = float((self.phase_2r + num_samples * 2.0 * dphi_r) % (2.0 * math.pi))
        self.drift_phase = float((self.drift_phase + num_samples * dphi_drift) % (2.0 * math.pi))

        return sig_l, sig_r


class AmbientPadSynthesizer:
    """
    Generative ambient drone & pad synthesizer.
    Uses completely independent oscillator banks for current and incoming chords
    so chord crossfades are 100% phase-continuous with zero warble or glitches.
    """

    def __init__(self, sample_rate: int = 48000, base_root_hz: float = 144.0):
        self.sample_rate = sample_rate
        self.base_root_hz = self._anchor_root(float(base_root_hz))

        self.chord_index = 0
        self.chord_samples_elapsed = 0
        self.chord_duration_samples = int(self.sample_rate * 22.0)  # 22s slow evolution

        self.max_voices = 5
        # Separate oscillator banks so current & next chords never share phase state!
        self.curr_voices = [WarmPadVoice(sample_rate) for _ in range(self.max_voices)]
        self.next_voices = [WarmPadVoice(sample_rate) for _ in range(self.max_voices)]
        self.sub_voice = WarmPadVoice(sample_rate)

        self.current_notes = self._get_chord_freqs(CHORD_PROGRESSIONS[0])
        self.next_notes = self._get_chord_freqs(CHORD_PROGRESSIONS[1])

        self.lfo_filter_phase = 0.0

    def _anchor_root(self, hz: float) -> float:
        """Keep fundamental pad root in the warm cello register (85 - 150 Hz)."""
        while hz > 150.0:
            hz *= 0.5
        while hz < 85.0:
            hz *= 2.0
        return hz

    def _get_chord_freqs(self, semitones: list) -> list:
        return [self.base_root_hz * (2.0 ** (st / 12.0)) for st in semitones]

    def set_root_hz(self, root_hz: float):
        self.base_root_hz = self._anchor_root(float(root_hz))
        self.current_notes = self._get_chord_freqs(CHORD_PROGRESSIONS[self.chord_index])
        next_idx = (self.chord_index + 1) % len(CHORD_PROGRESSIONS)
        self.next_notes = self._get_chord_freqs(CHORD_PROGRESSIONS[next_idx])

    def generate_chunk(self, num_samples: int) -> np.ndarray:
        fade_t = max(0.0, min(1.0, self.chord_samples_elapsed / float(self.chord_duration_samples)))
        # Equal-power S-curve crossfade
        w_next = math.sin(fade_t * (math.pi * 0.5))
        w_curr = math.cos(fade_t * (math.pi * 0.5))

        left_buf = np.zeros(num_samples, dtype=np.float64)
        right_buf = np.zeros(num_samples, dtype=np.float64)

        for i, freq in enumerate(self.current_notes[: self.max_voices]):
            sig_l, sig_r = self.curr_voices[i].generate(freq, num_samples)
            amp = (0.9 / (1.0 + 0.35 * i)) * w_curr
            left_buf += sig_l * amp
            right_buf += sig_r * amp

        for i, freq in enumerate(self.next_notes[: self.max_voices]):
            sig_l, sig_r = self.next_voices[i].generate(freq, num_samples)
            amp = (0.9 / (1.0 + 0.35 * i)) * w_next
            left_buf += sig_l * amp
            right_buf += sig_r * amp

        # Soft grounding sub-octave drone
        sub_l, sub_r = self.sub_voice.generate(self.base_root_hz * 0.5, num_samples)
        left_buf += sub_l * 0.35
        right_buf += sub_r * 0.35

        # Gentle breathing sweep (0.035 Hz = ~28s cycle)
        dt = 1.0 / self.sample_rate
        dphi_lfo = 2.0 * math.pi * 0.035 * dt
        indices = np.arange(num_samples, dtype=np.float64)
        lfo_sweep = 0.80 + 0.20 * np.sin(self.lfo_filter_phase + indices * dphi_lfo)
        self.lfo_filter_phase = float((self.lfo_filter_phase + num_samples * dphi_lfo) % (2.0 * math.pi))

        left_buf *= lfo_sweep
        right_buf *= lfo_sweep

        self.chord_samples_elapsed += num_samples
        if self.chord_samples_elapsed >= self.chord_duration_samples:
            self.chord_samples_elapsed = 0
            self.chord_index = (self.chord_index + 1) % len(CHORD_PROGRESSIONS)
            # Swap oscillator banks seamlessly so incoming chord keeps exact phase!
            self.curr_voices, self.next_voices = self.next_voices, self.curr_voices
            self.current_notes = self.next_notes
            next_idx = (self.chord_index + 1) % len(CHORD_PROGRESSIONS)
            self.next_notes = self._get_chord_freqs(CHORD_PROGRESSIONS[next_idx])

        stereo = np.column_stack((left_buf, right_buf)) * 0.22
        return stereo.astype(np.float32)
