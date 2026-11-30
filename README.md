# 24/7 Binaural Beats & Generative Ambient Live Stream for YouTube

An autonomous real-time live streaming system that synthesizes pure stereo binaural beats and soothing ambient music in code and broadcasts non-stop 24/7 to YouTube Live with aesthetic generative visuals.

---

## Features

- **Procedural Sound Generation (Zero Samples / Pure Math)**:
  - **Stereo Binaural Beats**: Pure phase-continuous sine waves calculated per ear to produce brainwave entrainment frequencies.
  - **Brainwave Presets**:
    - **Delta (0.5 – 4 Hz)**: Deep Sleep, Physical Healing & Recovery
    - **Theta (4 – 8 Hz)**: Deep Meditation, REM Sleep, Intuition & Creativity
    - **Alpha (8 – 14 Hz)**: Calm Focus, Flow State, Stress Reduction
    - **Beta (14 – 30 Hz)**: Active Concentration, Problem-Solving & Alertness
    - **Gamma (30 – 50 Hz)**: Peak Cognitive Performance, Information Processing
  - **Solfeggio Carrier Tuning**: Tuned to harmonic carriers like 432 Hz ("Miracle / Nature Tone"), 528 Hz, 216 Hz, etc.
  - **Ambient Generative Music**: Warm multi-oscillator detuned pads, non-repeating modal chords, breathing LFO sweeps, and gentle pentatonic chime/bell strikes with organic exponential decay.
  - **Organic Textures**: Procedural brown noise simulating distant waterfalls and soothing rain.
  - **Master Limiter**: Soft-knee limiter preventing digital distortion and ensuring optimal broadcast loudness.
- **Procedural Visual Engine**:
  - HD (720p @ 30fps default, configurable up to 1080p) dark cosmic aesthetic.
  - Concentric **Sacred Geometry Mandala** whose breathing cycle pulsates in sync with the binaural beat frequency.
  - Real-time **Audio Spectrum Bars** & **Oscilloscope Waveform** visualizer responding live to the music.
  - Live HUD showing active Brainwave Band, Carrier frequency, Headphone advisory, and Live Uptime counter.
- **Cloud / CI/CD & 24/7 Production Reliability**:
  - **GitHub Actions Streaming Workflow** (`.github/workflows/stream.yml`) with auto-retrigger & cron schedule so you don't need a physical machine on 24/7.
  - **Docker + GHCR CI/CD** (`Dockerfile`, `.github/workflows/deploy-docker.yml`) for always-on container hosting (Fly.io, Render, Railway, Oracle Cloud Free Tier, or any VPS).
  - Auto-reconnect watchdog with exponential backoff if YouTube or the network drops.

---

## Option A: Deploy 24/7 via CI/CD (No Physical Machine Needed)

### 1. GitHub Actions Direct Streaming (`.github/workflows/stream.yml`)
1. Push this folder to a **GitHub repository** (private or public).
2. In your GitHub repo, go to **Settings → Secrets and variables → Actions → New repository secret**:
   - Name: `YOUTUBE_STREAM_KEY`
   - Value: Your YouTube Live Stream Key (from YouTube Studio → Create → Go Live).
3. Go to **Settings → Actions → General → Workflow permissions** and select **Read and write permissions** (so the workflow can re-trigger itself every ~5h50m before GitHub's 6-hour job limit).
4. Open the **Actions** tab → select **24/7 Binaural Beats YouTube Stream** → click **Run workflow**.

### 2. Dedicated Cloud Container via Docker CI/CD (`.github/workflows/deploy-docker.yml`)
For uninterrupted 24/7 uptime without GitHub Actions' 6-hour job rotation:
1. Pushing to `main` automatically builds and publishes a lightweight Docker image to `ghcr.io/<your-username>/<repo>:latest`.
2. Deploy that image (or connect the repo directly) on **Fly.io**, **Railway**, **Render**, **Koyeb**, or **Oracle Cloud Always Free** with environment variable `YOUTUBE_STREAM_KEY` set:
   ```bash
   docker run -d --restart=always -e YOUTUBE_STREAM_KEY=xxxx-xxxx-xxxx-xxxx ghcr.io/<user>/<repo>:latest
   ```

---

## Option B: Run Locally & Test

### 1. Setup Virtual Environment
```bash
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
```

### 2. Test Locally (Generate a Sample MP4 Video)
Before broadcasting live, verify the sound and visuals by generating a 5-second test MP4 file:
```bash
./venv/bin/python main.py --mode test-file --duration 5 --preset alpha
```
This outputs `test_stream.mp4`, which is ready to play in Chrome, QuickTime, or VLC.

### 3. Broadcast Live from Local Machine
```bash
cp .env.example .env
# Set YOUTUBE_STREAM_KEY in .env
./venv/bin/python main.py --mode youtube
```

---

## CLI Options & Customizations

```bash
# Stream Theta waves for meditation with 432 Hz carrier
python main.py --mode youtube --preset theta --carrier 432 --beat 6.0

# Stream Delta waves for deep sleep
python main.py --mode youtube --preset delta --carrier 216 --beat 2.5

# Stream Gamma waves for peak focus
python main.py --mode youtube --preset gamma --carrier 528 --beat 40.0

# Custom duration test file
python main.py --mode test-file --duration 30 --output my_sample.mp4
```
