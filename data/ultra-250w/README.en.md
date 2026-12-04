# Cyberpunk 2077 at 4K, maximum settings and 250 W

[Read in Russian](README.md)

The December 2, 2026 test used two RTX 2080 Ti cards. The run index contains 12 launches with complete CDPR reports, including the 125 W controls. Four more attempt directories contain the settings and launch events that were recorded. The game did not export an FPS result for those attempts. [Run index](runs.csv)

In Overdrive mode without external frame generation, the game reported 3.459 FPS with GPU0 explicitly selected and 3.477 FPS with both cards available to the game. In a separate Lossless Scaling test, the recording averaged 6.61 distinct image updates per second with frame generation on GPU0 and 6.70 with frame generation on GPU1. That measure includes synthesized frames. [All modes and results](analysis/series.csv) · [Results by benchmark segment](analysis/phase.csv)

The `runs/` directory contains the original per-frame data and game reports. For recorded streams it also contains packet-ready timestamps and image analysis results. Frame counts, file sizes and SHA-256 hashes are available for five recordings, together with the original GPU telemetry in `control/`. Compare runs within the series that used the same capture method and settings. [Recording manifest](analysis/recordings-manifest.json) · [GPU telemetry](control/)
