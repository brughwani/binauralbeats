import numpy as np
from .binaural import BinauralBeatGenerator
from .synth_pad import AmbientPadSynthesizer
from .generative_bells import GenerativeBells
from .textures import OrganicTextures


class AudioEngine:
    """
    Master audio synthesizer and bus mixer.
    Combines subtle low-register binaural beats, lush ambient pads, blooming felt chimes,
    and warm ocean/rain textures with a gentle global fade-in and soft-knee limiter.
    """

    def __init__(self, config: dict):
        audio_cfg = config.get("audio", {})
        self.sample_rate = audio_cfg.get("sample_rate", 48000)

        carrier_hz = audio_cfg.get("carrier_hz", 144.0)
        beat_hz = audio_cfg.get("beat_hz", 10.0)

        self.binaural = BinauralBeatGenerator(self.sample_rate, carrier_hz, beat_hz)
        self.synth_pad = AmbientPadSynthesizer(self.sample_rate, base_root_hz=carrier_hz)
        self.bells = GenerativeBells(self.sample_rate, root_hz=carrier_hz)
        self.textures = OrganicTextures(self.sample_rate)

        vols = audio_cfg.get("volumes", {})
        self.vol_binaural = float(vols.get("binaural", 0.14))
        self.vol_synth_pad = float(vols.get("synth_pad", 0.55))
        self.vol_bells = float(vols.get("bells", 0.28))
        self.vol_textures = float(vols.get("textures", 0.28))

        # 2.5-second smooth fade-in at startup so audio swells in peacefully
        self.fade_in_samples = int(self.sample_rate * 2.5)
        self.samples_rendered = 0

        self.last_waveform = np.zeros(1024, dtype=np.float32)
        self.last_spectrum = np.zeros(64, dtype=np.float32)

    def set_preset(self, preset_key: str):
        self.binaural.set_preset(preset_key)

    def set_frequencies(self, carrier_hz: float, beat_hz: float):
        self.binaural.set_frequencies(carrier_hz, beat_hz)
        self.synth_pad.set_root_hz(carrier_hz)
        self.bells.set_root_hz(carrier_hz)

    def generate_chunk(self, num_samples: int) -> tuple[np.ndarray, bytes]:
        bin_chunk = self.binaural.generate_chunk(num_samples) * self.vol_binaural
        pad_chunk = self.synth_pad.generate_chunk(num_samples) * self.vol_synth_pad
        bell_chunk = self.bells.generate_chunk(num_samples) * self.vol_bells
        tex_chunk = self.textures.generate_chunk(num_samples) * self.vol_textures

        mix = bin_chunk + pad_chunk + bell_chunk + tex_chunk

        # Smooth startup fade-in envelope
        if self.samples_rendered < self.fade_in_samples:
            idx = np.arange(num_samples, dtype=np.float32) + self.samples_rendered
            env = np.clip(idx / float(self.fade_in_samples), 0.0, 1.0)
            # Quadratic curve sounds smoother to human ears
            env = env * env
            mix *= env[:, np.newaxis]
        self.samples_rendered += num_samples

        # Soft-knee limiter with relaxed gain for comfortable ambient listening
        limited = np.tanh(mix * 0.95).astype(np.float32)

        mono_chunk = (limited[:, 0] + limited[:, 1]) * 0.5
        if len(mono_chunk) >= 1024:
            self.last_waveform = mono_chunk[-1024:].copy()
            fft_data = np.abs(np.fft.rfft(self.last_waveform * np.hanning(1024)))
            if len(fft_data) > 64:
                step = len(fft_data) // 64
                bars = np.array([np.mean(fft_data[i * step : (i + 1) * step]) for i in range(64)])
                bars = np.log1p(bars * 4.0)
                max_val = np.max(bars) if np.max(bars) > 0 else 1.0
                self.last_spectrum = (bars / max_val).astype(np.float32)

        int16_samples = np.clip(limited * 32767.0, -32768.0, 32767.0).astype(np.int16)
        pcm_bytes = int16_samples.tobytes()

        return limited, pcm_bytes

    def get_visualization_data(self) -> tuple[np.ndarray, np.ndarray]:
        return self.last_waveform, self.last_spectrum
