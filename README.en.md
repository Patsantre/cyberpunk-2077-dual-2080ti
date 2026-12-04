# Cyberpunk 2077 on two RTX 2080 Ti cards

[Русская версия](README.md)

**December 4, 2026.** At 4K with DLSS Quality and ray tracing disabled, splitting screen-space reflections by tile count yielded **32.96 FPS on two cards versus 31.15 FPS on one (+5.78%)**, with two runs per configuration. Across December 3–4, we confirmed 548 game launches through 22:12 Moscow time. The game wrote 538 complete reports covering 853,612 frames. The ledger also covers the 10 attempts without an FPS result. [Latest experiments and paired comparisons](cyberpunk-ssr/dlss-matrix/four-way/README.en.md) · [Daily ledger and original frame data](cyberpunk-ssr/by-day/README.en.md)

**December 3, 2026.** A modified Proton build let both cards compute screen-space reflections for the same game frame. With compact transfers at native 4K, we measured **19.15 FPS on one card with stock Proton and 20.57 FPS on two cards (+7.45%)**. [Frame times, chart and image checks](cyberpunk-ssr/pipeline/README.en.md) · [First experiment and vkd3d-proton patch](cyberpunk-ssr/README.en.md)

## Frame generation on the second GPU

What happens if GPU0 renders the game and GPU1 handles external frame generation over NVLink? In the built-in benchmark at **3840×2160**, the recording showed **53.5–53.6 distinct picture updates per second** with frame generation on GPU0 and **58.7–59.2** on GPU1. Long gaps between updates fell by about half. The game engine delivered about **29.9 FPS** in both configurations with a 30 FPS cap.

| Render → HEVC resolution | External LSFG on GPU0, updates/s | External LSFG on GPU1 via NVLink, updates/s | 95th-percentile gap between updates, GPU0 → GPU1 |
|---|---:|---:|---:|
| 2560×1440 → 3840×2160 | 55.0–55.3 | 56.8–57.7 | 32.7–33.4 → 20.2–29.2 ms |
| 3840×2160 → 3840×2160 | 53.5–53.6 | 58.7–59.2 | 40.5–42.3 → 19.5–20.4 ms |

Each range covers two runs per configuration, in GPU0 → GPU1 → GPU1 → GPU0 order. We analyzed 50 seconds of each run. A picture update counted when the mean absolute luma change exceeded one level out of 255 on at least one of four patches in the decoded video. At that threshold the gain at 4K was **10.1%**. At the more sensitive threshold of 0.25 it was **6.6%**. Combined GPU power at 4K rose from 154 W to 195–196 W. Timing ended when the encoder produced a packet. [Full report and method](docs/results.en.md) · [All runs as CSV](data/series.csv)

At **1440p**, the fastest configuration used in-process LSFG under Proton on one GPU. It produced **59.85 updates/s** in both runs with the game’s frame cap disabled. A separate 4K control with frame generation and capture disabled reached **47.61 engine FPS**.

[![Two runs of the same scene. Left: frame generation on GPU0. Right: frame generation on GPU1 via NVLink.](media/comparison-1440p.en.jpg)](media/comparison-1440p.en.mp4)

[Six-second side-by-side video](media/comparison-1440p.en.mp4) · [Original HEVC clips and timestamps](https://github.com/Patsantre/cyberpunk-2077-dual-2080ti/releases/tag/samples-v1)

## Quake II RTX on the same GPUs

A patched renderer assigns half of each game frame to each GPU. At 4K and a 250 W limit per card, performance after warm-up rose from **23.69 FPS on one GPU to 29.03 FPS on two (+22.5%)**. The full 631-frame demo, including worker startup, averaged 23.59 FPS on one GPU and 22.63 on two. [Report, renderer patch and per-frame measurements](quake2-rtx/README.en.md)

## Verify the measurements

To recalculate engine FPS and encoder packet intervals for the frame-generation experiment, run these commands from the repository root. The analysis uses Python, NumPy and the data in this repository.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python analysis/verify.py
```

The initial dataset contains 37 runs, including controls and diagnostics. For 17 fully decoded recordings, we publish per-frame timings, analysis results and SHA-256 hashes. The full recordings total 8.67 GB. The release includes two excerpts from the original bitstreams for independent decoding. [Analysis tools](analysis/README.en.md) · [Data files and fields](data/README.en.md) · [Verify the video samples](media/README.en.md)

## Reproduce the setup

The frame-generation tests ran on December 2, 2026, using Cyberpunk 2077 v2.5, Ubuntu 24.04.5, Proton Experimental, a Xeon E5-2697 v3 and two RTX 2080 Ti cards with 22 GiB each. Each card had a 125 W power limit and a 32 GiB ReBAR aperture. The game used a custom low-settings profile with ray tracing and upscaling disabled. Both external frame-generation configurations used LSFG ×2 Performance, Flow Scale 0.5 and 4K HEVC encoding on GPU0. Reproducing the tests requires your own installations of Cyberpunk 2077 and Lossless Scaling. [Game settings and run order](game/README.en.md) · [Build the capture and frame-generation tools](capture/README.en.md)

This independent research and video are unofficial and have no endorsement from CD PROJEKT RED. [CD PROJEKT RED fan content guidelines](https://www.cdprojektred.com/en/fan-content)
