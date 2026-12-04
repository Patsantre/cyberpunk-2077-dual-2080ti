# Benchmark data

[Read in Russian](README.md)

The summary contains 33 measurement runs, three window-resolution checks and one separate hardware-counter run. The `role` column gives the purpose of each row. Each row corresponds to a directory under `runs/<run>/`. [Summary table](series.csv)

| File | Contents |
|---|---|
| `summary.json`, `frames.csv` | Original Cyberpunk 2077 reports. Engine FPS and frame intervals cover the entire built-in benchmark. |
| `engine.json` | Metrics recalculated from the game report, including p95 frame time, 1% low FPS and the longest frames. |
| `events.json` | Timestamps for the start of the run and completion of the report. The `monotonic` field uses the same clock as the encoder log. |
| `frames.rows`, `stream.log` | Per-frame timestamps and processing path for 17 recorded streams. The eighth timing column gives the size of the finished HEVC packet in bytes. The fifth gives its ready time in seconds on the monotonic clock. |
| `stream.json` | Frame-by-frame HEVC checks and metrics over the common 50-second window. `packet_ready` measures packet delivery. `decoded_changed_by_patch_mae` measures image changes in four patches of each decoded frame. The main threshold for the mean absolute luma difference is 1 level out of 255. |
| `effective-queue.txt` | Effective VKD3D queue limit confirmed by the corresponding run log. |
| `game-layer-evidence.json`, `lsfg-evidence.log` | For the two runs with LSFG inside the game process, evidence that the Vulkan library was loaded and the settings were applied at swapchain creation. |

The GPU telemetry contains 3,614 samples of power, clock speeds, temperature and utilization across 37 measurement windows. Each window starts 56 seconds and ends six seconds before the `summary_json_complete` event. The telemetry timestamps and the `unix` field in the event log were shifted by the same integer offset. Dates starting on January 1, 2000 are placeholders and are recorded in UTC+03:00. The shift preserves intervals and alignment between files. [GPU telemetry](gpu.csv)

The geometry table compares dimensions from the engine report, X11 observations and the NvFBC buffer. A blank cell means that observation was not recorded for the run. Graphics settings were saved at 1440p with the FPS cap disabled. The hardware-counter data contain Nsight Systems measurements for NVLink and host-RAM transfers during three-second windows in the diagnostic run. [Geometry](geometry.csv) · [Graphics settings](settings-1440p.json) · [Hardware counters](hardware-counters.json)

The HEVC manifest lists the SHA-256, size and frame count of each original recording. The 17 streams contain 84,519 frames and total 8,674,524,337 bytes. Place a local copy at `recordings/<run>/stream.hevc` to repeat the decode. The repository contains the results from decoding all recordings, as well as individual packet sizes and timestamps. [HEVC manifest](recordings-manifest.json)

Additional datasets cover 12 runs at maximum settings, including measurements at 125 and 250 W, seven historical benchmark and warm-up exports, and the December 3–4 launch ledger with the original frame data. [Maximum-settings runs](ultra-250w/README.en.md) · [Additional exports](other-cdpr/README.en.md) · [December 3–4 ledger](../cyberpunk-ssr/by-day/README.en.md)
