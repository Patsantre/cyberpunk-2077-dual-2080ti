# Cyberpunk 2077 on two RTX 2080 Ti cards

[Русская версия](README.md)

**December 4 update.** The December 3–4 ledger covers 548 confirmed game launches through 22:12 Moscow time. Cyberpunk wrote 538 complete benchmark reports containing 853,612 frames. The other 10 attempts have separate diagnostic records. In the latest 4K DLSS Quality comparison with RT off, splitting screen-space reflections by tile count produced **32.96 FPS on two cards versus 31.15 FPS on one (+5.78%)**, with two runs per mode. [Daily ledger and original frame data](cyberpunk-ssr/by-day/) · [Latest experiment](cyberpunk-ssr/dlss-matrix/four-way/)

**December 3 update.** A modified Proton build splits screen-space reflections within one Cyberpunk frame. Compact transfers raised native 4K performance from **19.15 FPS with one card on stock Proton to 20.57 FPS on two cards (+7.45%)**. [New runs, frame times and image checks](cyberpunk-ssr/pipeline/) · [First experiment and vkd3d-proton patch](cyberpunk-ssr/)

The game rendered on GPU0. We moved the same external Lossless Scaling frame generator from GPU0 to GPU1 over NVLink while keeping the in-game cap at 30 FPS and encoding 4K HEVC on GPU0. In the built-in benchmark at **native 4K**, this raised the measured rate of distinct picture updates from **53.5–53.6 to 58.7–59.2 per second**. The 95th-percentile gap between updates fell from **40.5–42.3 to 19.5–20.4 ms**. The game reported about 29.9 FPS in both modes. Combined GPU power went from about 154 W to 195–196 W.

At a **1440p render resolution** with 4K output, the equivalent comparison was **55.0–55.3 vs. 56.8–57.7 updates/s**. In a separate test, an in-process LSFG Vulkan layer on one card achieved **59.85 updates/s** in both runs with the game's limiter disabled.

The two-GPU comparison used two runs per mode in A–B–B–A order. Each analyzed 50-second window comes from the built-in camera sequence. A distinct update crosses a mean luma change of one level out of 255 on at least one of four sampled patches of the decoded video. At 4K the gain was 10.1% by this measure, or 6.6% at a threshold of 0.25. The endpoint was the encoder’s ready packet. A physical monitor or controller was not instrumented.

The test rig used a Xeon E5-2697 v3, two 22 GiB RTX 2080 Ti cards, a 125 W limit per GPU and a 32 GiB BAR1 per card. Cyberpunk 2077 v2.5 ran under Proton Experimental on Linux. Ray tracing, dynamic resolution and in-game frame generation were disabled.

[Measurements by run](data/series.csv) · [Verification scripts](analysis/README.md) · [Capture source and build](capture/README.md) · [Six-second comparison](media/comparison-1440p.mp4) · [Original HEVC samples](media/README.md)

## Quake II RTX on the same GPUs

A patched renderer splits one game frame between both cards. At 4K and a 250 W limit per GPU, warmed performance rose from **23.69 to 29.03 FPS (+22.5%)**. The full 631-frame demo averaged 23.59 versus 22.63 FPS including worker startup. [Report, renderer patch and per-frame data](quake2-rtx/)

This is an unofficial experiment and is not endorsed by CD PROJEKT RED. [Fan content guidelines](https://www.cdprojektred.com/en/fan-content)
